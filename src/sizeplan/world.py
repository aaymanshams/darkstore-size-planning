"""The synthetic world: styles and customer demand. Planning code never reads the true curves."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import CATEGORIES, DIWALI, DOW, HISTORY_DAYS, HOLDOUT_DAYS, LEAD, MARGIN, SIZES, START

DAYS = HISTORY_DAYS + HOLDOUT_DAYS


@dataclass
class World:
    styles: pd.DataFrame
    dates: pd.DatetimeIndex
    demand: np.ndarray        # days x styles x sizes
    true_curve: np.ndarray    # styles x sizes
    units: list               # per day: sku, rank within sku, return lag (-1 = kept), sellable, two outlet draws
    lead: np.ndarray          # days x styles, lead time if ordered that day
    expected: np.ndarray      # days x styles x sizes, average demand before random noise
    seed: int


def festive(dates, lift):
    """Builds up over two weeks before Diwali, dips for five days after."""
    f = np.ones((len(dates), len(lift)))
    for d in pd.to_datetime(list(DIWALI)):
        gap = (d - dates).days.to_numpy()
        up = (gap >= 0) & (gap <= 14)
        f[up] = 1 + (lift - 1) * (1 - gap[up] / 15)[:, None]
        f[(gap < 0) & (gap >= -5)] = 0.8
    return f


def make_world(cfg, seed):
    rng = np.random.default_rng(seed)
    n = cfg.styles
    dates = pd.date_range(START, periods=DAYS)
    names = list(CATEGORIES)
    cat = rng.choice(len(names), n, p=[CATEGORIES[c][0] for c in names])
    brand = rng.integers(0, cfg.brands, n)
    partner = brand < round(cfg.brands * cfg.partner_brand_share)
    route = np.where(partner, "outlet", "warehouse")
    price = np.array([CATEGORIES[names[c]][1] for c in cat]) * rng.lognormal(0, 0.25, n)
    price = np.round(price / 50) * 50 - 1
    margin = np.where(partner, MARGIN["outlet"], MARGIN["warehouse"])

    # about 60% run all year, 25% launch during it, 15% fade out
    kind = rng.choice(["core", "launch", "fading"], n, p=[0.60, 0.25, 0.15])
    t = np.arange(DAYS)[:, None]
    launch = np.where(kind == "launch", rng.integers(60, HISTORY_DAYS - 28, n), 0)
    life = np.where(t >= launch, 1.0, 0.0)
    life = np.where(kind == "launch", life * np.exp(-np.maximum(t - launch, 0) / 240), life)
    life = np.where(kind == "fading", np.exp(-t / rng.integers(150, 400, n)), life)

    promo = np.ones((DAYS, n))
    for j in range(n):
        for s in rng.integers(0, DAYS - 7, rng.poisson(2)):
            promo[s:s + 7, j] = 1.8

    base = rng.lognormal(0, cfg.popularity_sigma, n)
    lift = np.array([CATEGORIES[names[c]][3] for c in cat])
    rate = base * life * promo * festive(dates, lift) * np.array(DOW)[dates.day_of_week][:, None]
    rate *= cfg.units_per_day / rate[:HISTORY_DAYS].sum(axis=1).mean()
    smooth = rate.copy()
    rate *= rng.gamma(cfg.day_noise_shape, 1 / cfg.day_noise_shape, rate.shape)

    curve = np.array([rng.dirichlet(np.array(CATEGORIES[names[c]][4]) * cfg.size_concentration) for c in cat])
    demand = rng.poisson(rate[:, :, None] * curve[None])

    styles = pd.DataFrame({
        "style": [f"ST{j + 1:03d}" for j in range(n)],
        "category": [names[c] for c in cat],
        "brand": [f"Brand {chr(65 + b)}" for b in brand],
        "route": route, "price": price, "cost": np.round(price * (1 - margin), 0),
        "margin": np.round(price * margin, 0), "launch_day": launch,
        "return_rate": [CATEGORIES[names[c]][2] for c in cat],
    })

    # everything random about a unit is fixed here so every policy meets the same customers
    units, k = [], len(SIZES)
    ret = np.repeat(styles.return_rate.to_numpy(), k)
    for d in range(DAYS):
        q = demand[d].ravel()
        sku = np.repeat(np.arange(n * k), q)
        rank = np.arange(len(sku)) - np.repeat(np.cumsum(q) - q, q)
        lag = np.where(rng.random(len(sku)) < cfg.instant_return_share, 0, rng.integers(2, 8, len(sku)))
        lag = np.where(rng.random(len(sku)) < ret[sku], lag, -1)
        units.append((sku, rank, lag, rng.random(len(sku)) < cfg.sellable_share,
                      rng.random(len(sku)), rng.random(len(sku))))
    lead = np.zeros((DAYS, n), dtype=int)
    for r, (vals, p) in LEAD.items():
        mask = route == r
        lead[:, mask] = rng.choice(vals, (DAYS, mask.sum()), p=p)
    return World(styles, dates, demand, curve, units, lead, smooth[:, :, None] * curve[None], seed)
