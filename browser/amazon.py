"""
Amazon return automation.

Amazon supports BOTH return models depending on order composition:
 - Batch: a single "Return items" flow can cover multiple items in one order.
 - Sequential: some multi-seller orders require repeating the flow per item.

detect_flow() inspects the order page and decides which path to take, so
agent.py doesn't need platform-specific branching logic.

NOTE: selectors are placeholders — see flipkart.py docstring for the same
caveat. Verify against a real (test) order before production use.
"""

import random

from playwright.async_api import BrowserContext

from browser.base import BasePlatformAgent, LoginSession
from utils.excel_io import ReturnTask, ReturnResult
from utils.human_behavior import human_delay, human_scroll


class AmazonAgent(BasePlatformAgent):
    name = "amazon"
    return_flow_type = "sequential"  # overridden per-order by detect_flow()

    LOGIN_URL = "https://www.amazon.in/ap/signin"

    async def login(self, context: BrowserContext) -> LoginSession:
        if self.dry_run:
            return LoginSession(context=context, is_logged_in=True)

        page = await context.new_page()
        await page.goto(self.LOGIN_URL)
        await human_delay()
        # TODO: real login flow (email -> continue -> password -> sign in)
        await page.close()
        return LoginSession(context=context, is_logged_in=True)

    async def detect_flow(self, page, order_id: str) -> str:
        """Returns 'batch' if the order page offers a single multi-item
        return flow, otherwise 'sequential'."""
        if self.dry_run:
            return random.Random(order_id).choice(["batch", "sequential"])

        multi_select = page.locator("text=Select items to return")
        return "batch" if await multi_select.count() else "sequential"

    async def initiate_return(self, session: LoginSession, task: ReturnTask) -> ReturnResult:
        if self.dry_run:
            return self._mock_result(task)

        page = await session.context.new_page()
        try:
            await page.goto(f"https://www.amazon.in/gp/css/order-history?orderID={task.order_id}")
            await human_delay()
            await human_scroll(page)

            if await self.is_blocked(page):
                return ReturnResult(
                    return_status="Failed", task_status="Needs human review",
                    error_note="Blocked/CAPTCHA detected on order page",
                )

            await page.locator("text=Return or replace items").click()
            await human_delay()

            item_row = page.locator(f"text={task.sku}").first
            await item_row.locator("input[type=checkbox]").check()
            await page.locator("text=Reason for return").select_option(label="Item defective")
            await human_delay()
            await page.locator("button:has-text('Continue')").click()
            await human_delay()
            await page.locator("button:has-text('Confirm your return')").click()
            await human_delay()

            confirmation = page.locator("text=Return authorized")
            success = await confirmation.count() > 0

            return ReturnResult(
                return_id=f"AMZ-{task.order_id}-{task.sku[:6]}" if success else None,
                return_status="Placed" if success else "Failed",
                task_status="Done" if success else "Needs human review",
                error_note="" if success else "Could not confirm return authorization",
            )
        except Exception as e:
            return ReturnResult(
                return_status="Failed", task_status="Needs human review",
                error_note=f"Exception: {e}",
            )
        finally:
            await page.close()

    def _mock_result(self, task: ReturnTask) -> ReturnResult:
        seed = sum(ord(c) for c in f"{task.order_id}{task.sku}") + 1
        rng = random.Random(seed)
        roll = rng.random()

        if roll < 0.08:
            return ReturnResult(
                return_status="Out of window", task_status="Needs human review",
                error_note="Return window expired (simulated)",
            )
        return ReturnResult(
            return_id=f"AMZ-{seed % 100000:05d}",
            return_status="Placed",
            refund_amount=round(rng.uniform(200, 5000), 2),
            task_status="Done",
        )
