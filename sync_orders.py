"""
Standalone helper: pulls the latest 'To Do' return tasks into the working
Excel file the agent reads from. In a real deployment this would hit an
internal orders API or a shared sourcing sheet; here it seeds/normalizes a
local Excel file so agent.py always has a consistent schema to work with.

Run:
    python sync_orders.py --seed        # (re)create a sample input file
    python sync_orders.py               # normalize/validate existing file
"""

import argparse
import os

import pandas as pd

from config import settings
from utils.excel_io import REQUIRED_COLUMNS

SAMPLE_ROWS = [
    {"Platform": "Flipkart", "Order ID": "OD1001", "Product/SKU": "Wireless Mouse", "Return Window": "2026-08-10"},
    {"Platform": "Flipkart", "Order ID": "OD1001", "Product/SKU": "USB-C Cable", "Return Window": "2026-08-10"},
    {"Platform": "Flipkart", "Order ID": "OD1002", "Product/SKU": "Bluetooth Speaker", "Return Window": "2026-07-20"},
    {"Platform": "Amazon", "Order ID": "AZ2001", "Product/SKU": "Yoga Mat", "Return Window": "2026-08-15"},
    {"Platform": "Amazon", "Order ID": "AZ2001", "Product/SKU": "Water Bottle", "Return Window": "2026-08-15"},
    {"Platform": "Amazon", "Order ID": "AZ2001", "Product/SKU": "Resistance Bands", "Return Window": "2026-08-15"},
    {"Platform": "Amazon", "Order ID": "AZ2002", "Product/SKU": "Desk Lamp", "Return Window": "2026-08-05"},
]


def seed_sample_file(path: str, sheet_name: str):
    df = pd.DataFrame(SAMPLE_ROWS)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df["Task Status"] = "To Do"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    df.to_excel(path, sheet_name=sheet_name, index=False)
    print(f"Seeded {len(df)} sample line items -> {path}")


def normalize_existing(path: str, sheet_name: str):
    df = pd.read_excel(path, sheet_name=sheet_name)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df.to_excel(path, sheet_name=sheet_name, index=False)
    print(f"Normalized schema for {path} ({len(df)} rows)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="Create a fresh sample input file")
    args = parser.parse_args()

    if args.seed:
        seed_sample_file(settings.input_excel_path, settings.sheet_name)
    else:
        normalize_existing(settings.input_excel_path, settings.sheet_name)
