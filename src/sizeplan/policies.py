"""The current rule and the recommended one. Both see only sales and stock."""
import numpy as np

from .config import RATIO_PACK
from .engine import K
from .inventory import order_quantity
from .planner import make_plan
from .sizes import whole_pack

LAUNCH_PACKS = 2


class Current:
    """Top-up, weekly by default: every size back to its standard-ratio share of two weeks of style sales.

    Rate of sale only counts days the style had something in stock, and every live style
    is topped up to at least one size pack, so slow or sold-out styles stay on the list.
    `mix` replaces the standard 1-2-3-3-2-1 with another size mix per style.
    """
    launch_units = np.array(RATIO_PACK) * LAUNCH_PACKS

    def __init__(self, styles, cfg, use_outlets=False, scale=1.0, every=7, mix=None):
        self.launch = styles.launch_day.to_numpy()
        self.cfg, self.use_outlets, self.scale, self.every = cfg, use_outlets, scale, every
        mix = np.tile(np.array(RATIO_PACK) / sum(RATIO_PACK), (len(styles), 1)) if mix is None else mix
        self.mix, self.pack = mix, np.array([whole_pack(m) for m in mix])

    def order(self, d, position, log, i, past):
        if d % self.every:
            return np.zeros_like(position), np.zeros(len(position))
        w = self.cfg.sales_window

        def recent(field):
            x = getattr(log, field)[max(0, i + 1 - w):i + 1]
            if past is not None and len(x) < w:
                x = np.vstack([getattr(past, field)[len(x) - w:], x])
            return x.reshape(len(x), -1, K).sum(axis=2)

        days = (recent("opening") > 0).sum(axis=0)
        rate = recent("sales").sum(axis=0) / np.maximum(days, 7)
        want = rate[:, None] * self.cfg.target_days * self.scale * self.mix
        target = np.maximum(np.ceil(want - 1e-9), self.pack)
        target = np.where((d >= self.launch)[:, None], target, 0).ravel().astype(int)
        cover = position / np.maximum((rate[:, None] * self.mix).ravel(), 1e-9)
        return np.maximum(target - position, 0), cover


class Recommended:
    """Reorder each size at its own reorder point; re-forecast weekly."""
    launch_units = np.array(RATIO_PACK) * LAUNCH_PACKS

    def __init__(self, styles, cfg, seg, picks, held=None, use_outlets=True):
        self.styles, self.cfg, self.seg, self.picks = styles, cfg, seg, picks
        self.held, self.use_outlets, self.plan = held, use_outlets, None

    def order(self, d, position, log, i, past):
        if self.plan is None or i % 7 == 0:
            sales = np.vstack([past.sales + past.outlet, (log.sales + log.outlet)[:i + 1]])
            closing = np.vstack([past.closing, log.closing[:i + 1]])
            self.plan = make_plan(self.styles, sales, closing, self.seg, self.picks, d + 1, self.cfg, self.held)
            self.held = self.plan.held
        q = order_quantity(position, self.plan.rop, self.plan.up_to)
        q = np.where(np.repeat(self.held, K), q, 0)
        return q, position / np.maximum(self.plan.daily, 1e-9)
