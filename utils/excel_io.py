"""
Reads pending return tasks from Excel and writes results back per line item.
Write-backs happen immediately after each item completes — never batched at
the end — so partial progress survives a crash mid-run.
"""

from __future__ import annotations
import datetime as dt
from dataclasses import dataclass, asdict
from typing import Optional

import pandas as pd
from openpyxl import load_workbook

REQUIRED_COLUMNS = [
    "Platform", "Order ID", "Product/SKU", "Return Window",
    "Task Status", "Return ID", "Return Status", "Refund Amount",
    "Timestamp", "Error Note",
]


@dataclass
class ReturnTask:
    row_index: int  # 0-based index into the dataframe, used for write-back
    platform: str
    order_id: str
    sku: str
    return_window: str


@dataclass
class ReturnResult:
    return_id: Optional[str] = None
    return_status: str = "Failed"       # Placed / Failed / Out of window
    refund_amount: Optional[float] = None
    task_status: str = "Needs human review"  # Done / Needs human review
    error_note: str = ""


class ExcelStore:
    def __init__(self, input_path: str, output_path: str, sheet_name: str = "Returns"):
        self.input_path = input_path
        self.output_path = output_path
        self.sheet_name = sheet_name
        self._ensure_columns_exist()

    def _ensure_columns_exist(self):
        df = pd.read_excel(self.input_path, sheet_name=self.sheet_name)
        for col in REQUIRED_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        df.to_excel(self.output_path, sheet_name=self.sheet_name, index=False)

    def get_pending_tasks(self) -> list[ReturnTask]:
        df = pd.read_excel(self.output_path, sheet_name=self.sheet_name)
        pending = df[df["Task Status"].isin(["To Do", "Pending", ""])]
        tasks = []
        for idx, row in pending.iterrows():
            tasks.append(ReturnTask(
                row_index=idx,
                platform=str(row["Platform"]).strip().lower(),
                order_id=str(row["Order ID"]).strip(),
                sku=str(row["Product/SKU"]).strip(),
                return_window=str(row.get("Return Window", "")),
            ))
        return tasks

    def write_result(self, task: ReturnTask, result: ReturnResult):
        """Writes back a single line item's outcome immediately."""
        wb = load_workbook(self.output_path)
        ws = wb[self.sheet_name]
        header = [cell.value for cell in ws[1]]
        col_map = {name: i + 1 for i, name in enumerate(header)}

        excel_row = task.row_index + 2  # +1 header, +1 for 1-indexing
        ws.cell(row=excel_row, column=col_map["Return ID"], value=result.return_id)
        ws.cell(row=excel_row, column=col_map["Return Status"], value=result.return_status)
        ws.cell(row=excel_row, column=col_map["Refund Amount"], value=result.refund_amount)
        ws.cell(row=excel_row, column=col_map["Task Status"], value=result.task_status)
        ws.cell(row=excel_row, column=col_map["Timestamp"], value=dt.datetime.now().isoformat(timespec="seconds"))
        ws.cell(row=excel_row, column=col_map["Error Note"], value=result.error_note)

        wb.save(self.output_path)

    def order_is_fully_done(self, order_id: str) -> bool:
        df = pd.read_excel(self.output_path, sheet_name=self.sheet_name)
        rows = df[df["Order ID"].astype(str) == str(order_id)]
        return bool((rows["Task Status"].isin(["Done", "Needs human review"])).all())
