"""The reporting world on the first day of the holdout: what the database and workbook show."""
import numpy as np
import pandas as pd

from .config import HISTORY_DAYS as H
from .config import SIZES, Config
from .engine import K, run
from .observed import estimate_demand
from .planner import classify, make_plan, pick_methods
from .policies import Current
from .world import make_world

SEED = 101


def build(cfg=None, seed=SEED):
    cfg = cfg or Config()
    w = make_world(cfg, seed)
    st = w.styles
    past, state = run(w, cfg, Current(st, cfg), 0, H)
    est = estimate_demand(past.sales, past.closing)
    seg = classify(st, est, H)
    plan = make_plan(st, past.sales, past.closing, seg, pick_methods(st, est, seg, H, cfg.size_prior), H, cfg)
    n = len(st)
    styles = st.assign(abc=seg.abc, xyz=seg.xyz, revenue=seg.revenue, cv=seg.cv, held=plan.held.astype(int),
                       value_per_unit=plan.value_per_unit, units_needed=plan.units_needed)
    sku = pd.DataFrame({
        "style": np.repeat(st["style"].to_numpy(), K), "size": np.tile(SIZES, n),
        "daily_demand": plan.daily, "demand_sd": plan.sd, "safety_stock": plan.safety, "rop": plan.rop,
        "order_up_to": plan.up_to, "on_hand": state.on_hand,
        "on_order": state.arriving.sum(axis=1), "in_returns": state.returning.sum(axis=1),
    })
    return w, past, est, styles, sku
