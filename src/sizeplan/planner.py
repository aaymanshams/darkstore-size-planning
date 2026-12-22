"""Turn observed sales into a forecast, size mix, reorder points and a list of styles to stock."""
from dataclasses import dataclass

import numpy as np

from .classify import abc, weekly_cv, xyz
from .config import RATIO_PACK
from .engine import K
from .forecast import METHODS, wape
from .inventory import daily_sd, lead_stats, order_quantity, reorder_point, safety_stock
from .observed import by_style, estimate_demand


@dataclass
class Segments:
    abc: np.ndarray
    xyz: np.ndarray
    revenue: np.ndarray
    cv: np.ndarray

    @property
    def label(self):
        return np.char.add(self.abc, self.xyz)


def classify(styles, est, day):
    s = by_style(est)[:day]
    revenue = s[-364:].sum(axis=0) * styles.price.to_numpy()
    cv = weekly_cv(s, styles.launch_day.to_numpy(), day)
    return Segments(abc(revenue), xyz(cv), revenue, cv)


def size_mix(styles, est, day, prior, window=182):
    """Each style's size split, pulled towards its category when it has sold little."""
    units = est[max(0, day - window):day].sum(axis=0).reshape(-1, K)
    cat = styles.category.to_numpy()
    base = np.zeros_like(units)
    for c in np.unique(cat):
        tot = units[cat == c].sum(axis=0)
        base[cat == c] = tot / tot.sum() if tot.sum() else np.array(RATIO_PACK) / sum(RATIO_PACK)
    return (units + prior * base) / (units.sum(axis=1, keepdims=True) + prior), base


def candidates(styles, est, origins, prior):
    """Week-ahead sku forecasts for every method, setting and level."""
    style = by_style(est)
    mixes = np.array([size_mix(styles, est, o, prior)[0] for o in origins])
    out = {}
    for name, (fn, settings) in METHODS.items():
        for kw in settings:
            key = (name, tuple(sorted(kw.items())))
            out[(*key, "by size")] = fn(est, origins, **kw)
            out[(*key, "style x size mix")] = (fn(style, origins, **kw)[:, :, None] * mixes).reshape(len(origins), -1)
    return out


def pick_methods(styles, est, seg, day, prior, weeks=8):
    """Lowest WAPE per ABC-XYZ segment over the last weeks before `day`."""
    origins = [day - 7 * w for w in range(weeks, 0, -1)]
    actual = np.array([est[o:o + 7].sum(axis=0) for o in origins])
    cand = candidates(styles, est[:day], origins, prior)
    sku_seg = np.repeat(seg.label, K)
    picks = {}
    for s in np.unique(seg.label):
        m = sku_seg == s
        scores = {k: wape(actual[:, m], f[:, m]) if actual[:, m].sum() else np.inf for k, f in cand.items()}
        picks[str(s)] = min(scores, key=scores.get)
    return picks


def forecast_with(styles, est, seg, picks, day, prior):
    """Daily rate per sku for the week starting at `day`, using each segment's method."""
    mix, _ = size_mix(styles, est, day, prior)
    style, out = by_style(est), np.zeros(est.shape[1])
    sku_seg = np.repeat(seg.label, K)
    for pick in set(picks.values()):
        name, kw, level = pick
        fn = METHODS[name][0]
        if level == "by size":
            f = fn(est[:day], [day], **dict(kw))[0]
        else:
            f = (fn(style[:day], [day], **dict(kw))[0][:, None] * mix).ravel()
        m = np.isin(sku_seg, [s for s, p in picks.items() if p == pick])
        out[m] = f[m] / 7
    return out


@dataclass
class Plan:
    daily: np.ndarray
    sd: np.ndarray
    service: np.ndarray
    safety: np.ndarray
    rop: np.ndarray
    up_to: np.ndarray
    held: np.ndarray      # per style
    value_per_unit: np.ndarray
    units_needed: np.ndarray


def reorder_levels(styles, est, seg, daily, day, cfg):
    s = by_style(est)[max(0, day - 56):day]
    mean = np.maximum(s.mean(axis=0), 1e-9)
    cv2 = np.clip((s.var(axis=0, ddof=1) - mean) / mean ** 2, 0, 3)
    sd = daily_sd(daily, np.repeat(cv2, K))
    service = np.repeat([dict(cfg.service)[a] for a in seg.abc], K)
    cover = np.repeat([dict(cfg.cover_days)[a] for a in seg.abc], K)
    lm, ls = np.array([lead_stats(r) for r in styles.route]).T
    lm, ls = np.repeat(lm, K), np.repeat(ls, K)
    ss = safety_stock(service, daily, sd, lm, ls, cfg.review_days)
    rop = reorder_point(service, daily, sd, lm, ls, cfg.review_days)
    return sd, service, ss, rop, np.ceil(rop + np.maximum(daily * cover, 1))


def choose_held(styles, daily, rop, up_to, cfg):
    """Fill the store with the styles that earn most per unit of space.

    A partner style left at the outlet still keeps the sales the outlet can cover, so
    it only counts for the margin that would be lost by not holding it.
    """
    d = daily.reshape(-1, K).sum(axis=1)
    # space is booked when stock is ordered, so count the midpoint of the two order levels
    units = ((rop + up_to) / 2).reshape(-1, K).sum(axis=1)
    kept = np.where(styles.route == "outlet", cfg.outlet_has_size * cfg.customer_waits, 0.0)
    value = d * styles.margin.to_numpy() * (1 - kept) / np.maximum(units, 1e-9)
    rank = np.argsort(-value, kind="stable")
    held = np.zeros(len(styles), bool)
    held[rank] = np.cumsum(units[rank]) <= cfg.capacity * cfg.plan_to
    return held, value, units


def make_plan(styles, sales, closing, seg, picks, day, cfg, held=None):
    est = estimate_demand(sales, closing)
    daily = forecast_with(styles, est, seg, picks, day, cfg.size_prior)
    sd, service, ss, rop, up_to = reorder_levels(styles, est, seg, daily, day, cfg)
    chosen, value, units = choose_held(styles, daily, rop, up_to, cfg)
    return Plan(daily, sd, service, ss, rop, up_to, chosen if held is None else held, value, units)


__all__ = ["classify", "make_plan", "order_quantity", "pick_methods", "size_mix"]
