"""In-memory batch file upload parser and router (.txt, .csv, text PDF)."""

from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Callable

from fastapi import HTTPException
from pypdf import PdfReader

from backend.schemas import MAX_MESSAGE_LENGTH
from backend.security import mask_secrets

# Enforce strict in-memory limits and pin red alerts first.
MAX_UPLOAD_BYTES = 1 * 1024 * 1024  # 1 MB
MAX_UPLOAD_MESSAGES = 200
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".svg"}
_ALLOWED_EXTENSIONS = {".txt", ".csv", ".pdf"}
_LANE_ORDER = {"red": 0, "human": 1, "question": 2, "auto": 3}


def _decode_text(raw_bytes: bytes) -> str:
    """Decode UTF-8 (with BOM) or Latin-1 text safely."""
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1")


def _extract_txt_messages(raw_bytes: bytes) -> list[str]:
    text = _decode_text(raw_bytes)
    return [line.strip() for line in text.splitlines() if line.strip()]


def _extract_csv_messages(raw_bytes: bytes) -> list[str]:
    text = _decode_text(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file is empty or missing a header row.")
    normalized = {name.strip().lower(): name for name in reader.fieldnames if name}
    if "message" not in normalized:
        raise HTTPException(
            status_code=400,
            detail="CSV file must contain a 'message' column.",
        )
    col_name = normalized["message"]
    messages = []
    for row in reader:
        val = (row.get(col_name) or "").strip()
        if val:
            messages.append(val)
    return messages


def _extract_pdf_messages(raw_bytes: bytes) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read PDF file: {exc}") from exc

    if len(reader.pages) == 0:
        raise HTTPException(
            status_code=400,
            detail="PDF has no pages. Please upload a text-based PDF, .txt, or .csv file.",
        )

    lines: list[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        for line in extracted.splitlines():
            cleaned = line.strip()
            if cleaned:
                lines.append(cleaned)

    # Reject image-only or scanned PDFs rather than running unreliable OCR.
    if not lines:
        raise HTTPException(
            status_code=400,
            detail="Scanned or image-only PDFs are not supported (no extractable text found). Please upload a text-based PDF, .txt, or .csv file.",
        )
    return lines


def parse_uploaded_messages(filename: str, raw_bytes: bytes) -> list[str]:
    """Validate file size/type and extract non-empty messages in memory."""
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds the 1 MB limit ({len(raw_bytes)} bytes).",
        )

    ext = Path(filename or "").suffix.lower()
    if ext in _IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Image files are not supported. Please upload a .txt, .csv, or text-based .pdf file.",
        )
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only .txt, .csv (with 'message' column), and text .pdf files are allowed.",
        )

    if ext == ".txt":
        messages = _extract_txt_messages(raw_bytes)
    elif ext == ".csv":
        messages = _extract_csv_messages(raw_bytes)
    else:
        messages = _extract_pdf_messages(raw_bytes)

    if not messages:
        raise HTTPException(status_code=400, detail="No non-empty messages found in the uploaded file.")
    if len(messages) > MAX_UPLOAD_MESSAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Too many messages ({len(messages)}). Maximum allowed is {MAX_UPLOAD_MESSAGES} messages per upload.",
        )
    return messages


def process_upload_batch(
    filename: str,
    raw_bytes: bytes,
    route_fn: Callable[[str], object],
) -> dict:
    """Parse, mask, truncate to 500 chars, and route each message without saving the file."""
    t0 = time.perf_counter()
    raw_messages = parse_uploaded_messages(filename, raw_bytes)

    rows: list[dict] = []
    cut_rows: list[int] = []
    lane_counts = {"red": 0, "human": 0, "question": 0, "auto": 0}

    # Count truncation before mask_secrets caps the string at 500 characters.
    for idx, original in enumerate(raw_messages, start=1):
        was_cut = len(original.strip()) > MAX_MESSAGE_LENGTH
        masked = mask_secrets(original)
        if was_cut:
            cut_rows.append(idx)

        routed = route_fn(masked)
        lane = routed.lane
        lane_counts[lane] = lane_counts.get(lane, 0) + 1
        rows.append(
            {
                "row_number": idx,
                "message": routed.helper_card.message,
                "intent": routed.intent,
                "desk": routed.desk,
                "lane": lane,
                "reason": routed.helper_card.reason,
                "was_cut": was_cut,
            }
        )

    # Pin red alerts on top while preserving original row order within each lane.
    rows.sort(key=lambda r: (_LANE_ORDER.get(r["lane"], 99), r["row_number"]))
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "total": len(rows),
        "lane_counts": lane_counts,
        "cut_count": len(cut_rows),
        "cut_rows": cut_rows,
        "elapsed_ms": elapsed_ms,
        "rows": rows,
    }
