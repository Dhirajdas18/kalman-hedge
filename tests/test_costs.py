import pandas as pd
import pytest

from kh.costs import order_cost, stt_rate


def test_stt_by_date():
    assert stt_rate(pd.Timestamp("2016-05-02")) == 0.0001
    assert stt_rate(pd.Timestamp("2025-01-02")) == 0.0002
    assert stt_rate(pd.Timestamp("2026-11-27")) == 0.0005


def test_buy_and_sell():
    v = 1e7  # brokerage capped at ₹20
    fees = (20 + (0.0000183 + 1e-6) * v) * 1.18
    assert order_cost(v, "buy", 0, 0.0001) == pytest.approx(fees + 0.00002 * v)
    assert order_cost(v, "sell", 0, 0.0001) == pytest.approx(fees + 0.0001 * v)
