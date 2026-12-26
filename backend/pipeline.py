"""Core routing, Safe Mode, collision resolution, and repeat-contact helpers."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

from backend.collisions import resolve_question
from backend.gemini_fallback import ask_gemini_fallback
from backend.language_guard import BILINGUAL_TOPIC_OPTIONS, check_language_guard
from backend.multilingual_copy import get_lang_text
from backend.multilingual_pipeline import route_multilingual_message
from backend.protection import compute_protection
from backend.routing import choose_lane, get_desk, has_red_word
from backend.schemas import AnswerRequest, RouteResponse
from backend.security import mask_secrets
from backend.smalltalk import DESK_GUIDANCE, DESK_MCQ_FOLLOWUPS, match_smalltalk
from backend.translate import normalize_chat_language, normalize_devanagari_digits


def has_red_word_safe(masked_message: str) -> bool:
    """Delegate red-word detection to the shared routing helper."""
    return has_red_word(masked_message)


def build_safe_mode_response(masked_message: str, reason: str) -> RouteResponse:
    """Return an honest Safe Mode route (never HTTP 500, never mock)."""
    is_red = has_red_word_safe(masked_message)
    lane = "red" if is_red else "human"
    desk = "Fraud and security" if is_red else "Cards"
    reply = (
        "Safe Mode is active: we flagged urgent safety keywords and routed your message to Fraud and security for human review."
        if is_red
        else "Safe Mode is active: our AI is offline, so a human support specialist will review your message."
    )
    return RouteResponse(
        lane=lane,
        intent="unknown",
        desk=desk,
        reply=reply,
        options=[],
        safe_mode=True,
        not_understood=False,
        protection=compute_protection() if is_red else None,
        helper_card={
            "message": masked_message,
            "top3": [],
            "shortlist_size": 0,
            "desk_confidence": 0.0,
            "urgency": "high" if is_red else "normal",
            "reason": reason or "Safe Mode: AI is off. A human will check your message.",
        },
    )


def apply_repeat_intel(
    res: RouteResponse,
    case_store,
    customer_id: Optional[str],
    masked_message: str,
    safe_mode: bool,
) -> RouteResponse:
    """Track open case for customer_id and escalate on >= 3 contacts (red stays red)."""
    repeat = case_store.record_route(
        customer_id=customer_id,
        masked_message=masked_message,
        desk=res.desk,
        intent=res.intent,
        safe_mode=safe_mode,
    )
    if repeat is None:
        return res

    res.repeat = repeat
    if repeat["escalate"]:
        if res.lane != "red":
            res.lane = "human"
            res.options = []
            res.reply = (
                "We can see you have written to us before about this issue, so we are "
                "escalating your message for priority review by a senior support specialist."
            )
        res.helper_card.urgency = "high"
        res.helper_card.reason = (
            f"Repeated unresolved issue: {repeat['contact_count']} contacts about {res.desk}. "
            "Priority escalation recommended."
        )
    elif repeat["contact_count"] == 2:
        res.helper_card.reason = f"Repeat contact (2nd message) · {res.helper_card.reason}"
    return res


def route_message_core(
    message: str,
    predictor,
    replies_store,
    case_store,
    auto_threshold: float | None = None,
    customer_id: Optional[str] = None,
    language: Optional[str] = "en",
    last_intent: Optional[str] = None,
    last_desk: Optional[str] = None,
) -> RouteResponse:
    """Shared routing pipeline used by POST /route and GET /rameshtest."""
    # Convert Devanagari digits (०-९) to 0-9, then mask card/account/Aadhaar/PIN/OTP/passwords.
    masked = mask_secrets(normalize_devanagari_digits(message))
    is_red_kw = has_red_word_safe(masked)

    # Check red/fraud words before small talk so "hi my card is stolen" goes to red.
    if not is_red_kw:
        st = match_smalltalk(masked)
        if st is not None:
            return RouteResponse(
                lane="question",
                intent="smalltalk",
                desk="Cards",
                reply=st["reply"],
                options=BILINGUAL_TOPIC_OPTIONS if st["show_topics"] else [],
                safe_mode=predictor.is_safe_mode,
                not_understood=False,
                smalltalk=True,
                protection=None,
                helper_card={
                    "message": masked,
                    "top3": [],
                    "shortlist_size": len(BILINGUAL_TOPIC_OPTIONS) if st["show_topics"] else 0,
                    "desk_confidence": 0.0,
                    "urgency": "normal",
                    "reason": f"Small talk matched ({st['type']}); no ticket created.",
                },
            )

    multi_res = route_multilingual_message(
        masked=masked,
        language=language or "en",
        predictor=predictor,
        replies_store=replies_store,
        auto_threshold=auto_threshold,
        has_red_word_fn=has_red_word_safe,
    )
    if multi_res is not None:
        return apply_repeat_intel(
            multi_res, case_store, customer_id, masked, safe_mode=predictor.is_safe_mode
        )
    if predictor.is_safe_mode:
        res = build_safe_mode_response(masked, predictor.safe_reason)
        return apply_repeat_intel(res, case_store, customer_id, masked, safe_mode=True)

    try:
        # Step 3: Run model directly on red-word messages, else run language guard first.
        if is_red_kw:
            probs = predictor.predict_probs(masked)
            default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
            threshold = default_auto if auto_threshold is None else auto_threshold
            decision = choose_lane(
                masked, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
            )
        else:
            # Detect Devanagari, Hinglish, or >60% OOV words and ask topic.
            lang = check_language_guard(masked)
            if lang["not_understood"]:
                res = RouteResponse(
                    lane="question",
                    intent="unknown",
                    desk="Cards",
                    reply="We may not have understood your message clearly. Please pick a topic below so a team member can help:",
                    options=BILINGUAL_TOPIC_OPTIONS,
                    safe_mode=False,
                    not_understood=True,
                    protection=None,
                    helper_card={
                        "message": masked,
                        "top3": [],
                        "shortlist_size": len(BILINGUAL_TOPIC_OPTIONS),
                        "desk_confidence": 0.0,
                        "urgency": "normal",
                        "reason": lang["reason"],
                    },
                )
                return apply_repeat_intel(res, case_store, customer_id, masked, safe_mode=False)

            # Run DistilBERT inference and apply 5-step lane rules.
            probs = predictor.predict_probs(masked)
            top_p = max(probs.values()) if probs else 0.0
            if (
                last_intent
                and last_intent not in ("smalltalk", "unknown", "none_of_these")
                and not last_intent.startswith("desk:")
                and len(masked.split()) <= 6
                and top_p < 0.65
            ):
                # Short follow-up ("still not working", "tried that"): re-score with prior intent context.
                ctx_text = f"{masked} (regarding {last_intent.replace('_', ' ')})"
                probs = predictor.predict_probs(ctx_text)
            default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
            threshold = default_auto if auto_threshold is None else auto_threshold
            decision = choose_lane(
                masked, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
            )

        # Step 4: Resolve collision question or attach topic buttons on low-confidence human review.
        options = []
        collision_info = None
        if decision["lane"] == "question":
            resolved = resolve_question(decision["shortlist"], replies_store)
            options = resolved["options"]
            reply = resolved["question"]
            collision_info = {
                "confused": resolved["confused"],
                "asked": resolved["question"],
                "picked": None,
            }
        else:
            top_prob = max(probs.values()) if probs else 0.0
            if decision["lane"] == "human":
                options = BILINGUAL_TOPIC_OPTIONS
            if decision["lane"] == "human" and top_prob < 0.40:
                # Outside the 77 trained intents: try 5-key Gemini fallback before human prompt.
                gemini_reply = ask_gemini_fallback(masked)
                if gemini_reply:
                    reply = gemini_reply
                    decision["reason"] = "Outside 77 banking intents; answered via AI fallback."
                else:
                    reply = (
                        "I want to make sure you get the right help for this. "
                        "Please pick the closest topic below or share one more detail—a team member will review it too."
                    )
            else:
                reply = replies_store.get_reply(
                    intent=decision["intent"],
                    lane=decision["lane"],
                    desk=decision["desk"],
                    is_mock=(predictor.mode == "mock"),
                )
                tip = DESK_GUIDANCE.get(decision["desk"], "")
                if tip and decision["intent"] not in ("unknown", "none_of_these"):
                    reply = f"{reply} {tip}"

        # Step 5: Attach RBI Protection Clock for red alerts and track repeat contacts.
        res = RouteResponse(
            lane=decision["lane"],
            intent=decision["intent"],
            desk=decision["desk"],
            reply=reply,
            options=options,
            safe_mode=False,
            not_understood=False,
            protection=compute_protection() if decision["lane"] == "red" else None,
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
                "collision_info": collision_info,
            },
        )
        return apply_repeat_intel(res, case_store, customer_id, masked, safe_mode=False)
    except Exception as exc:
        # Degrade safely to Safe Mode instead of returning HTTP 500.
        res = build_safe_mode_response(masked, f"Safe Mode: {exc}")
        return apply_repeat_intel(res, case_store, customer_id, masked, safe_mode=True)


from backend.answer_handler import handle_answer_core  # noqa: E402,F401
