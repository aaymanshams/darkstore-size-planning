import numpy as np
import pandas as pd
import pytest

from sizeplan.sizes import size_gaps, whole_pack


def test_whole_pack():
    assert whole_pack(np.array([1, 2, 3, 3, 2, 1]) / 12).tolist() == [1, 2, 3, 3, 2, 1]
    for share in ([0.02, 0.11, 0.25, 0.31, 0.21, 0.10], [0.01, 0.01, 0.01, 0.01, 0.01, 0.95]):
        pack = whole_pack(share)
        assert pack.sum() == 12 and pack.min() >= 1


def test_broken_run_needs_one_size_out_and_another_sitting():
    styles = pd.DataFrame({"style": ["ST001", "ST002"], "category": "Women tops", "price": 100.0, "cost": 50.0,
                           "launch_day": 0})
    est = np.tile([1.0, 1, 1, 1, 1, 0.1] * 2, (10, 1))
    closing = np.tile([0, 5, 5, 5, 5, 10, 5, 5, 5, 5, 5, 10], (10, 1))
    sales = est.copy()
    sales[:, 0] = 0
    sku, broken = size_gaps(styles, sales, closing, est, 0, 10)
    assert broken.tolist() == [1.0, 0.0]
    assert sku.est_lost_units[0] == 10 and sku.est_lost_rs[0] == 1000
    assert sku.excess_units[5] == pytest.approx(7)  # 10 held, 28 days of cover is 3
