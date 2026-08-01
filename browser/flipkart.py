"""
Flipkart return automation.

Flow type: sequential — the return micro-flow (select reason -> pick
refund/pickup -> confirm) is repeated once per line item, even when several
items belong to the same order.

Login: OTP-based. The test account's OTP must be requested by calling the
registered number (see brief) and entered manually, or piped in via an
SMS-forwarding integration (open question — see PRD, section 9).

NOTE: The exact CSS/XPath selectors below are placeholders. Flipkart's DOM
changes over time and differs between logged-in states, so run this once
interactively (HEADLESS=false) against a real test order, use Playwright
Inspector (`PWDEBUG=1`) to pick the real selectors, then fill in the TODOs.
"""

import random

from playwright.async_api import BrowserContext

from browser.base import BasePlatformAgent, LoginSession
from utils.excel_io import ReturnTask, ReturnResult
from utils.human_behavior import human_delay, human_type, human_scroll


class FlipkartAgent(BasePlatformAgent):
    name = "flipkart"
    return_flow_type = "sequential"

    LOGIN_URL = "https://www.flipkart.com/account/login"

    async def login(self, context: BrowserContext) -> LoginSession:
        if self.dry_run:
            # Simulated login for demo/dry-run mode — no real network call,
            # no real browser context needed.
            return LoginSession(context=context, is_logged_in=True)

        page = await context.new_page()
        await page.goto(self.LOGIN_URL)
        await human_delay()

        # TODO: replace with real selectors once inspected on a live session
        phone_input = page.locator("input[type='text']").first
        await human_type(phone_input, "9205359199")
        await human_delay()

        # Flipkart sends OTP after clicking continue/request-OTP
        await page.locator("button:has-text('Request OTP')").click()
        await human_delay(3, 6)

        otp = await self._await_manual_otp_entry()
        otp_input = page.locator("input[type='text']").last
        await human_type(otp_input, otp)
        await page.locator("button:has-text('Continue')").click()
        await human_delay()

        is_logged_in = "login" not in page.url
        return LoginSession(context=context, is_logged_in=is_logged_in)

    async def _await_manual_otp_entry(self) -> str:
        # Placeholder: in production wire this to an SMS-forwarding webhook
        # or a manual-entry prompt in the ops dashboard. For now: block on
        # stdin so a human can key in the OTP received on the phone.
        return input("Enter Flipkart OTP received on 9205359199: ").strip()

    async def initiate_return(self, session: LoginSession, task: ReturnTask) -> ReturnResult:
        if self.dry_run:
            return self._mock_result(task)

        page = await session.context.new_page()
        try:
            await page.goto(f"https://www.flipkart.com/orders/{task.order_id}")
            await human_delay()
            await human_scroll(page)

            if await self.is_blocked(page):
                return ReturnResult(
                    return_status="Failed", task_status="Needs human review",
                    error_note="Blocked/CAPTCHA detected on order page",
                )

            item_row = page.locator(f"text={task.sku}").first
            await item_row.scroll_into_view_if_needed()
            await item_row.locator("button:has-text('Return')").click()
            await human_delay()

            # TODO: real reason/refund-option selectors
            await page.locator("text=Item is defective").click()
            await human_delay()
            await page.locator("button:has-text('Refund to source')").click()
            await human_delay()
            await page.locator("button:has-text('Confirm')").click()
            await human_delay()

            confirmation = page.locator("text=Return ID")
            return_id_text = await confirmation.inner_text() if await confirmation.count() else None

            return ReturnResult(
                return_id=return_id_text,
                return_status="Placed" if return_id_text else "Failed",
                task_status="Done" if return_id_text else "Needs human review",
                error_note="" if return_id_text else "Could not confirm return ID on page",
            )
        except Exception as e:
            return ReturnResult(
                return_status="Failed", task_status="Needs human review",
                error_note=f"Exception: {e}",
            )
        finally:
            await page.close()

    def _mock_result(self, task: ReturnTask) -> ReturnResult:
        """Deterministic-ish mock so dry runs are reproducible for demos/tests."""
        seed = sum(ord(c) for c in f"{task.order_id}{task.sku}")
        rng = random.Random(seed)
        roll = rng.random()

        if roll < 0.1:
            return ReturnResult(
                return_status="Out of window", task_status="Needs human review",
                error_note="Return window expired (simulated)",
            )
        return ReturnResult(
            return_id=f"FK-{seed % 100000:05d}",
            return_status="Placed",
            refund_amount=round(rng.uniform(200, 5000), 2),
            task_status="Done",
        )
