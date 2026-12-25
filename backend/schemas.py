"""Pydantic schemas enforcing the IntentFit API contract."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

MAX_MESSAGE_LENGTH = 500


def _validate_message_text(value: str) -> str:
    """Trim whitespace and enforce non-empty, <= 500 char message rule."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("message must not be empty")
    if len(cleaned) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"message must be at most {MAX_MESSAGE_LENGTH} characters")
    return cleaned


class RouteRequest(BaseModel):
    """Input payload for POST /route."""

    message: str = Field(..., description="Customer support message (max 500 chars)")
    auto_threshold: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional override for auto-routing confidence threshold",
    )

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class AnswerRequest(BaseModel):
    """Input payload for POST /answer after a clarifying question click."""

    message: str = Field(..., description="Original customer message (max 500 chars)")
    intent: str = Field(..., min_length=1, description="Intent selected by customer")

    @field_validator("message")
    @classmethod
    def check_message(cls, value: str) -> str:
        """Validate and normalize customer message length."""
        return _validate_message_text(value)


class FeedbackRequest(BaseModel):
    """Input payload for POST /feedback (Fool My Bot corrections)."""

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
    prob: float = Field(..., ge=0.0, le=1.0)


class HelperCard(BaseModel):
    """Agent summary card attached to every route result."""

    message: str
    top3: list[TopPrediction]
    shortlist_size: int = Field(..., ge=0)
    desk_confidence: float = Field(..., ge=0.0, le=1.0)
    urgency: Literal["high", "normal"]
    reason: str


class RouteResponse(BaseModel):
    """Output payload for POST /route and POST /answer."""

    lane: Literal["auto", "question", "red", "human"]
    intent: str
    desk: str
    reply: str
    options: list[QuestionOption]
    helper_card: HelperCard


class IntentItem(BaseModel):
    """Single intent-to-desk mapping entry for GET /intents."""

    intent: str
    desk: str


class HealthResponse(BaseModel):
    """Output payload for GET /health."""

    mode: Literal["mock", "model"]


class FeedbackResponse(BaseModel):
    """Output payload for POST /feedback."""

    status: Literal["saved"]


class ReplayScore(BaseModel):
    """Baseline or our model outcome for one Rush Hour replay row."""

    desk: str
    points: float
    lane: Optional[str] = None


class RushHourRow(BaseModel):
    """Single replay row returned by GET /rushhour."""

    message: str
    true_desk: str
    baseline: ReplayScore
    ours: ReplayScore


class WhyRequest(BaseModel):
    """Input payload for POST /why."""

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
    intent_changed: bool
    lane_changed: bool
    desk_changed: bool

