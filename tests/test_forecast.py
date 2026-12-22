import numpy as np
import pytest

from sizeplan.forecast import METHODS, holt_winters, mape, moving_average, naive, wape

WEEK = np.array([1, 1, 1, 2, 3, 6, 5.0])


def test_steady_weekly_pattern_is_learned_by_all():
    y = np.tile(WEEK, 12)[:, None]
    for name, (fn, settings) in METHODS.items():
        assert fn(y, [70, 77], **settings[0]) == pytest.approx(19, rel=0.12), name
    assert holt_winters(y, [77])[0, 0] == pytest.approx(19)


def test_no_peeking_past_the_origin():
    rng = np.random.default_rng(0)
    y = rng.poisson(3, (84, 4)).astype(float)
    changed = y.copy()
    changed[70:] = 99
    for fn, settings in METHODS.values():
        for kw in settings:
            assert np.array_equal(fn(y, [70], **kw), fn(changed, [70], **kw))


def test_simple_methods():
    y = np.arange(56.0)[:, None]
    assert naive(y, [56])[0, 0] == y[49:].sum()
    assert moving_average(y, [56])[0, 0] == pytest.approx(7 * y[28:].mean())


def test_error_measures():
    a, f = np.array([0, 2, 4.0]), np.array([1, 1, 4.0])
    assert wape(a, f) == pytest.approx(2 / 6)
    assert mape(a, f) == pytest.approx(0.25)  # the zero is left out
