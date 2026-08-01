"""
Multi-Item Return Automation Agent — main entrypoint.

Reads pending return tasks from Excel, dispatches each to the right platform
module (Amazon/Flipkart), writes results back per line item immediately, and
never lets one failed item stop the rest of the order from being processed.

Run:
    python agent.py                  # dry run (default, no real browser)
    DRY_RUN=false python agent.py    # real run against live sites
"""

import asyncio
import logging
import os
from collections import defaultdict

from playwright.async_api import async_playwright

from config import settings
from utils.excel_io import ExcelStore, ReturnTask
from utils.human_behavior import RateLimiter
from browser.amazon import AmazonAgent
from browser.flipkart import FlipkartAgent

os.makedirs(settings.log_dir, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(settings.log_dir, "agent.log")),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("return_agent")

PLATFORM_AGENTS = {
    "amazon": AmazonAgent,
    "flipkart": FlipkartAgent,
}


def group_tasks_by_platform_and_order(tasks: list[ReturnTask]) -> dict:
    grouped = defaultdict(lambda: defaultdict(list))
    for t in tasks:
        grouped[t.platform][t.order_id].append(t)
    return grouped


async def process_order(platform_agent, session, order_id: str, items: list[ReturnTask],
                         store: ExcelStore, rate_limiter: RateLimiter):
    log.info(f"[{platform_agent.name}] Processing order {order_id} ({len(items)} line item(s))")

    for task in items:
        await rate_limiter.wait_for_slot()
        for attempt in range(1, settings.max_retries_per_item + 1):
            try:
                result = await platform_agent.initiate_return(session, task)
                store.write_result(task, result)
                log.info(
                    f"  SKU={task.sku} -> status={result.return_status}, "
                    f"task={result.task_status}, return_id={result.return_id}"
                )
                break
            except Exception as e:
                log.warning(f"  SKU={task.sku} attempt {attempt} failed: {e}")
                if attempt == settings.max_retries_per_item:
                    from utils.excel_io import ReturnResult
                    store.write_result(task, ReturnResult(
                        return_status="Failed",
                        task_status="Needs human review",
                        error_note=f"Exhausted {attempt} attempts: {e}",
                    ))

    is_done = store.order_is_fully_done(order_id)
    log.info(f"[{platform_agent.name}] Order {order_id} fully resolved: {is_done}")


async def run():
    store = ExcelStore(
        input_path=settings.input_excel_path,
        output_path=settings.output_excel_path,
        sheet_name=settings.sheet_name,
    )
    tasks = store.get_pending_tasks()
    log.info(f"Loaded {len(tasks)} pending line item(s) from Excel")

    if not tasks:
        log.info("Nothing to do.")
        return

    grouped = group_tasks_by_platform_and_order(tasks)
    rate_limiter = RateLimiter(settings.max_returns_per_hour)

    async with async_playwright() as pw:
        for platform_name, orders in grouped.items():
            agent_cls = PLATFORM_AGENTS.get(platform_name)
            if not agent_cls:
                log.warning(f"No agent implemented for platform '{platform_name}', skipping.")
                continue

            platform_agent = agent_cls(dry_run=settings.dry_run)
            log.info(f"=== Starting platform: {platform_name} (dry_run={settings.dry_run}) ===")

            if settings.dry_run:
                context = None  # not needed in mock mode
                session = await platform_agent.login(context)
            else:
                pconf = settings.platforms[platform_name]
                browser = await pw.chromium.launch(headless=pconf.headless)
                context = await browser.new_context()
                session = await platform_agent.login(context)
                if not session.is_logged_in:
                    log.error(f"Login failed for {platform_name}, skipping all its orders.")
                    await browser.close()
                    continue

            for order_id, items in orders.items():
                await process_order(platform_agent, session, order_id, items, store, rate_limiter)

            if not settings.dry_run:
                await browser.close()

    log.info(f"Run complete. Results written to {settings.output_excel_path}")


if __name__ == "__main__":
    asyncio.run(run())
