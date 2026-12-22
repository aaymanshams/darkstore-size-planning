"""Recalculate size_plan.xlsx in LibreOffice, look for formula errors and compare with the Python plan.

The recalculated copy replaces the file, so viewers that do not compute formulas still show values.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

from sizeplan.config import RESULTS, Config
from sizeplan.engine import trim_to_capacity
from sizeplan.inventory import order_quantity
from sizeplan.snapshot import build

FILE = RESULTS / "size_plan.xlsx"


def main():
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        sys.exit("LibreOffice not found")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([office, "--headless", f"-env:UserInstallation=file://{tmp}/profile", "--convert-to", "xlsx",
                        "--outdir", tmp, str(FILE)], check=True, capture_output=True)
        shutil.copy(Path(tmp) / FILE.name, FILE)
    formulas, values = load_workbook(FILE), load_workbook(FILE, data_only=True)
    n, bad = 0, []
    for ws in formulas:
        for row, vals in zip(ws.iter_rows(), values[ws.title].iter_rows(values_only=True)):
            for cell, v in zip(row, vals):
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    n += 1
                    if v is None or (isinstance(v, str) and v.startswith(("#", "Err:"))):
                        bad.append(f"{ws.title}!{cell.coordinate}: {v}")

    _, _, _, styles, sku = build()
    rows = list(values["Style-Size Plan"].iter_rows(min_row=5, max_row=4 + len(sku), values_only=True))
    held = np.repeat(styles.held.to_numpy() == 1, 6)
    want = np.where(held, order_quantity((sku.on_hand + sku.on_order).to_numpy(), sku.rop.to_numpy(), sku.order_up_to.to_numpy()), 0)
    position, cover = sku.on_hand + sku.on_order, (sku.on_hand + sku.on_order) / np.maximum(sku.daily_demand.round(5), 1e-6)
    fits = trim_to_capacity(want, position.to_numpy(), cover.to_numpy(), Config().capacity)
    sheet_held = np.repeat([r[5] == "Yes" for r in rows[::6]], 6)
    for name, col, expected in (("safety stock", 11, sku.safety_stock), ("reorder point", 12, sku.rop),
                                ("order-up-to", 13, sku.order_up_to), ("order wanted", 18, want), ("order within space", 20, fits)):
        got = np.array([r[col] for r in rows], float)
        off = int((np.abs(got - np.asarray(expected, float)) > 0.01).sum())
        print(f"{name}: {len(rows) - off} of {len(rows)} rows match Python")
        if off:
            bad.append(f"{name}: {off} rows differ")
    print(f"store or outlet: {int((sheet_held == held).sum())} of {len(held)} rows match Python")
    if (sheet_held != held).any():
        bad.append("store or outlet choice differs")
    print(f"{n} formulas, {len(bad)} problems")
    if bad:
        sys.exit("\n".join(bad[:20]))


if __name__ == "__main__":
    main()
