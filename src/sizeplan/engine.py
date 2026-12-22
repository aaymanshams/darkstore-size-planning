"""Day-by-day stock simulation shared by every policy."""
from dataclasses import dataclass

import numpy as np

from .config import SIZES

K = len(SIZES)
PIPE = 24  # longest wait for anything to arrive, in days


@dataclass
class State:
    on_hand: np.ndarray      # per sku
    arriving: np.ndarray     # sku x day offset, replenishment
    returning: np.ndarray    # sku x day offset, returns on their way back to the shelf

    def copy(self):
        return State(self.on_hand.copy(), self.arriving.copy(), self.returning.copy())

    @classmethod
    def empty(cls, n_sku):
        return cls(np.zeros(n_sku, int), np.zeros((n_sku, PIPE), int), np.zeros((n_sku, PIPE), int))


@dataclass
class Log:
    """One row per simulated day, one column per sku."""
    demand: np.ndarray
    sales: np.ndarray        # from the dark store
    outlet: np.ndarray       # sourced from a partner outlet
    opening: np.ndarray      # stock at the start of trading
    closing: np.ndarray
    ordered: np.ndarray
    returned: np.ndarray     # units sold this day that the customer later hands back
    processing: np.ndarray   # units returned but not yet back on the shelf
    first_day: int

    @property
    def lost(self):
        return self.demand - self.sales - self.outlet


def trim_to_capacity(order, position, cover, capacity):
    """If the store would overflow, serve the lines with the least cover first."""
    room = capacity - position.sum()
    if order.sum() <= room:
        return order
    out = np.zeros_like(order)
    if room <= 0:
        return out
    rank = np.argsort(cover, kind="stable")
    before = np.cumsum(order[rank]) - order[rank]
    out[rank] = np.clip(room - before, 0, order[rank])
    return out


def run(world, cfg, policy, first, last, state=None, past=None):
    """Simulate days first..last-1. `past` is the Log so far, which policies may read."""
    n_sku = len(world.styles) * K
    s = state.copy() if state else State.empty(n_sku)
    T = last - first
    log = Log(*(np.zeros((T, n_sku), int) for _ in range(8)), first_day=first)
    partner = np.repeat((world.styles.route == "outlet").to_numpy(), K)
    launch = world.styles.launch_day.to_numpy()

    for i, d in enumerate(range(first, last)):
        s.on_hand += s.arriving[:, 0] + s.returning[:, 0]
        for pipe in (s.arriving, s.returning):
            pipe[:, :-1] = pipe[:, 1:]
            pipe[:, -1] = 0
        # every policy gets the same opening delivery when a style launches
        new = np.repeat(launch == d, K)
        if new.any():
            s.on_hand += np.where(new, np.tile(policy.launch_units, len(world.styles)), 0)

        log.opening[i] = s.on_hand
        sku, rank, lag, sellable, u_has, u_waits = world.units[d]
        served = rank < s.on_hand[sku]
        via = ~served & partner[sku] & (u_has < cfg.outlet_has_size) & (u_waits < cfg.customer_waits)
        via &= policy.use_outlets
        log.demand[i] = np.bincount(sku, minlength=n_sku)
        log.sales[i] = np.bincount(sku[served], minlength=n_sku)
        log.outlet[i] = np.bincount(sku[via], minlength=n_sku)
        s.on_hand -= log.sales[i]

        # outlet items go back to the outlet, so only store sales come back to the shelf
        back = served & (lag >= 0)
        log.returned[i] = np.bincount(sku[back], minlength=n_sku)
        for l in np.unique(lag[back]):
            hit = back & (lag == l)
            good = hit & sellable
            s.returning[:, l + cfg.processing_days - 1] += np.bincount(sku[good], minlength=n_sku)
        log.processing[i] = s.returning[:, :cfg.processing_days].sum(axis=1)
        log.closing[i] = s.on_hand

        position = s.on_hand + s.arriving.sum(axis=1)
        order, cover = policy.order(d, position, log, i, past)
        order = trim_to_capacity(order, position, cover, cfg.capacity)
        log.ordered[i] = order
        np.add.at(s.arriving, (np.arange(n_sku), np.repeat(world.lead[d], K) - 1), order)
    return log, s


def join(a, b):
    """Stitch two consecutive logs together."""
    fields = ("demand", "sales", "outlet", "opening", "closing", "ordered", "returned", "processing")
    return Log(*(np.vstack([getattr(a, f), getattr(b, f)]) for f in fields), first_day=a.first_day)
