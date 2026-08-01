# Multi-Item Return Automation Agent

Browser automation agent for Faym's sourcing/ops team: reads pending return
tasks from Excel, places the return on the relevant e-commerce platform
(Amazon, Flipkart), and writes the outcome back to Excel **per line item** —
never just at the order level.

## Why this exists

A single order can contain multiple SKUs, each with its own return window
and return ID. Platforms handle multi-item returns differently:

- **Batch flow** (e.g. some Amazon orders) — one flow covers every item.
- **Sequential flow** (e.g. Flipkart, some Amazon orders) — the return
  micro-flow repeats once per line item.

The agent detects which model applies per order and follows the correct
path, and if one item in an order fails (e.g. it's outside its return
window), the rest of the order still gets processed — nothing is silently
dropped.

## Project structure

```
agent.py              # main orchestrator: reads tasks, dispatches, writes back
config.py              # settings + per-platform config, loaded from .env
sync_orders.py         # seeds/normalizes the input Excel file
test_llm_heuristics.py # unit tests for the rule-based decision helpers
browser/
  base.py              # common interface every platform module implements
  amazon.py            # Amazon-specific login + return flow (batch/sequential)
  flipkart.py          # Flipkart-specific login (OTP) + return flow
utils/
  excel_io.py           # per-line-item Excel read/write-back
  human_behavior.py     # randomized delays, human-like typing/scroll, rate limiting
  heuristics.py         # return-window eligibility + platform-message classification
data/                   # local Excel input/output (gitignored except samples)
logs/                   # run logs (gitignored)
```

## Getting started

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

cp .env.example .env         # DRY_RUN=true by default — safe to run immediately
python sync_orders.py --seed # creates a sample data/return_tasks.xlsx
python agent.py               # runs the full pipeline in mock mode
```

This produces `data/return_results.xlsx` with a filled-in Return ID, Return
Status, Refund Amount, Task Status, Timestamp, and Error Note for every
line item — using simulated platform responses so you can see the full
pipeline (including partial-success and out-of-window handling) without
touching a real site.

### Running against real accounts

1. Set `DRY_RUN=false` and `HEADLESS=false` in `.env`.
2. Fill in real login identifiers (Flipkart test number is pre-filled).
3. Inspect the target platform's live DOM with `PWDEBUG=1 python agent.py`
   and replace the `# TODO` selectors in `browser/amazon.py` /
   `browser/flipkart.py` — platform selectors are placeholders in this repo
   since they change over time and require a live session to verify.
4. Run again. OTP-based logins currently pause and ask for the OTP on stdin;
   see the "Open Questions" section of the PRD for the planned
   SMS-forwarding integration.

## Bot-detection avoidance

`utils/human_behavior.py` adds randomized inter-action delays, human-paced
typing, mouse movement, and scrolling, plus an hourly rate limiter
(`MAX_RETURNS_PER_HOUR`) so a run's throughput looks plausibly human rather
than a scripted burst. `is_blocked()` in each platform module should be
wired up to detect CAPTCHA/block pages and escalate to human review instead
of retrying blindly.

## Partial-success handling

Each line item is processed and written back independently. An order is
only marked fully resolved (`order_is_fully_done`) once every one of its
line items has a terminal state (`Done` or `Needs human review`) — a
failure on one SKU never blocks or hides progress on the others.

## Tests

```bash
pytest test_llm_heuristics.py -v
```

## Status

Prototype / dry-run stage. Real-site selectors and the OTP pipeline are the
two things that need a live test-account session to finish before this can
run unattended in production — see the accompanying PRD for the phased
rollout plan.
