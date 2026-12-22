"""Settings. ASSUMPTIONS.md gives the source or reason for each one."""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RESULTS = ROOT / "results"

SIZES = ("XS", "S", "M", "L", "XL", "XXL")
START = "2025-10-06"        # a Monday
HISTORY_DAYS = 52 * 7
HOLDOUT_DAYS = 8 * 7
DIWALI = ("2025-10-20", "2026-11-08")

# category: (style share, average price Rs, return rate, festive lift, size curve XS-XXL)
CATEGORIES = {
    "Women tops":     (0.20, 1100, 0.29, 1.3, (0.10, 0.22, 0.28, 0.21, 0.13, 0.06)),
    "Women dresses":  (0.14, 2000, 0.36, 1.4, (0.11, 0.24, 0.28, 0.20, 0.12, 0.05)),
    "Women kurtas":   (0.16, 1600, 0.31, 2.0, (0.05, 0.15, 0.25, 0.26, 0.19, 0.10)),
    "Women bottoms":  (0.10, 1500, 0.34, 1.2, (0.07, 0.19, 0.27, 0.23, 0.16, 0.08)),
    "Men t-shirts":   (0.14, 900, 0.24, 1.2, (0.03, 0.13, 0.27, 0.30, 0.18, 0.09)),
    "Men shirts":     (0.14, 1700, 0.28, 1.5, (0.03, 0.12, 0.26, 0.31, 0.19, 0.09)),
    "Men bottoms":    (0.12, 1900, 0.32, 1.2, (0.02, 0.11, 0.25, 0.31, 0.21, 0.10)),
}
DOW = (0.90, 0.92, 1.00, 1.02, 1.20, 1.55, 1.45)
RATIO_PACK = (1, 2, 3, 3, 2, 1)

# supply route: lead time in days and its probability
LEAD = {
    "warehouse": ((2, 3, 4, 6), (0.25, 0.50, 0.20, 0.05)),
    "outlet": ((1, 2, 3), (0.60, 0.30, 0.10)),
}
MARGIN = {"warehouse": 0.50, "outlet": 0.30}  # share of selling price


@dataclass(frozen=True)
class Config:
    styles: int = 400
    brands: int = 16
    partner_brand_share: float = 0.5
    units_per_day: float = 400.0
    popularity_sigma: float = 1.0
    size_concentration: float = 40.0   # lower = styles stray further from the category curve
    day_noise_shape: float = 4.0       # gamma shape for style-day demand swings
    capacity: int = 6000               # units the dark store can hold

    # returns
    instant_return_share: float = 0.6  # handed back at the home trial
    sellable_share: float = 0.95
    processing_days: int = 3           # current: 72 hours back to sellable

    # sourcing a customer order from a partner outlet
    outlet_has_size: float = 0.75
    customer_waits: float = 0.70       # accepts a slower delivery instead of 60 minutes

    # current policy
    target_days: float = 14.0
    sales_window: int = 28

    # recommended policy, by ABC class
    service: tuple = (("A", 0.95), ("B", 0.90), ("C", 0.80))
    cover_days: tuple = (("A", 3.0), ("B", 4.0), ("C", 5.0))
    review_days: float = 1.0
    plan_to: float = 0.90              # fill the store to this share, leaving room for peaks and returns
    size_prior: float = 20.0           # units of category evidence mixed into each style's curve
