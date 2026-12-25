"""FastAPI entry point for the IntentFit backend (Steps 2-8)."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.explain import explain_why, flip_it
from backend.harm_score import load_rushhour_rows
from backend.predictor import IntentPredictor
from backend.replies_loader import RepliesStore
from backend.routing import choose_lane, get_desk
from backend.schemas import (
    AnswerRequest,
    FeedbackRequest,
    FeedbackResponse,
    FlipRequest,
    FlipResponse,
    HealthResponse,
    IntentItem,
    RouteRequest,
    RouteResponse,
    RushHourRow,
    WhyRequest,
    WhyResponse,
)
from backend.security import mask_secrets
from backend.storage import save_masked_feedback

app = FastAPI(
    title="IntentFit Backend",
    description="Fintech intent routing API",
    version="0.3.0",
)

# Allow Person 3's local frontend (file://, localhost, 127.0.0.1) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Loaded once at startup so inference stays fast and works offline.
predictor = IntentPredictor()
replies_store = RepliesStore()


@app.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Report whether the server is running in mock or real model mode."""
    return HealthResponse(mode=predictor.mode)


@app.get("/intents", response_model=list[IntentItem])
def get_intents() -> list[IntentItem]:
    """Return the list of supported banking intents and their assigned desks."""
    try:
        return [IntentItem(**item) for item in predictor.list_intents()]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load intents: {exc}") from exc


@app.post("/route", response_model=RouteResponse)
def post_route(payload: RouteRequest) -> RouteResponse:
    """Mask secrets, predict intents, apply 5-step lane rules, and attach reply."""
    try:
        # Mask card numbers, PINs, and OTPs before prediction or logging.
        masked = mask_secrets(payload.message)
        probs = predictor.predict_probs(masked)
        # Allow Mistake Price slider to override default auto threshold from router.json.
        default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
        threshold = default_auto if payload.auto_threshold is None else payload.auto_threshold
        decision = choose_lane(
            masked, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
        )

        # Populate 2 clickable options only when lane == 'question'.
        options = []
        if decision["lane"] == "question":
            options = [
                {
                    "intent": intent_name,
                    "label": replies_store.get_question_label(intent_name),
                }
                for intent_name, _ in decision["shortlist"][:2]
            ]

        # Fetch pre-written caring reply (never promises refunds or timelines).
        reply = replies_store.get_reply(
            intent=decision["intent"],
            lane=decision["lane"],
            desk=decision["desk"],
            is_mock=(predictor.mode == "mock"),
        )

        # Assemble final RouteResponse with masked helper_card.
        return RouteResponse(
            lane=decision["lane"],
            intent=decision["intent"],
            desk=decision["desk"],
            reply=reply,
            options=options,
            helper_card={
                "message": masked,
                "top3": [
                    {"intent": name, "prob": round(prob, 4)}
                    for name, prob in decision["top3"]
                ],
                "shortlist_size": len(decision["shortlist"]),
                "desk_confidence": decision["desk_confidence"],
                "urgency": decision["urgency"],
                "reason": decision["reason"],
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Routing failed: {exc}") from exc


def _validate_known_intent(intent_name: str) -> None:
    """Reject unknown intent names with 422 instead of silently accepting them."""
    try:
        # Build the authoritative set of 77 supported intents from the active predictor.
        known = {item["intent"] for item in predictor.list_intents()}
    except Exception as exc:
        # Surface predictor lookup failures clearly rather than masking them as 422.
        raise HTTPException(status_code=500, detail=f"Intent catalog unavailable: {exc}") from exc
    if intent_name not in known:
        raise HTTPException(status_code=422, detail=f"Unknown intent: '{intent_name}'")


@app.post("/answer", response_model=RouteResponse)
def post_answer(payload: AnswerRequest) -> RouteResponse:
    """Finalize routing after a customer clicks one of the clarifying options."""
    _validate_known_intent(payload.intent)
    try:
        masked = mask_secrets(payload.message)
        desk = get_desk(payload.intent)
        reply = replies_store.get_reply(
            intent=payload.intent,
            lane="auto",
            desk=desk,
            is_mock=(predictor.mode == "mock"),
        )
        return RouteResponse(
            lane="auto",
            intent=payload.intent,
            desk=desk,
            reply=reply,
            options=[],
            helper_card={
                "message": masked,
                "top3": [{"intent": payload.intent, "prob": 1.0}],
                "shortlist_size": 1,
                "desk_confidence": 1.0,
                "urgency": "high" if desk == "Fraud and security" else "normal",
                "reason": f"Customer confirmed intent '{payload.intent}' via clarifying question.",
            },
        )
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


@app.post("/why", response_model=WhyResponse)
def post_why(payload: WhyRequest) -> WhyResponse:
    """Measure confidence drop when removing each word one at a time."""
    try:
        return WhyResponse(**explain_why(payload.message, predictor))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Why explanation failed: {exc}") from exc


@app.post("/flip", response_model=FlipResponse)
def post_flip(payload: FlipRequest) -> FlipResponse:
    """Compare original and edited messages to show prediction/lane flips."""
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


# Serve built frontend/dist (or raw frontend/) at "/" when present, after all API routes.
_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
_STATIC_DIR = _FRONTEND_DIST if _FRONTEND_DIST.is_dir() else _FRONTEND_DIR
if _STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_STATIC_DIR), html=True), name="frontend")
