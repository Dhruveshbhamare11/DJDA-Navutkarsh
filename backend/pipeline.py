"""Core routing, Safe Mode, collision resolution, and repeat-contact helpers."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

from backend.collisions import resolve_question
from backend.language_guard import BILINGUAL_TOPIC_OPTIONS, check_language_guard
from backend.multilingual_copy import get_lang_text
from backend.multilingual_pipeline import route_multilingual_message
from backend.protection import compute_protection
from backend.routing import RED_WORDS, choose_lane, get_desk
from backend.schemas import AnswerRequest, RouteResponse
from backend.security import mask_secrets
from backend.translate import normalize_chat_language, normalize_devanagari_digits


def has_red_word_safe(masked_message: str) -> bool:
    """Check red keywords with simple negation guard."""
    lower_msg = masked_message.lower()
    for neg in ("no fraud", "not fraud", "not a scam", "not hacked", "not stolen"):
        lower_msg = lower_msg.replace(neg, "")
    return any(word in lower_msg for word in RED_WORDS)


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
) -> RouteResponse:
    """Shared routing pipeline used by POST /route and GET /rameshtest."""
    # Convert Devanagari digits (०-९) to 0-9, then mask card numbers, PINs, and OTPs.
    masked = mask_secrets(normalize_devanagari_digits(message))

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
        # Step 1: Check English & Hinglish red words before language guard.
        if has_red_word_safe(masked):
            probs = predictor.predict_probs(masked)
            default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
            threshold = default_auto if auto_threshold is None else auto_threshold
            decision = choose_lane(
                masked, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
            )
        else:
            # Step 2: Detect Devanagari, Hinglish, or >60% OOV words and ask topic.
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

            # Step 3: Run DistilBERT inference and apply 5-step lane rules.
            probs = predictor.predict_probs(masked)
            default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
            threshold = default_auto if auto_threshold is None else auto_threshold
            decision = choose_lane(
                masked, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
            )

        # Step 4: Resolve collision question (up to 3 shortlist options + None of these).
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
            reply = replies_store.get_reply(
                intent=decision["intent"],
                lane=decision["lane"],
                desk=decision["desk"],
                is_mock=(predictor.mode == "mock"),
            )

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


def handle_answer_core(
    payload: AnswerRequest,
    predictor,
    replies_store,
    case_store,
) -> RouteResponse:
    """Finalize routing for POST /answer (77 intents, desk:*, or none_of_these)."""
    masked = mask_secrets(payload.message)
    cinfo = {
        "confused": payload.confused_intents or [],
        "asked": payload.asked_question,
        "picked": payload.intent,
    }
    if payload.intent == "none_of_these":
        lang = normalize_chat_language(payload.language)
        repeat = case_store.move_answer_desk(payload.customer_id, masked, "Cards", "none_of_these")
        return RouteResponse(
            lane="human",
            intent="none_of_these",
            desk="Cards",
            reply=(
                get_lang_text(lang, "human_reply")
                if lang in ("hi", "mr")
                else "Thank you for letting us know. A human support specialist will review your message."
            ),
            options=[],
            safe_mode=predictor.is_safe_mode,
            not_understood=False,
            protection=None,
            repeat=repeat,
            helper_card={
                "message": masked,
                "top3": [],
                "shortlist_size": 0,
                "desk_confidence": 0.0,
                "urgency": "normal",
                "reason": "Customer selected 'None of these'; escalated to human review.",
                "collision_info": {**cinfo, "picked": "None of these"},
            },
        )

    if payload.intent.startswith("desk:"):
        raw_desk = payload.intent.split(":", 1)[1].strip()
        if raw_desk == "Fraud and security":
            lane, desk, urgency = "red", "Fraud and security", "high"
        elif raw_desk == "Human" or not raw_desk:
            lane, desk, urgency = "human", "Cards", "normal"
        else:
            lane, desk, urgency = "human", raw_desk, "normal"
        reply = replies_store.get_reply(
            intent="unknown",
            lane=lane,
            desk=desk,
            is_mock=(predictor.mode == "mock"),
        )
        repeat = case_store.move_answer_desk(payload.customer_id, masked, desk, payload.intent)
        return RouteResponse(
            lane=lane,
            intent=payload.intent,
            desk=desk,
            reply=reply,
            options=[],
            safe_mode=predictor.is_safe_mode,
            not_understood=False,
            protection=compute_protection() if lane == "red" else None,
            repeat=repeat,
            helper_card={
                "message": masked,
                "top3": [],
                "shortlist_size": 1,
                "desk_confidence": 0.0,
                "urgency": urgency,
                "reason": f"Customer selected bilingual topic '{payload.intent}'; routed to {desk}.",
                "collision_info": cinfo,
            },
        )

    desk = get_desk(payload.intent)
    reply = replies_store.get_reply(
        intent=payload.intent,
        lane="auto",
        desk=desk,
        is_mock=(predictor.mode == "mock"),
    )
    repeat = case_store.move_answer_desk(payload.customer_id, masked, desk, payload.intent)
    return RouteResponse(
        lane="auto",
        intent=payload.intent,
        desk=desk,
        reply=reply,
        options=[],
        safe_mode=predictor.is_safe_mode,
        not_understood=False,
        protection=None,
        repeat=repeat,
        helper_card={
            "message": masked,
            "top3": [{"intent": payload.intent, "prob": 1.0}],
            "shortlist_size": 1,
            "desk_confidence": 1.0,
            "urgency": "high" if desk == "Fraud and security" else "normal",
            "reason": f"Customer confirmed intent '{payload.intent}' via clarifying question.",
            "collision_info": cinfo,
        },
    )
