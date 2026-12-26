"""Answer finalization for POST /answer (77 intents, desk:*, MCQ follow-ups, none_of_these)."""

from __future__ import annotations

from backend.multilingual_copy import get_lang_text
from backend.protection import compute_protection
from backend.routing import get_desk
from backend.schemas import AnswerRequest, RouteResponse
from backend.security import mask_secrets
from backend.smalltalk import DESK_GUIDANCE, DESK_MCQ_FOLLOWUPS
from backend.translate import normalize_chat_language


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
            reply = replies_store.get_reply(
                intent="unknown",
                lane=lane,
                desk=desk,
                is_mock=(predictor.mode == "mock"),
            )
            tip = DESK_GUIDANCE.get(desk, "")
            if tip:
                reply = f"{reply} {tip}"
        elif raw_desk == "Human" or not raw_desk:
            lane, desk, urgency = "human", "Cards", "normal"
            is_chat_prompt = "human specialist" not in masked.lower()
            if not is_chat_prompt:
                reply = (
                    "Got it — I'm connecting you with a human support specialist now. "
                    "A team member will review your conversation and assist you shortly."
                )
            else:
                reply = (
                    "No problem! Tell me in one sentence what happened (for example: a payment, "
                    "account access, currency exchange, or fee question) and I'll help you right away."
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
                    smalltalk=True,
                    protection=None,
                    repeat=repeat,
                    helper_card={
                        "message": masked,
                        "top3": [],
                        "shortlist_size": 0,
                        "desk_confidence": 0.0,
                        "urgency": urgency,
                        "reason": "Customer picked 'Something else'; awaiting details in chat.",
                        "collision_info": cinfo,
                    },
                )
        else:
            lane, desk, urgency = "human", raw_desk, "normal"
            if desk in DESK_MCQ_FOLLOWUPS and not predictor.is_safe_mode:
                mcq_reply, mcq_opts = DESK_MCQ_FOLLOWUPS[desk]
                return RouteResponse(
                    lane=lane,
                    intent=payload.intent,
                    desk=desk,
                    reply=mcq_reply,
                    options=mcq_opts,
                    safe_mode=predictor.is_safe_mode,
                    not_understood=False,
                    smalltalk=True,
                    protection=None,
                    repeat=None,
                    helper_card={
                        "message": masked,
                        "top3": [],
                        "shortlist_size": len(mcq_opts),
                        "desk_confidence": 0.0,
                        "urgency": urgency,
                        "reason": f"Asked MCQ follow-up for {desk} before routing.",
                        "collision_info": cinfo,
                    },
                )
            reply = replies_store.get_reply(
                intent="unknown",
                lane=lane,
                desk=desk,
                is_mock=(predictor.mode == "mock"),
            )
            tip = DESK_GUIDANCE.get(desk, "")
            if tip:
                reply = f"{reply} {tip}"
            reply = f"{reply} Tell me a bit more about what happened if you'd like specific steps."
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
