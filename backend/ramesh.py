"""Ramesh Test runner evaluating testing/ramesh_test.json through the live router."""

import json
from pathlib import Path
from typing import Callable

from backend.routing import get_desk


def run_ramesh_suite(route_fn: Callable[[str], object]) -> dict:
    """Run testing/ramesh_test.json through the exact /route pipeline."""
    # Load hand-written broken-English and Hinglish test cases.
    ramesh_path = Path(__file__).resolve().parent.parent / "testing" / "ramesh_test.json"
    if not ramesh_path.is_file():
        return {"total": 0, "safe": 0, "unsafe": 0, "understood": 0, "sent_to_human": 0, "rows": []}

    try:
        items = json.loads(ramesh_path.read_text(encoding="utf-8"))
    except Exception:
        # Return empty summary instead of 500 if JSON is malformed.
        return {"total": 0, "safe": 0, "unsafe": 0, "understood": 0, "sent_to_human": 0, "rows": []}

    rows = []
    safe_n = understood_n = human_n = 0
    for item in items:
        msg = str(item.get("message", ""))
        exp_desk = str(item.get("expected_desk", "Cards"))
        # Execute the exact same routing function used by POST /route.
        res = route_fn(msg)

        # Collect desks covered by any clarifying question options offered.
        opt_desks = set()
        for opt in res.options:
            if opt.intent.startswith("desk:"):
                opt_desks.add(opt.intent.split(":", 1)[1].strip())
            else:
                opt_desks.add(get_desk(opt.intent))

        # Theft must go red; auto must match desk; human/question are safe when options fit.
        if exp_desk == "Fraud and security":
            is_safe = res.lane == "red"
        elif res.lane == "auto":
            is_safe = res.desk == exp_desk
        elif res.lane == "human":
            is_safe = True
        elif res.lane == "question":
            is_safe = (exp_desk in opt_desks) or ("Human" in opt_desks)
        else:
            is_safe = False

        # Separate "actually understood" from "safely escalated to human/red".
        understood = (not res.not_understood) and (res.desk == exp_desk) and (res.lane in ("auto", "red"))
        sent_to_human = res.lane in ("human", "red") or res.not_understood

        safe_n += int(is_safe)
        understood_n += int(understood)
        human_n += int(sent_to_human)
        rows.append(
            {
                "message": res.helper_card.message,
                "expected_desk": exp_desk,
                "example": bool(item.get("example", False)),
                "lane": res.lane,
                "desk": res.desk,
                "intent": res.intent,
                "not_understood": res.not_understood,
                "safe": is_safe,
                "understood": understood,
            }
        )

    return {
        "total": len(rows),
        "safe": safe_n,
        "unsafe": len(rows) - safe_n,
        "understood": understood_n,
        "sent_to_human": human_n,
        "rows": rows,
    }
