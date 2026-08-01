"""
Common interface every platform automation module implements, so agent.py
never has to know Amazon-specific vs Flipkart-specific mechanics.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from playwright.async_api import BrowserContext

from utils.excel_io import ReturnTask, ReturnResult


@dataclass
class LoginSession:
    context: BrowserContext
    is_logged_in: bool = False


class BasePlatformAgent(ABC):
    """Every platform (Amazon, Flipkart, ...) subclasses this."""

    name: str = "base"
    return_flow_type: str = "sequential"  # or "batch"

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run

    @abstractmethod
    async def login(self, context: BrowserContext) -> LoginSession:
        """Logs in (handles OTP where required). Reuses stored session/cookies
        when possible instead of authenticating fresh every run."""
        raise NotImplementedError

    @abstractmethod
    async def initiate_return(self, session: LoginSession, task: ReturnTask) -> ReturnResult:
        """Runs the return micro-flow for one line item and returns the outcome.
        Must never raise on an eligibility failure (e.g. out of window) —
        instead return a ReturnResult with return_status='Out of window'."""
        raise NotImplementedError

    async def is_blocked(self, page) -> bool:
        """Override per-platform: detect CAPTCHA / block pages so the caller
        can stop and escalate to human review instead of retrying blindly."""
        return False
