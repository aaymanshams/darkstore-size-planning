import sqlite3
import sys
from dataclasses import replace

import pandas as pd

from sizeplan.config import ROOT, Config
from sizeplan.snapshot import build

sys.path.insert(0, str(ROOT / "scripts"))
from build_db import load, read_queries  # noqa: E402


def test_every_query_runs():
    cfg = replace(Config(), styles=40, units_per_day=40, capacity=600)
    world, past, _, styles, sku = build(cfg, 1)
    con = sqlite3.connect(":memory:")
    load(con, world, past, styles, sku)
    queries = read_queries()
    assert len(queries) == 10
    out = {name: pd.read_sql(sql, con) for name, sql in queries.items()}
    assert all(len(df) for df in out.values())
    assert out["03_return_rate_by_category"].sold.sum() == past.sales.sum()
    assert out["06_abc_summary"].styles.sum() == 40
