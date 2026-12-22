from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from sizeplan.config import Config
from sizeplan.engine import K, State, run, trim_to_capacity
from sizeplan.metrics import summary
from sizeplan.observed import estimate_demand
from sizeplan.planner import choose_held, classify, pick_methods
from sizeplan.policies import Current, Recommended
from sizeplan.world import World, make_world

SMALL = replace(Config(), styles=30, units_per_day=30, capacity=600)


class OrderOnce:
    launch_units = np.zeros(K, int)

    def __init__(self, qty, use_outlets=False):
        self.qty, self.use_outlets = qty, use_outlets

    def order(self, d, position, log, i, past):
        q = np.zeros_like(position)
        q[0] = self.qty if i == 0 else 0
        return q, np.zeros(len(position))


def one_sku_world(days, buyers, lag=-1, lead=2, route="warehouse"):
    """One style; `buyers` customers want size XS every day."""
    styles = pd.DataFrame({"style": ["ST001"], "category": ["Women tops"], "route": [route], "price": [100.0],
                           "cost": [50.0], "margin": [50.0], "launch_day": [0]})
    unit = (np.zeros(buyers, int), np.arange(buyers), np.full(buyers, lag), np.ones(buyers, bool),
            np.zeros(buyers), np.zeros(buyers))
    demand = np.zeros((days, 1, K), int)
    demand[:, 0, 0] = buyers
    return World(styles, None, demand, None, [unit] * days, np.full((days, 1), lead), None, 0)


def test_orders_arrive_after_the_lead_time():
    log, _ = run(one_sku_world(5, 1), SMALL, OrderOnce(3), 0, 5)
    assert log.opening[:, 0].tolist() == [0, 0, 3, 2, 1]
    assert log.sales[:, 0].tolist() == [0, 0, 1, 1, 1]
    assert log.lost.sum() == 2


@pytest.mark.parametrize("processing", [1, 3])
def test_returns_come_back_after_processing(processing):
    state = State.empty(K)
    state.on_hand[0] = 1
    cfg = replace(SMALL, processing_days=processing)
    log, _ = run(one_sku_world(6, 1, lag=0), cfg, OrderOnce(0), 0, 6, state)
    sold_on = np.flatnonzero(log.sales[:, 0]).tolist()
    assert sold_on == list(range(0, 6, processing))


def test_outlet_only_serves_partner_styles():
    for route, expected in (("outlet", 4), ("warehouse", 0)):
        log, _ = run(one_sku_world(2, 2, route=route), SMALL, OrderOnce(0, use_outlets=True), 0, 2)
        assert log.outlet.sum() == expected


def test_stock_balances():
    w = make_world(SMALL, 3)
    log, end = run(w, SMALL, Current(w.styles, SMALL), 0, 200)
    assert (log.closing == log.opening - log.sales).all()
    assert (log.closing >= 0).all() and (log.lost >= 0).all()
    assert (log.demand == w.demand[:200].reshape(200, -1)).all()


def test_capacity_goes_to_the_lowest_cover_first():
    out = trim_to_capacity(np.array([5, 5, 5]), np.array([1, 1, 1]), np.array([9.0, 0.0, 3.0]), 10)
    assert out.tolist() == [0, 5, 2]


def test_sold_out_days_are_filled_in():
    sales = np.zeros((30, K), int)
    closing = np.full((30, K), 5)
    sales[:20, 0] = 4
    closing[20:, 0] = 0
    est = estimate_demand(sales, closing)
    assert 2.5 < est[20, 0] <= 4
    assert (est >= sales).all() and (est[:20] == sales[:20]).all()


def test_store_space_goes_to_the_best_earners():
    styles = pd.DataFrame({"route": ["warehouse", "outlet", "warehouse"], "margin": [100.0, 100.0, 10.0]})
    daily = np.full(3 * K, 1.0)
    levels = np.full(3 * K, 5.0)
    cfg = replace(SMALL, capacity=60, plan_to=1.0)  # room for two styles of 30 units
    held, value, _ = choose_held(styles, daily, levels, levels, cfg)
    assert held.tolist() == [True, True, False]
    assert value[0] > value[1] > value[2]  # the outlet can cover part of style 2's sales


def test_full_run_is_deterministic_and_recommended_loses_less():
    def play():
        w = make_world(SMALL, 5)
        past, state = run(w, SMALL, Current(w.styles, SMALL), 0, 364)
        est = estimate_demand(past.sales, past.closing)
        seg = classify(w.styles, est, 364)
        picks = pick_methods(w.styles, est, seg, 364, SMALL.size_prior)
        return [summary(run(w, SMALL, p, 364, 420, state, past)[0], w.styles)
                for p in (Current(w.styles, SMALL), Recommended(w.styles, SMALL, seg, picks))]
    first, second = play(), play()
    assert first == second
    assert first[1]["lost_units"] < first[0]["lost_units"]
    assert first[0]["demand_units"] == first[1]["demand_units"]
