"""
Unit tests for utils/heuristics.py — the rule-based decision helpers the
agent uses to judge return eligibility and interpret platform messages.

Run: pytest test_llm_heuristics.py -v
"""

import datetime as dt

from utils.heuristics import (
    is_within_return_window,
    classify_platform_message,
    choose_return_reason,
)


def test_return_window_still_open():
    assert is_within_return_window("2099-01-01") is True


def test_return_window_expired():
    assert is_within_return_window("2000-01-01") is False


def test_return_window_unparseable_fails_safe():
    assert is_within_return_window("not-a-date") is False


def test_return_window_exact_deadline_day():
    today = dt.date.today().isoformat()
    assert is_within_return_window(today) is True


def test_classify_blocked_message():
    assert classify_platform_message("Please verify you're human") == "blocked"


def test_classify_out_of_window_message():
    assert classify_platform_message("This item is no longer eligible for return") == "out_of_window"


def test_classify_placed_message():
    assert classify_platform_message("Your return has been authorized, Return ID: FK-001") == "placed"


def test_classify_unknown_message():
    assert classify_platform_message("Something completely unrelated") == "unknown"


def test_choose_return_reason_prefers_defective():
    reasons = ["No longer needed", "Item is defective", "Wrong size"]
    assert choose_return_reason(reasons) == "Item is defective"


def test_choose_return_reason_falls_back_to_first():
    reasons = ["Changed my mind"]
    assert choose_return_reason(reasons) == "Changed my mind"


def test_choose_return_reason_empty_list():
    assert choose_return_reason([]) == ""
