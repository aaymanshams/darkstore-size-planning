"""ABC by yearly revenue, XYZ by how much weekly demand swings."""
import numpy as np

ABC_CUTS = (0.80, 0.95)
XYZ_CUTS = (0.50, 1.00)


def abc(value):
    """A: styles making up the first 80% of revenue, B: the next 15%, C: the rest."""
    value = np.asarray(value, float)
    rank = np.argsort(-value, kind="stable")
    before = np.cumsum(value[rank]) - value[rank]
    share = before / value.sum()
    out = np.empty(len(value), dtype="<U1")
    out[rank] = np.where(share < ABC_CUTS[0], "A", np.where(share < ABC_CUTS[1], "B", "C"))
    return out


def weekly_cv(daily, launch_day, last_day):
    """Coefficient of variation of weekly demand, counting only weeks after launch."""
    out = np.zeros(daily.shape[1])
    for j in range(daily.shape[1]):
        x = daily[launch_day[j]:last_day, j]
        weeks = x[len(x) % 7:].reshape(-1, 7).sum(axis=1)
        out[j] = weeks.std(ddof=1) / weeks.mean() if len(weeks) > 1 and weeks.mean() > 0 else np.inf
    return out


def xyz(cv):
    cv = np.asarray(cv, float)
    return np.where(cv < XYZ_CUTS[0], "X", np.where(cv < XYZ_CUTS[1], "Y", "Z"))
