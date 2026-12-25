"""In-memory Repeat-Contact Intelligence case store (Feature B)."""

from datetime import datetime, timezone
import time
from typing import Optional

_SEVEN_DAYS_SECS = 7 * 24 * 3600
_DUPLICATE_WINDOW_SECS = 60.0


class CaseStore:
    """Tracks open customer cases by (customer_id, desk) within a 7-day window."""

    def __init__(self) -> None:
        self._cases: list[dict] = []
        self._next_id: int = 1

    def reset(self) -> None:
        """Clear all in-memory cases (demo reset)."""
        self._cases = []
        self._next_id = 1

    def _find_open_case(self, customer_id: str, desk: str, now_ts: float, safe_mode: bool) -> Optional[dict]:
        """Match open case for customer within 7 days (customer-only in Safe Mode)."""
        # Scan newest cases first so we attach to the most recent active thread.
        for case in reversed(self._cases):
            if case["status"] != "open" or case["customer_id"] != customer_id:
                continue
            # Expire matching after 7 days so old resolved/stale issues start fresh.
            if (now_ts - case["last_epoch"]) > _SEVEN_DAYS_SECS:
                continue
            # In Safe Mode, desk is unknown so we match solely by customer_id.
            if safe_mode or case["desk"] == desk or case["desk"] == "Safe Mode":
                return case
        return None

    def _format_repeat(self, case: dict) -> dict:
        count = len(case["messages"])
        return {
            "case_id": case["case_id"],
            "contact_count": count,
            "escalate": count >= 3,
            "history": [m["text"] for m in case["messages"]],
        }

    def record_route(
        self,
        customer_id: Optional[str],
        masked_message: str,
        desk: str,
        intent: str,
        safe_mode: bool = False,
        now_ts: Optional[float] = None,
    ) -> Optional[dict]:
        """Record a real /route contact when customer_id is provided; skip 60s duplicates."""
        try:
            # Skip tracking when no demo customer_id is selected.
            cid = (customer_id or "").strip()
            if not cid:
                return None

            ts = time.time() if now_ts is None else now_ts
            iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
            target_desk = "Safe Mode" if safe_mode else desk
            case = self._find_open_case(cid, target_desk, ts, safe_mode)

            # Deduplicate accidental double-clicks or refreshes within 60 seconds.
            if case is not None and case["messages"]:
                last_msg = case["messages"][-1]
                if last_msg["text"] == masked_message and (ts - last_msg["epoch"]) <= _DUPLICATE_WINDOW_SECS:
                    return self._format_repeat(case)

            # Create a new open case when no recent matching thread exists.
            if case is None:
                case = {
                    "case_id": f"CASE-{self._next_id:03d}",
                    "customer_id": cid,
                    "desk": target_desk,
                    "intents": [],
                    "messages": [],
                    "last_epoch": ts,
                    "last_updated": iso,
                    "status": "open",
                }
                self._next_id += 1
                self._cases.append(case)
            elif not safe_mode and case["desk"] == "Safe Mode":
                # Upgrade Safe Mode desk once the AI model is back online.
                case["desk"] = desk

            if intent and intent not in case["intents"]:
                case["intents"].append(intent)
            case["messages"].append({"text": masked_message, "intent": intent, "ts": iso, "epoch": ts})
            case["last_epoch"] = ts
            case["last_updated"] = iso
            return self._format_repeat(case)
        except Exception:
            # Never crash /route if in-memory case tracking encounters unexpected input.
            return None

    def move_answer_desk(
        self,
        customer_id: Optional[str],
        masked_message: str,
        new_desk: str,
        new_intent: str,
    ) -> Optional[dict]:
        """Move a message to the case for new_desk when /answer selects a different desk."""
        cid = (customer_id or "").strip()
        if not cid:
            return None

        now_ts = time.time()
        for case in reversed(self._cases):
            if case["status"] == "open" and case["customer_id"] == cid and case["messages"]:
                if case["messages"][-1]["text"] == masked_message:
                    if case["desk"] == new_desk:
                        if new_intent not in case["intents"]:
                            case["intents"].append(new_intent)
                        return self._format_repeat(case)
                    case["messages"].pop()
                    if not case["messages"]:
                        self._cases.remove(case)
                    break

        return self.record_route(cid, masked_message, new_desk, new_intent, safe_mode=False, now_ts=now_ts)

    def resolve_case(self, case_id: str) -> Optional[dict]:
        """Mark an open case resolved so future contacts start at count 1."""
        for case in self._cases:
            if case["case_id"] == case_id:
                case["status"] = "resolved"
                return self.serialize_case(case)
        return None

    def split_case(self, case_id: str, message_index: int = -1) -> Optional[dict]:
        """Move one message out of case_id into a new open case ('Not the same issue')."""
        for case in self._cases:
            if case["case_id"] == case_id and case["messages"]:
                idx = message_index if -len(case["messages"]) <= message_index < len(case["messages"]) else -1
                moved = case["messages"].pop(idx)
                if not case["messages"]:
                    self._cases.remove(case)
                new_case = {
                    "case_id": f"CASE-{self._next_id:03d}",
                    "customer_id": case["customer_id"],
                    "desk": case["desk"],
                    "intents": [moved["intent"]] if moved.get("intent") else [],
                    "messages": [moved],
                    "last_epoch": moved["epoch"],
                    "last_updated": moved["ts"],
                    "status": "open",
                }
                self._next_id += 1
                self._cases.append(new_case)
                return self.serialize_case(new_case)
        return None

    def serialize_case(self, case: dict) -> dict:
        count = len(case["messages"])
        return {
            "case_id": case["case_id"],
            "customer_id": case["customer_id"],
            "desk": case["desk"],
            "intents": list(case["intents"]),
            "messages": [m["text"] for m in case["messages"]],
            "contact_count": count,
            "escalate": count >= 3,
            "last_updated": case["last_updated"],
            "status": case["status"],
        }

    def list_cases(self) -> list[dict]:
        """Return all cases (newest first)."""
        return [self.serialize_case(c) for c in reversed(self._cases)]
