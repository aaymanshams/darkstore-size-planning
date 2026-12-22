"""Run every analysis on 20 synthetic worlds and write the tables to results/.

    python scripts/run_all.py

Settings were tuned on seeds 7 and 42 only. Seeds 101-120 are used for reporting;
seed 101 is also the one written to the database and the Excel workbook.
"""
import json
import os
import platform
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace

import numpy as np
import pandas as pd

from sizeplan.config import HISTORY_DAYS as H, RESULTS, Config
from sizeplan.engine import K, join, run
from sizeplan.forecast import mape, wape
from sizeplan.metrics import summary
from sizeplan.observed import by_style, estimate_demand
from sizeplan.planner import candidates, classify, pick_methods
from sizeplan.policies import Current, Recommended
from sizeplan.sizes import category_mix, size_gaps
from sizeplan.world import DAYS, make_world

SEEDS = range(101, 121)
GAP_START = H - 182  # size analysis looks at the last 26 weeks of history
CFG = Config()
SIMPLE = "Current, 10 days, topped up daily + outlet fallback"


def history(cfg, seed):
    """A year run under the current policy, and what the planner learns from it."""
    w = make_world(cfg, seed)
    past, state = run(w, cfg, Current(w.styles, cfg), 0, H)
    est = estimate_demand(past.sales, past.closing)
    seg = classify(w.styles, est, H)
    picks = pick_methods(w.styles, est, seg, H, cfg.size_prior)
    return w, past, state, est, seg, picks


