import numpy as np

from .engine import K


def summary(log, styles, held=None):
    """Headline measures for a simulated period. `held` marks styles meant to be in the store."""
    cost, price = (np.repeat(styles[c].to_numpy(), K) for c in ("cost", "price"))
    live = np.arange(log.first_day, log.first_day + len(log.demand))[:, None] >= np.repeat(styles.launch_day, K).to_numpy()
    empty = (log.opening == 0) & live
    stocked = np.ones(len(cost), bool) if held is None else np.repeat(held, K)
    demand, days = log.demand.sum(), len(log.demand)
    return {
        "demand_units": int(demand),
        "fill_60min_pct": 100 * log.sales.sum() / demand,
        "fill_total_pct": 100 * (log.sales.sum() + log.outlet.sum()) / demand,
        "lost_units": int(log.lost.sum()),
        "lost_sales_rs": float((log.lost * price).sum()),
        "stockout_pct_stocked": 100 * empty[:, stocked].sum() / live[:, stocked].sum(),
        "stockout_pct_all": 100 * empty.sum() / live.sum(),
        "avg_units": log.closing.sum(axis=1).mean(),
        "max_units": int(log.closing.sum(axis=1).max()),
        "avg_stock_value_rs": float((log.closing * cost).sum(axis=1).mean()),
        "days_of_cover": log.closing.sum() / demand,
        "processing_units": log.processing.sum(axis=1).mean(),
        "styles_stocked": int(len(styles) if held is None else held.sum()),
    }
