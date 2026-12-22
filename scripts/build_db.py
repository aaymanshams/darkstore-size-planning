"""Load a year of the reporting world into SQLite, run queries.sql and save the outputs."""
import re
import sqlite3

import numpy as np
import pandas as pd

from sizeplan.config import DATA, HISTORY_DAYS as H, RESULTS, ROOT, SIZES
from sizeplan.engine import K
from sizeplan.snapshot import build


def load(con, world, past, styles, sku):
    n = len(styles)
    daily = pd.DataFrame({
        "date": np.repeat(world.dates[:H].strftime("%Y-%m-%d"), n * K),
        "style": np.tile(np.repeat(styles["style"].to_numpy(), K), H), "size": np.tile(SIZES, n * H),
        "sold": past.sales.ravel(), "returned": past.returned.ravel(), "ordered": past.ordered.ravel(),
        "opening": past.opening.ravel(), "closing": past.closing.ravel(),
    })
    launch = np.tile(np.repeat(styles.launch_day.to_numpy(), K), H)
    daily = daily[np.repeat(np.arange(H), n * K) >= launch]
    daily.to_sql("daily", con, index=False)
    styles.drop(columns=["launch_day", "return_rate"]).to_sql("styles", con, index=False)
    sku.to_sql("plan", con, index=False)
    con.executescript("CREATE INDEX i_daily ON daily(style, size, date); CREATE INDEX i_date ON daily(date);")


def read_queries(path=ROOT / "queries.sql"):
    parts = re.split(r"^-- name: (\w+)\n", path.read_text(), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def main():
    DATA.mkdir(exist_ok=True)
    (RESULTS / "sql").mkdir(parents=True, exist_ok=True)
    db = DATA / "darkstore.db"
    db.unlink(missing_ok=True)
    world, past, _, styles, sku = build()
    grid = styles.groupby(["abc", "xyz"]).agg(styles=("style", "size"), revenue=("revenue", "sum"), held=("held", "sum"))
    grid["revenue_pct"] = 100 * grid.revenue / grid.revenue.sum()
    grid.round(1).reset_index().to_csv(RESULTS / "abc_xyz.csv", index=False)
    with sqlite3.connect(db) as con:
        load(con, world, past, styles, sku)
        for name, sql in read_queries().items():
            df = pd.read_sql(sql, con)
            df.to_csv(RESULTS / "sql" / f"{name}.csv", index=False)
            print(f"\n{name}\n{df.head(8).to_string(index=False)}")


if __name__ == "__main__":
    main()
