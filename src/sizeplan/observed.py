"""What a planner can see: sales and stock, never lost demand. Fills the gaps from in-stock days."""
import numpy as np

from .config import RATIO_PACK
from .engine import K


def estimate_demand(sales, closing, window=56, prior_days=7):
    """Replace sales on sold-out days with the recent in-stock rate, if that is higher.

    A small prior from the style's own rate and the standard size ratio covers sizes
    that have hardly been in stock.
    """
    sold_out = closing == 0
    ok = np.where(sold_out, 0, sales)
    share = np.tile(np.array(RATIO_PACK) / sum(RATIO_PACK), sales.shape[1] // K)
    style = np.repeat(sales.reshape(len(sales), -1, K).sum(axis=2), K, axis=1)

    def trailing(x):
        c = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, axis=0)])
        hi = np.arange(len(x)) + 1
        return c[hi] - c[np.maximum(hi - window, 0)]

    days = np.minimum(np.arange(len(sales)) + 1, window)[:, None]
    prior = trailing(style) / days * share
    rate = (trailing(ok) + prior_days * prior) / (trailing(~sold_out) + prior_days)
    return np.where(sold_out, np.maximum(sales, rate), sales)


def by_style(x):
    return x.reshape(x.shape[0], -1, K).sum(axis=2)
