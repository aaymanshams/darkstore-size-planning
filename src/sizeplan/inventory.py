"""Safety stock, reorder point and order-up-to level."""
import numpy as np
from scipy.stats import norm

from .config import LEAD


def lead_stats(route):
    days, p = (np.array(x, float) for x in LEAD[route])
    mean = (days * p).sum()
    return mean, np.sqrt(((days - mean) ** 2 * p).sum())


def daily_sd(mean, extra_cv2):
    """Poisson noise plus the style's own day-to-day swings."""
    return np.sqrt(mean + extra_cv2 * mean ** 2)


def safety_stock(service, d, sd, lead_mean, lead_sd, review=1.0):
    return norm.ppf(service) * np.sqrt((lead_mean + review) * sd ** 2 + d ** 2 * lead_sd ** 2)


def reorder_point(service, d, sd, lead_mean, lead_sd, review=1.0):
    """Expected demand until an order placed at the next review arrives, plus safety stock."""
    return np.ceil(d * (lead_mean + review) + safety_stock(service, d, sd, lead_mean, lead_sd, review))


def order_quantity(position, rop, up_to):
    return np.where(position <= rop, np.maximum(up_to - position, 0), 0).astype(int)
