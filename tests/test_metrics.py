from datetime import date

import polars as pl
import pytest

from hmrec.eval.metrics import ap_at_k, map_at_k
from hmrec.eval.split import split

tx_fixture = pl.DataFrame(
    {
        "t_dat": [date(2020, 9, 15), date(2020, 9, 16), date(2020, 9, 22), date(2020, 9, 23)],
        "customer_idx": [0, 0, 1, 1],
        "article_id": [100, 111, 222, 333],
    }
)


def test_ap_basic():
    assert ap_at_k([1, 2, 3], {1, 3}) == pytest.approx((1 / 1 + 2 / 3) / 2)


def test_ap_empty_pred():
    assert ap_at_k([], {1}) == 0.0


def test_ap_truth_larger_than_k():
    assert ap_at_k(list(range(12)), set(range(20))) == pytest.approx(1.0)


def test_ap_only_first_k_count():
    assert ap_at_k([9] * 12 + [1], {1}) == 0.0


def test_map_missing_customer_counts_zero():
    assert map_at_k({1: [5]}, {1: {5}, 2: {7}}) == pytest.approx(0.5)


def test_split_boundaries():
    # cutoff 당일은 정답, cutoff+7 일은 제외, cutoff 전날은 기록
    hist, lab = split(tx_fixture, date(2020, 9, 16))
    assert hist["t_dat"].max() == date(2020, 9, 15)
    assert lab == {0: {111}, 1: {222}}
