"""Broken size runs: one size sold out while another size of the same style sits."""
import numpy as np
import pandas as pd

from .config import RATIO_PACK, SIZES
from .engine import K

SLOW_COVER = 28  # days of cover above which a size counts as sitting


def size_gaps(styles, sales, closing, est, first, last):
    """Per style and size over days first..last-1, using only what a planner can see."""
    e, c, s = est[first:last], closing[first:last], sales[first:last]
    rate = e.mean(axis=0)
    live = np.arange(first, last)[:, None] >= np.repeat(styles.launch_day.to_numpy(), K)
    out = (c == 0) & live
    sitting = (c > np.maximum(rate * SLOW_COVER, 1)) & live
    broken = (out.reshape(len(e), -1, K).any(axis=2)) & (sitting.reshape(len(e), -1, K).any(axis=2))
    price, cost = (np.repeat(styles[x].to_numpy(), K) for x in ("price", "cost"))
    sku = pd.DataFrame({
        "style": np.repeat(styles["style"].to_numpy(), K), "size": np.tile(SIZES, len(styles)),
        "category": np.repeat(styles.category.to_numpy(), K),
        "sold": s.sum(axis=0), "est_demand": e.sum(axis=0), "est_lost_units": (e - s).sum(axis=0),
        "est_lost_rs": (e - s).sum(axis=0) * price,
        "days_out": out.sum(axis=0), "days_live": live.sum(axis=0),
        "excess_units": np.maximum(c - np.ceil(rate * SLOW_COVER), 0).mean(axis=0),
    })
    sku["excess_rs"] = sku.excess_units * cost
    broken_share = broken.sum(axis=0) / np.maximum(live.reshape(len(e), -1, K)[:, :, 0].sum(axis=0), 1)
    return sku, broken_share


def category_mix(styles, est, demand, first, last):
    """Current ratio, mix estimated from visible sales, and the true demand mix, by category."""
    rows = []
    for c in sorted(styles.category.unique()):
        m = np.repeat((styles.category == c).to_numpy(), K)
        seen = est[first:last][:, m].sum(axis=0).reshape(-1, K).sum(axis=0)
        true = demand[first:last][:, m].sum(axis=0).reshape(-1, K).sum(axis=0)
        for i, z in enumerate(SIZES):
            rows.append({"category": c, "size": z, "current_pct": 100 * RATIO_PACK[i] / sum(RATIO_PACK),
                         "recommended_pct": 100 * seen[i] / seen.sum(), "true_pct": 100 * true[i] / true.sum()})
    return pd.DataFrame(rows)





def whole_pack(share, units=12):
    """Turn a size mix into a pack of whole units with at least one of each size."""
    want = np.asarray(share, float) / np.sum(share) * units
    pack = np.maximum(np.floor(want), 1).astype(int)
    while pack.sum() < units:
        pack[np.argmax(want - pack)] += 1
    while pack.sum() > units:
        pack[np.argmax(np.where(pack > 1, pack - want, -np.inf))] -= 1
    return pack
