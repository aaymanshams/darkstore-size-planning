import numpy as np
import pytest

from sizeplan.inventory import lead_stats, order_quantity, reorder_point, safety_stock


def test_lead_time_stats():
    mean, sd = lead_stats("outlet")  # 1, 2, 3 days at 60, 30, 10%
    assert mean == pytest.approx(1.5)
    assert sd == pytest.approx(np.sqrt(0.6 * 0.25 + 0.3 * 0.25 + 0.1 * 2.25))


def test_safety_stock_by_hand():
    # z(95%) = 1.6449, sqrt((3+1) * 2^2 + 5^2 * 1^2) = sqrt(41)
    assert safety_stock(0.95, 5, 2, 3, 1) == pytest.approx(1.6449 * np.sqrt(41), abs=1e-3)


def test_rop_is_demand_over_lead_and_review_plus_safety():
    assert reorder_point(0.95, 5, 2, 3, 1) == np.ceil(5 * 4 + 1.6449 * np.sqrt(41))
    assert reorder_point(0.5, 5, 2, 3, 1) == 20  # 50% service needs no safety stock


def test_more_service_or_longer_lead_never_lowers_the_rop():
    levels = [reorder_point(s, 2, 1.5, 3, 1) for s in (0.8, 0.9, 0.95, 0.99)]
    assert levels == sorted(levels)
    assert reorder_point(0.95, 2, 1.5, 3, 1) > reorder_point(0.95, 2, 1.5, 1.5, 0.67)


def test_order_only_at_or_below_the_rop():
    q = order_quantity(np.array([4, 5, 6]), np.array([5, 5, 5]), np.array([9, 9, 9]))
    assert q.tolist() == [5, 4, 0]
