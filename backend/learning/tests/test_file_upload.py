"""Tests for Feature 1: File upload (.txt, .csv, text PDF, limits, masking, repeat isolation)."""

import io
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app, case_store, predictor
from backend.upload_handler import MAX_UPLOAD_BYTES, MAX_UPLOAD_MESSAGES


def _make_simple_pdf(text: str) -> bytes:
    """Build a minimal valid text PDF using pypdf or raw PDF objects."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return buf.getvalue()


class TestFileUpload(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        case_store.reset()
        self._orig_mode = predictor.mode
        self._orig_safe = predictor.safe_mode
        predictor.mode = "mock"
        predictor.safe_mode = False

    def tearDown(self) -> None:
        predictor.mode = self._orig_mode
        predictor.safe_mode = self._orig_safe

    def test_txt_upload_masks_cuts_sorts_red_and_skips_repeat_cases(self) -> None:
        long_msg = "I sent money to my sister " + ("x" * 510)
        content = "\n".join(
            [
                long_msg,
                "Someone stole my phone and used my card 4532 8810 2291 0044",
                "My transfer has not arrived yet",
            ]
        ).encode("utf-8")

        resp = self.client.post(
            "/upload",
            files={"file": ("batch.txt", content, "text/plain")},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["cut_count"], 1)
        self.assertEqual(data["cut_rows"], [1])
        self.assertGreaterEqual(data["elapsed_ms"], 0)
        # Red alert must be pinned on top.
        self.assertEqual(data["rows"][0]["lane"], "red")
        self.assertNotIn("4532", data["rows"][0]["message"])
        self.assertIn("****", data["rows"][0]["message"])
        # Uploads must never count toward repeat contacts.
        self.assertEqual(case_store.list_cases(), [])

    def test_csv_upload_requires_message_column(self) -> None:
        bad_csv = b"text\nMy card was declined\n"
        resp = self.client.post(
            "/upload",
            files={"file": ("bad.csv", bad_csv, "text/csv")},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("message", resp.json()["detail"].lower())

        good_csv = b"id,message\n1,Someone hacked my account\n2,Where is my transfer\n"
        ok = self.client.post(
            "/upload",
            files={"file": ("good.csv", good_csv, "text/csv")},
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["total"], 2)
        self.assertEqual(ok.json()["rows"][0]["lane"], "red")

    def test_text_pdf_works_and_scanned_pdf_or_image_rejected(self) -> None:
        pdf_bytes = _make_simple_pdf("Someone stole my card at the mall")
        resp = self.client.post(
            "/upload",
            files={"file": ("notes.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["total"], 1)
        self.assertEqual(resp.json()["rows"][0]["lane"], "red")

        empty_pdf = _make_simple_pdf("   ")
        scanned_resp = self.client.post(
            "/upload",
            files={"file": ("scanned.pdf", empty_pdf, "application/pdf")},
        )
        self.assertEqual(scanned_resp.status_code, 400)
        self.assertIn("scanned", scanned_resp.json()["detail"].lower())

        img_resp = self.client.post(
            "/upload",
            files={"file": ("photo.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        )
        self.assertEqual(img_resp.status_code, 400)
        self.assertIn("image", img_resp.json()["detail"].lower())

    def test_limits_size_and_row_count(self) -> None:
        too_big = b"a" * (MAX_UPLOAD_BYTES + 1)
        resp_big = self.client.post(
            "/upload",
            files={"file": ("big.txt", too_big, "text/plain")},
        )
        self.assertEqual(resp_big.status_code, 400)

        too_many = ("\n".join(["Transfer pending"] * (MAX_UPLOAD_MESSAGES + 1))).encode("utf-8")
        resp_many = self.client.post(
            "/upload",
            files={"file": ("many.txt", too_many, "text/plain")},
        )
        self.assertEqual(resp_many.status_code, 400)

    def test_feature_flag_disables_upload(self) -> None:
        with patch("backend.app.is_feature_enabled", return_value=False):
            resp = self.client.post(
                "/upload",
                files={"file": ("batch.txt", b"Transfer pending", "text/plain")},
            )
            self.assertEqual(resp.status_code, 503)


if __name__ == "__main__":
    unittest.main()
