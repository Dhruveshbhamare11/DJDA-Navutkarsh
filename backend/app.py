"""FastAPI entry point for the IntentFit backend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.cases import CaseStore
from backend.explain import explain_why, flip_it
from backend.feature_flags import is_feature_enabled, load_feature_flags
from backend.harm_score import load_rushhour_rows
from backend.pipeline import handle_answer_core, route_message_core
from backend.predictor import IntentPredictor
from backend.protection import compute_protection
from backend.ramesh import run_ramesh_suite
from backend.replies_loader import RepliesStore
from backend.upload_handler import process_upload_batch
from backend.voice import transcribe_audio_bytes
from backend.schemas import (
    AnswerRequest,
    CaseActionRequest,
    FeedbackRequest,
    FeedbackResponse,
    FlipRequest,
    FlipResponse,
    HealthResponse,
    IntentItem,
    ProtectionRequest,
    RouteRequest,
    RouteResponse,
    RushHourRow,
    SafeModeRequest,
    SafeModeResponse,
    WhyRequest,
    WhyResponse,
)
from backend.storage import save_masked_feedback

app = FastAPI(
    title="IntentFit Backend",
    description="Fintech intent routing API",
    version="0.4.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

predictor = IntentPredictor()
replies_store = RepliesStore()
case_store = CaseStore()


@app.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Report whether the server is in mock or model mode, plus Safe Mode status."""
    return HealthResponse(
        mode=predictor.mode,
        safe_mode=predictor.is_safe_mode,
        reason=predictor.safe_reason,
    )


@app.get("/features")
def get_features() -> dict[str, bool]:
    """Return current on/off switches for add-on features."""
    return load_feature_flags()


@app.post("/upload")
async def post_upload(
    file: UploadFile = File(...),
    auto_threshold: Optional[float] = Form(default=None),
) -> dict:
    """Parse .txt/.csv/text .pdf in memory, mask secrets, and route each message."""
    if not is_feature_enabled("file_upload"):
        raise HTTPException(status_code=503, detail="File upload feature is currently disabled in config.")
    raw_bytes = await file.read()
    # customer_id=None ensures uploaded batches never count for repeat contacts.
    return process_upload_batch(
        filename=file.filename or "",
        raw_bytes=raw_bytes,
        route_fn=lambda msg: _route_message_core(msg, auto_threshold=auto_threshold, customer_id=None),
    )


@app.post("/transcribe")
async def post_transcribe(
    audio: UploadFile = File(...),
    language: str = Form(default="en"),
) -> dict:
    """Transcribe browser audio locally via faster-whisper and delete audio immediately."""
    if not is_feature_enabled("voice_input"):
        raise HTTPException(status_code=503, detail="Voice input feature is currently disabled in config.")
    audio_bytes = await audio.read()
    return transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=audio.filename or "recording.webm",
        language=language,
    )


@app.post("/safemode", response_model=SafeModeResponse)
def post_safemode(payload: SafeModeRequest) -> SafeModeResponse:
    """Demo switch to turn Safe Mode on or off without restarting the server."""
    predictor.set_safe_mode(payload.on)
    return SafeModeResponse(safe_mode=predictor.is_safe_mode, reason=predictor.safe_reason)


@app.get("/intents", response_model=list[IntentItem])
def get_intents() -> list[IntentItem]:
    """Return the list of supported banking intents and their assigned desks."""
    try:
        return [IntentItem(**item) for item in predictor.list_intents()]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load intents: {exc}") from exc


def _route_message_core(
    message: str,
    auto_threshold: float | None = None,
    customer_id: Optional[str] = None,
    language: Optional[str] = "en",
    last_intent: Optional[str] = None,
    last_desk: Optional[str] = None,
) -> RouteResponse:
    return route_message_core(
        message,
        predictor,
        replies_store,
        case_store,
        auto_threshold,
        customer_id,
        language,
        last_intent,
        last_desk,
    )


@app.post("/route", response_model=RouteResponse)
def post_route(payload: RouteRequest) -> RouteResponse:
    """Mask secrets, predict intents, apply 5-step lane rules, and track repeat contacts."""
    return _route_message_core(
        payload.message,
        payload.auto_threshold,
        payload.customer_id,
        payload.language,
        payload.last_intent,
        payload.last_desk,
    )


