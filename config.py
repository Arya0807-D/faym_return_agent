"""
Central configuration for the Multi-Item Return Automation Agent.
Loads secrets from environment variables (.env) — never hardcode credentials.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class PlatformConfig:
    name: str
    login_url: str
    return_flow_type: str  # "batch" or "sequential"
    login_identifier: str  # phone/email used to log in
    headless: bool = True


@dataclass
class Settings:
    # Excel I/O
    input_excel_path: str = os.getenv("INPUT_EXCEL_PATH", "data/return_tasks.xlsx")
    output_excel_path: str = os.getenv("OUTPUT_EXCEL_PATH", "data/return_results.xlsx")
    sheet_name: str = os.getenv("SHEET_NAME", "Returns")

    # Run behaviour
    dry_run: bool = os.getenv("DRY_RUN", "true").lower() == "true"
    max_retries_per_item: int = int(os.getenv("MAX_RETRIES_PER_ITEM", "2"))
    min_action_delay_sec: float = float(os.getenv("MIN_ACTION_DELAY_SEC", "1.2"))
    max_action_delay_sec: float = float(os.getenv("MAX_ACTION_DELAY_SEC", "3.5"))
    max_returns_per_hour: int = int(os.getenv("MAX_RETURNS_PER_HOUR", "20"))

    # Logging
    log_dir: str = os.getenv("LOG_DIR", "logs")

    platforms: dict = field(default_factory=lambda: {
        "amazon": PlatformConfig(
            name="amazon",
            login_url="https://www.amazon.in/ap/signin",
            return_flow_type="sequential",
            login_identifier=os.getenv("AMAZON_LOGIN_ID", ""),
            headless=os.getenv("HEADLESS", "true").lower() == "true",
        ),
        "flipkart": PlatformConfig(
            name="flipkart",
            login_url="https://www.flipkart.com/account/login",
            return_flow_type="sequential",
            login_identifier=os.getenv("FLIPKART_LOGIN_ID", "9205359199"),
            headless=os.getenv("HEADLESS", "true").lower() == "true",
        ),
    })


settings = Settings()
