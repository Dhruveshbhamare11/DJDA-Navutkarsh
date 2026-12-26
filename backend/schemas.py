"""Pydantic schemas enforcing the IntentFit API contract."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

# Hard character cap required by PROJECT.md Section 11.
MAX_MESSAGE_LENGTH = 500


def _validate_message_text(value: str) -> str:
    """Trim whitespace and enforce non-empty, <= 500 char message rule."""
    try:
        # Strip surrounding whitespace before checking empty or length limits.
        cleaned = value.strip()
    except Exception as exc:
        raise ValueError("message must be a valid string") from exc
    if not cleaned:
        raise ValueError("message must not be empty")
    if len(cleaned) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"message must be at most {MAX_MESSAGE_LENGTH} characters")
    return cleaned


class RouteRequest(BaseModel):
    """Input payload for POST /route."""

    # Required customer message; validated to 1..500 characters.
    message: str = Field(..., description="Customer support message (max 500 chars)")
    # Optional threshold override controlled by the Mistake Price slider.
    auto_threshold: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional override for auto-routing confidence threshold",
    )
    customer_id: Optional[str] = Field(default=None, description="Optional demo customer id")
    language: Optional[str] = Field(default="en", description="Customer-chosen language: en, hi, mr")
    last_intent: Optional[str] = Field(default=None, description="Previous turn intent for follow-up context")
    last_desk: Optional[str] = Field(default=None, description="Previous turn desk for follow-up context")

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class AnswerRequest(BaseModel):
    """Input payload for POST /answer after a clarifying question click."""

    # Original message is re-validated and masked before finalizing route.
    message: str = Field(..., description="Original customer message (max 500 chars)")
    intent: str = Field(..., min_length=1, description="Intent selected by customer")
    customer_id: Optional[str] = None
    language: Optional[str] = "en"
    asked_question: Optional[str] = None
    confused_intents: Optional[list[str]] = None

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class FeedbackRequest(BaseModel):
    """Input payload for POST /feedback (Fool My Bot corrections)."""

    # Message will be masked by storage.py before writing to corrections.csv.
    message: str = Field(..., description="Customer message (max 500 chars)")
    correct_intent: str = Field(..., min_length=1, description="Verified true intent")

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class QuestionOption(BaseModel):
    """One clickable button shown when lane == 'question'."""

    intent: str
    label: str


class TopPrediction(BaseModel):
    """Single ranked intent prediction with probability."""

    intent: str
    # Probability is bounded to [0.0, 1.0].
    prob: float = Field(..., ge=0.0, le=1.0)


class HelperCard(BaseModel):
    """Agent summary card attached to every route result."""

    # Always contains the masked message, never raw card/PIN/OTP digits.
    message: str
    top3: list[TopPrediction]
    shortlist_size: int = Field(..., ge=0)
    desk_confidence: float = Field(..., ge=0.0, le=1.0)
    urgency: Literal["high", "normal"]
    reason: str
    collision_info: Optional[dict] = None
    language: Optional[str] = None
    original_message: Optional[str] = None
    translated_message: Optional[str] = None


class RouteResponse(BaseModel):
    """Output payload for POST /route and POST /answer."""

    # Four allowed safety lanes from PROJECT.md.
    lane: Literal["auto", "question", "red", "human"]
    intent: str
    desk: str
    reply: str
    # Non-empty only when lane == 'question'.
    options: list[QuestionOption]
    helper_card: HelperCard
    # Phase 1-3 contract additions (defaults preserve backward compatibility).
    safe_mode: bool = False
    not_understood: bool = False
    smalltalk: bool = False
    protection: Optional[dict] = None
    repeat: Optional[dict] = None


class IntentItem(BaseModel):
    """Single intent-to-desk mapping entry for GET /intents."""

    intent: str
    desk: str


class HealthResponse(BaseModel):
    """Output payload for GET /health."""

    # Switches from 'mock' to 'model' once backend/model/ is loaded.
    mode: Literal["mock", "model"]
    safe_mode: bool = False
    reason: str = ""


class SafeModeRequest(BaseModel):
    """Input payload for POST /safemode."""

    on: bool


class SafeModeResponse(BaseModel):
    """Output payload for POST /safemode."""

    safe_mode: bool
    reason: str


class ProtectionRequest(BaseModel):
    """Input payload for POST /protection."""

    transaction_date: Optional[str] = None
    alert_date: Optional[str] = None


class CaseActionRequest(BaseModel):
    """Input payload for POST /case/resolve and POST /case/split."""

    case_id: str = Field(..., min_length=1)
    message_index: int = -1


class FeedbackResponse(BaseModel):
    """Output payload for POST /feedback."""

    status: Literal["saved"]


class ReplayScore(BaseModel):
    """Baseline or our model outcome for one Rush Hour replay row."""

    desk: str
    points: float
    # Present on 'ours' rows; omitted on auto-only 'baseline' rows.
    lane: Optional[str] = None


class RushHourRow(BaseModel):
    """Single replay row returned by GET /rushhour."""

    message: str
    true_desk: str
    baseline: ReplayScore
    ours: ReplayScore


class WhyRequest(BaseModel):
    """Input payload for POST /why."""

    # Validated to 1..500 characters before word-removal probing.
    message: str = Field(..., description="Customer message (max 500 chars)")

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class WordImpact(BaseModel):
    """Confidence drop observed when removing a single word."""

    word: str
    drop: float
    new_prob: float


class WhyResponse(BaseModel):
    """Output payload for POST /why."""

    message: str
    intent: str
    desk: str
    base_prob: float
    # Sorted descending by drop so top signal words appear first.
    word_impacts: list[WordImpact]


class FlipRequest(BaseModel):
    """Input payload for POST /flip."""

    original_message: str = Field(..., description="Original message (max 500 chars)")
    edited_message: str = Field(..., description="Edited message (max 500 chars)")
    auto_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    @field_validator("original_message", "edited_message")
    @classmethod
    def check_messages(cls, value: str) -> str:
        """Validate and normalize both messages."""
        return _validate_message_text(value)


class FlipSummary(BaseModel):
    """Compact route summary for one side of Flip It comparison."""

    message: str
    lane: str
    intent: str
    desk: str
    top_prob: float


class FlipResponse(BaseModel):
    """Output payload for POST /flip."""

    original: FlipSummary
    flipped: FlipSummary
    # Boolean flags highlighting what changed after editing.
    intent_changed: bool
    lane_changed: bool
    desk_changed: bool

