"""Four forecasting methods, run for many series at once.

Each takes daily demand (days x series) and returns the expected total for the
week starting at each origin day. Nothing after the origin is used.
"""
import numpy as np


def naive(y, origins):
    """Next week equals last week."""
    return np.array([y[o - 7:o].sum(axis=0) for o in origins])


def moving_average(y, origins, window=28):
    return np.array([7 * y[o - window:o].mean(axis=0) for o in origins])


def ema(y, origins, alpha=0.1):
    level, out, want = y[:14].mean(axis=0), {}, set(origins)
    for t in range(max(origins) + 1):
        if t in want:
            out[t] = 7 * level
        if t < len(y):
            level = level + alpha * (y[t] - level)
    return np.array([out[o] for o in origins])


def holt_winters(y, origins, alpha=0.1, beta=0.005, gamma=0.05, damp=0.95):
    """Additive weekly seasonality with a damped trend."""
    level, trend = y[:14].mean(axis=0), np.zeros(y.shape[1])
    season = y[:14].reshape(2, 7, -1).mean(axis=0) - level
    steps = np.cumsum(damp ** np.arange(1, 8)).sum()
    out, want = {}, set(origins)
    for t in range(max(origins) + 1):
        if t in want:
            out[t] = np.maximum(7 * level + steps * trend + season.sum(axis=0), 0)
        if t < len(y):
            s, prev = season[t % 7].copy(), level
            level = alpha * (y[t] - s) + (1 - alpha) * (level + damp * trend)
            trend = beta * (level - prev) + (1 - beta) * damp * trend
            season[t % 7] = gamma * (y[t] - level) + (1 - gamma) * s
    return np.array([out[o] for o in origins])


# settings tried on the validation weeks
METHODS = {
    "naive": (naive, [{}]),
    "moving average": (moving_average, [{"window": 28}, {"window": 56}]),
    "ema": (ema, [{"alpha": a} for a in (0.03, 0.06, 0.1, 0.2)]),
    "holt-winters": (holt_winters, [{"alpha": a, "gamma": g} for a in (0.03, 0.06, 0.1) for g in (0.02, 0.05)]),
}


def wape(actual, forecast):
    return np.abs(actual - forecast).sum() / actual.sum()


def mape(actual, forecast):
    """Only where something sold: MAPE is undefined at zero."""
    some = actual > 0
    return np.mean(np.abs(actual[some] - forecast[some]) / actual[some])
