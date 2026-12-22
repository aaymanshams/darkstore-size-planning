import numpy as np
import pytest

from sizeplan.classify import abc, weekly_cv, xyz


def test_abc_by_cumulative_revenue():
    # sorted 50, 25, 10, 10, 5: running share before each is 0, 50, 75, 85, 95%
    assert abc([10, 50, 5, 25, 10]).tolist() == ["A", "A", "C", "A", "B"]


def test_top_style_is_always_a():
    assert abc([99, 1]).tolist() == ["A", "C"]


def test_xyz_cuts():
    assert xyz([0.1, 0.5, 0.99, 1.0, np.inf]).tolist() == ["X", "Y", "Y", "Z", "Z"]


def test_weekly_cv_ignores_days_before_launch():
    steady = np.ones((28, 2))
    steady[:14, 1] = 0
    cv = weekly_cv(steady, np.array([0, 14]), 28)
    assert cv == pytest.approx([0, 0])