def forecast_scores(w, past, now, seg, picks, cfg):
    """Rolling week-ahead forecasts over the holdout, scored on true demand."""
    full = join(past, now)
    est = estimate_demand(full.sales, full.closing)
    origins = [H + 7 * i for i in range((DAYS - H) // 7)]
    true = np.array([full.demand[o:o + 7].sum(axis=0) for o in origins])
    val = [H - 7 * i for i in range(8, 0, -1)]
    val_true = np.array([est[o:o + 7].sum(axis=0) for o in val])
    val_f = candidates(w.styles, est[:H], val, cfg.size_prior)
    test_f = candidates(w.styles, est, origins, cfg.size_prior)
    chosen = {}
    for key in val_f:  # best setting of each method, by validation error
        slot = (key[0], key[2])
        if slot not in chosen or wape(val_true, val_f[key]) < wape(val_true, val_f[chosen[slot]]):
            chosen[slot] = key
    fs = {slot: test_f[key] for slot, key in chosen.items()}
    mixed, sku_seg = np.zeros_like(true, float), np.repeat(seg.label, K)
    for s, key in picks.items():
        mixed[:, sku_seg == s] = test_f[key][:, sku_seg == s]
    fs["picked per segment", "either"] = mixed
    # what a forecaster who knew every style's true average would still get wrong
    fs["true average (best possible)", "either"] = np.array(
        [w.expected[o:o + 7].sum(axis=0).ravel() for o in origins])
    rows = []
    for (name, level), f in fs.items():
        rows.append({"method": name, "level": level, "wape_size_week": 100 * wape(true, f),
                     "wape_style_week": 100 * wape(by_style(true), by_style(f)),
                     "mape_style_week": 100 * mape(by_style(true), by_style(f)),
                     "bias_pct": 100 * (f.sum() / true.sum() - 1)})
    return rows


def world_job(seed):
    w, past, state, est, seg, picks = history(CFG, seed)
    st, everything = w.styles, np.ones(len(w.styles), bool)
    out = {"policy": [], "returns": [], "capacity": [], "forecast": [], "sizes": [], "check": []}

    def play(policy, cfg=CFG, start=state, before=past):
        log, _ = run(w, cfg, policy, H, DAYS, start, before)
        return log, summary(log, st, getattr(policy, "held", None))

    def add(table, name, res, **extra):
        out[table].append({"seed": seed, **extra, "case": name, **res})

    sku, broken = size_gaps(st, past.sales, past.closing, est, GAP_START, H)
    mix = category_mix(st, est, past.demand, GAP_START, H)
    by_cat = {c: g.recommended_pct.to_numpy() / 100 for c, g in mix.groupby("category")}
    new_mix = np.array([by_cat[c] for c in st.category])

    now, cur = play(Current(st, CFG))
    add("policy", "Current", cur)
    for k in (0.5, 0.6, 0.7, 0.8, 0.9):
        add("policy", f"Current, {14 * k:.0f} days of cover", play(Current(st, CFG, scale=k))[1])
    add("policy", "Current, new size mix", play(Current(st, CFG, mix=new_mix))[1])
    add("policy", "Current, 10 days, new size mix", play(Current(st, CFG, scale=0.7, mix=new_mix))[1])
    add("policy", "Current + outlet fallback", play(Current(st, CFG, use_outlets=True))[1])
    add("policy", "Current, 10 days + outlet fallback", play(Current(st, CFG, True, 0.7))[1])
    add("policy", "Current, topped up daily", play(Current(st, CFG, every=1))[1])
    add("policy", "Current, 10 days, topped up daily", play(Current(st, CFG, scale=0.7, every=1))[1])
    add("policy", SIMPLE, play(Current(st, CFG, True, 0.7, 1))[1])
    add("policy", "Size-level reorder points only", play(Recommended(st, CFG, seg, picks, everything, False))[1])
    add("policy", "Recommended", play(Recommended(st, CFG, seg, picks))[1])
    low = replace(CFG, service=(("A", 0.90), ("B", 0.80), ("C", 0.60)))
    add("policy", "Recommended, lower service targets", play(Recommended(st, low, seg, picks), low)[1])

    # shrink the space given to the recommended policy until it holds no more stock than today
    for label, start in (("Recommended", CFG), ("Recommended, lower service targets", low)):
        lo, hi = 3000, CFG.capacity
        for _ in range(8):
            mid = (lo + hi) // 2
            c = replace(start, capacity=mid)
            r = play(Recommended(st, c, seg, picks), c)[1]
            if r["avg_stock_value_rs"] <= cur["avg_stock_value_rs"]:
                lo, best = mid, r
            else:
                hi = mid
        add("policy", f"{label}, same stock value as current", best)

    for days in (1, 2, 3):
        c = replace(CFG, processing_days=days)
        add("returns", "Current", play(Current(st, c), c)[1], hours=24 * days)
        add("returns", "Recommended", play(Recommended(st, c, seg, picks), c)[1], hours=24 * days)

    out["forecast"] = [{"seed": seed, **r} for r in forecast_scores(w, past, now, seg, picks, CFG)]

    true_lost = past.lost[GAP_START:].sum()
    out["check"].append({
        "seed": seed, "styles_broken_20pct_of_days": int((broken >= 0.2).sum()),
        "est_lost_units": sku.est_lost_units.sum(), "true_lost_units": int(true_lost),
        "est_lost_rs": sku.est_lost_rs.sum(), "excess_units": sku.excess_units.sum(), "excess_rs": sku.excess_rs.sum(),
        "mix_gap_current_pp": (mix.current_pct - mix.true_pct).abs().mean(),
        "mix_gap_recommended_pp": (mix.recommended_pct - mix.true_pct).abs().mean(),
        "return_rate_pct": 100 * past.returned.sum() / past.sales.sum(),
        "history_fill_pct": 100 * past.sales.sum() / past.demand.sum(),
    })
    out["sizes"] = mix.assign(seed=seed).to_dict("records")

    # does the answer change with the size of the store? each size gets its own history
    for cap in (5000, 7000, 8000):
        c = replace(CFG, capacity=cap)
        w2, p2, s2, _, seg2, pk2 = history(c, seed)
        for name, pol in (("Current", Current(st, c)), (SIMPLE, Current(st, c, True, 0.7, 1)), ("Recommended", Recommended(st, c, seg2, pk2))):
            log, _ = run(w2, c, pol, H, DAYS, s2, p2)
            add("capacity", name, summary(log, st, getattr(pol, "held", None)), capacity=cap)
    for name in ("Current", SIMPLE, "Recommended"):
        add("capacity", name, next({k: v for k, v in r.items() if k not in ("seed", "case")}
                                   for r in out["policy"] if r["case"] == name), capacity=CFG.capacity)
    return out


def average(df, keys):
    return df.drop(columns="seed").groupby(keys, sort=False).mean(numeric_only=True).reset_index()


def main():
    RESULTS.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=max(1, min(6, (os.cpu_count() or 2) - 2))) as pool:
        jobs = list(pool.map(world_job, SEEDS))
    t = {k: pd.DataFrame([r for j in jobs for r in j[k]]) for k in jobs[0]}

    pol = t["policy"]
    pol.round(3).to_csv(RESULTS / "policy_by_seed.csv", index=False)
    avg = average(pol, ["case"])
    base = pol[pol.case == "Current"].set_index("seed")
    for col in ("fill_60min_pct", "fill_total_pct"):
        for i, name in enumerate(avg.case):
            d = pol[pol.case == name].set_index("seed")[col] - base[col]
            avg.loc[i, f"{col}_gain"] = d.mean()
            avg.loc[i, f"{col}_ci95"] = 1.96 * d.std(ddof=1) / np.sqrt(len(d))
    avg["lost_units_change_pct"] = 100 * (avg.lost_units / avg.lost_units[0] - 1)
    avg["stock_value_change_pct"] = 100 * (avg.avg_stock_value_rs / avg.avg_stock_value_rs[0] - 1)
    tables = {
        "policy": avg, "returns": average(t["returns"], ["case", "hours"]),
        "capacity": average(t["capacity"], ["capacity", "case"]).sort_values(["capacity", "case"]),
        "forecast": average(t["forecast"], ["method", "level"]),
        "size_mix": average(t["sizes"], ["category", "size"]),
        "size_check": t["check"],
    }
    for name, df in tables.items():
        df.round(3).to_csv(RESULTS / f"{name}.csv", index=False)
        print(f"\n{name}\n{df.round(2).to_string(index=False)}")
    (RESULTS / "run_info.json").write_text(json.dumps({
        "command": "python scripts/run_all.py", "tuning_seeds": [7, 42], "reporting_seeds": "101-120",
        "workbook_seed": 101, "python": platform.python_version(), "config": asdict(CFG),
    }, indent=1) + "\n")


if __name__ == "__main__":
    main()
