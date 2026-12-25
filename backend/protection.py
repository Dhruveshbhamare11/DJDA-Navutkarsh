"""RBI customer-liability Protection Clock calculator for Red Alert messages (Phase 3)."""

from datetime import date, timedelta
import json
from pathlib import Path
from typing import Optional

_CONFIG_PATH = Path(__file__).resolve().parent / "protection_config.json"


def _load_config() -> dict:
    """Load editable RBI rules and bank holiday list from protection_config.json."""
    try:
        if _CONFIG_PATH.is_file():
            return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {
        "pre_2027_cutoff": "2026-12-31",
        "pre_2027_working_days": 3,
        "post_2027_calendar_days": 5,
        "holidays": ["2026-12-25"],
        "steps": [
            "Freeze your card immediately",
            "Tell your bank right away",
            "Call 1930 or report at cybercrime.gov.in",
            "Keep screenshots, bank alerts, and transaction IDs",
        ],
        "disclaimer": "Estimate only. Conditions apply, for example if an OTP or PIN was shared. Confirm with your bank.",
    }


def _is_working_day(day: date, holidays: set[date]) -> bool:
    """Return True if day is not a Sunday, 2nd/4th Saturday, or listed bank holiday."""
    if day in holidays:
        return False
    if day.weekday() == 6:  # Sunday
        return False
    if day.weekday() == 5:  # Saturday: 2nd and 4th Saturdays are bank holidays
        nth_saturday = (day.day - 1) // 7 + 1
        if nth_saturday in (2, 4):
            return False
    return True


def _parse_iso(raw: Optional[str]) -> Optional[date]:
    if not raw or not str(raw).strip():
        return None
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        return None


def compute_protection(
    transaction_date: Optional[str] = None,
    alert_date: Optional[str] = None,
    today: Optional[date] = None,
) -> dict:
    """Compute reporting deadline, countdown, steps, and disclaimer from RBI rules."""
    cfg = _load_config()
    ref_today = today or date.today()
    cutoff = date.fromisoformat(cfg.get("pre_2027_cutoff", "2026-12-31"))
    holidays = {date.fromisoformat(h) for h in cfg.get("holidays", [])}
    steps = list(cfg.get("steps", []))
    disclaimer = str(
        cfg.get(
            "disclaimer",
            "Estimate only. Conditions apply, for example if an OTP or PIN was shared. Confirm with your bank.",
        )
    )

    tx = _parse_iso(transaction_date)
    alert = _parse_iso(alert_date)

    # Determine which rule regime applies when dates are provided.
    anchor_for_regime = tx or alert
    if anchor_for_regime is None:
        return {
            "status": "report_now",
            "headline": "Report now",
            "deadline": None,
            "days_left": None,
            "rule": "Enter transaction and bank alert dates to estimate your reporting deadline.",
            "steps": steps,
            "disclaimer": disclaimer,
        }

    if anchor_for_regime <= cutoff:
        if alert is None:
            return {
                "status": "report_now",
                "headline": "Report now",
                "deadline": None,
                "days_left": None,
                "rule": "Pre-31 Dec 2026 rule: report within 3 working days of receiving the bank alert.",
                "steps": steps,
                "disclaimer": disclaimer,
            }
        # Count 3 working days after alert date (excluding alert day itself).
        needed = int(cfg.get("pre_2027_working_days", 3))
        cursor = alert
        counted = 0
        while counted < needed:
            cursor += timedelta(days=1)
            if _is_working_day(cursor, holidays):
                counted += 1
        deadline = cursor
        rule_text = "On or before 31 Dec 2026: report within 3 working days of the bank alert (excluding Sundays, 2nd/4th Saturdays, and bank holidays)."
    else:
        if tx is None:
            return {
                "status": "report_now",
                "headline": "Report now",
                "deadline": None,
                "days_left": None,
                "rule": "On or after 1 Jan 2027: report within 5 calendar days of the transaction to your bank and cybercrime.gov.in / 1930.",
                "steps": steps,
                "disclaimer": disclaimer,
            }
        cal_days = int(cfg.get("post_2027_calendar_days", 5))
        deadline = tx + timedelta(days=cal_days)
        rule_text = "On or after 1 Jan 2027: report within 5 calendar days of the transaction to your bank, and report to cybercrime.gov.in or 1930."

    days_left = (deadline - ref_today).days
    if days_left < 0:
        status = "passed_report_now"
        headline = f"Deadline passed ({deadline.isoformat()}) — report now"
    elif days_left == 0:
        status = "due_today"
        headline = f"Report today ({deadline.isoformat()})"
    else:
        status = "active"
        headline = f"{days_left} day(s) left — report by {deadline.isoformat()}"

    return {
        "status": status,
        "headline": headline,
        "deadline": deadline.isoformat(),
        "days_left": days_left,
        "rule": rule_text,
        "steps": steps,
        "disclaimer": disclaimer,
    }
