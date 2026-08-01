"""
Small decision helpers the agent uses to make judgment calls that a human
would otherwise make manually: is this item still eligible for return, and
what does a given platform error page most likely mean.

Kept rule-based (not a live LLM call) so behaviour is deterministic and
testable; swap in an LLM classifier later for messier free-text error pages
without changing the call sites in agent.py.
"""

import datetime as dt
from typing import Optional


def is_within_return_window(return_window: str, as_of: Optional[dt.date] = None) -> bool:
    """return_window is an ISO date string (the last eligible day)."""
    as_of = as_of or dt.date.today()
    try:
        deadline = dt.date.fromisoformat(str(return_window)[:10])
    except (ValueError, TypeError):
        # Unparseable window -> fail safe to "needs human review", not silent pass
        return False
    return as_of <= deadline


def classify_platform_message(page_text: str) -> str:
    """Maps a raw platform message/page text to one of our fixed status
    buckets, so downstream Excel write-back stays consistent regardless of
    exact platform wording."""
    text = (page_text or "").lower()

    if any(k in text for k in ["captcha", "unusual traffic", "verify you're human"]):
        return "blocked"
    if any(k in text for k in ["return window", "no longer eligible", "return period has ended"]):
        return "out_of_window"
    if any(k in text for k in ["return authorized", "return confirmed", "return id"]):
        return "placed"
    return "unknown"


def choose_return_reason(available_reasons: list[str]) -> str:
    """Given the platform's dropdown/list of reasons, pick the closest
    generic match. Defaults to the first option if nothing matches, rather
    than failing the whole item over a reason-label mismatch."""
    preference_order = [
        "item defective", "defective", "damaged", "not as described",
        "wrong item", "no longer needed", "quality not as expected",
    ]
    lower_options = [r.lower() for r in available_reasons]
    for pref in preference_order:
        for i, opt in enumerate(lower_options):
            if pref in opt:
                return available_reasons[i]
    return available_reasons[0] if available_reasons else ""