def _validate_known_intent(intent_name: str, allow_desk: bool = False) -> None:
    """Reject unknown intent names with 422 instead of silently accepting them."""
    if allow_desk and (intent_name.startswith("desk:") or intent_name == "none_of_these"):
        return
    try:
        known = {item["intent"] for item in predictor.list_intents()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Intent catalog unavailable: {exc}") from exc
    if intent_name not in known:
        raise HTTPException(status_code=422, detail=f"Unknown intent: '{intent_name}'")


@app.post("/answer", response_model=RouteResponse)
def post_answer(payload: AnswerRequest) -> RouteResponse:
    """Finalize routing after a customer clicks one of the clarifying options."""
    _validate_known_intent(payload.intent, allow_desk=True)
    try:
        return handle_answer_core(payload, predictor, replies_store, case_store)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Answer routing failed: {exc}") from exc


@app.post("/feedback", response_model=FeedbackResponse)
def post_feedback(payload: FeedbackRequest) -> FeedbackResponse:
    """Mask customer message and append corrected intent to corrections.csv."""
    _validate_known_intent(payload.correct_intent)
    try:
        save_masked_feedback(payload.message, payload.correct_intent)
        return FeedbackResponse(status="saved")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Feedback save failed: {exc}") from exc


@app.get("/rushhour", response_model=list[RushHourRow])
def get_rushhour() -> list[RushHourRow]:
    """Return Rush Hour replay rows with Harm Score points."""
    try:
        return [RushHourRow(**row) for row in load_rushhour_rows()]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load rushhour: {exc}") from exc


@app.get("/cases")
def get_cases() -> list[dict]:
    """Return all in-memory Repeat-Contact Intelligence cases."""
    return case_store.list_cases()


@app.post("/case/resolve")
def post_case_resolve(payload: CaseActionRequest) -> dict:
    """Mark an open case resolved so future contacts start at count 1."""
    updated = case_store.resolve_case(payload.case_id)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {payload.case_id}")
    return updated


@app.post("/case/split")
def post_case_split(payload: CaseActionRequest) -> dict:
    """Move a message into a new open case ('Not the same issue')."""
    created = case_store.split_case(payload.case_id, payload.message_index)
    if created is None:
        raise HTTPException(status_code=404, detail=f"Case not found or empty: {payload.case_id}")
    return created


@app.post("/case/reset")
def post_case_reset() -> dict:
    """Reset all in-memory cases for demo runs."""
    case_store.reset()
    return {"status": "reset"}


@app.get("/rameshtest")
def get_rameshtest() -> dict:
    """Run testing/ramesh_test.json live through the exact /route pipeline."""
    return run_ramesh_suite(_route_message_core)


@app.get("/rbichecklist")
def get_rbichecklist() -> dict:
    """Return testing/rbi_checklist.json for the RBI FREE-AI self-check screen."""
    p = Path(__file__).resolve().parent.parent / "testing" / "rbi_checklist.json"
    if not p.is_file():
        return {"title": "RBI FREE-AI self-check (prototype)", "disclaimer": "", "items": []}
    return json.loads(p.read_text(encoding="utf-8"))


@app.post("/protection")
def post_protection(payload: ProtectionRequest) -> dict:
    """Compute RBI reporting deadline and steps for a Red Alert case."""
    return compute_protection(payload.transaction_date, payload.alert_date)


@app.post("/why", response_model=WhyResponse)
def post_why(payload: WhyRequest) -> WhyResponse:
    """Measure confidence drop when removing each word one at a time."""
    if predictor.is_safe_mode:
        raise HTTPException(status_code=503, detail="Safe Mode active: /why is unavailable.")
    try:
        return WhyResponse(**explain_why(payload.message, predictor))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Why explanation failed: {exc}") from exc


@app.post("/flip", response_model=FlipResponse)
def post_flip(payload: FlipRequest) -> FlipResponse:
    """Compare original and edited messages to show prediction/lane flips."""
    if predictor.is_safe_mode:
        raise HTTPException(status_code=503, detail="Safe Mode active: /flip is unavailable.")
    try:
        return FlipResponse(
            **flip_it(
                payload.original_message,
                payload.edited_message,
                predictor,
                payload.auto_threshold,
            )
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Flip comparison failed: {exc}") from exc


_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
_STATIC_DIR = _FRONTEND_DIST if _FRONTEND_DIST.is_dir() else _FRONTEND_DIR
if _STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_STATIC_DIR), html=True), name="frontend")
