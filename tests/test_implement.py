import numpy as np
import pandas as pd
import pytest

from kh.costs import order_cost, stt_rate
from kh.implement import implement


def series(n=10):
    idx = pd.bdate_range("2019-01-01", periods=n)
    return idx, pd.Series(0.0, index=idx), pd.Series(0.0, index=idx)


def test_band_holds_between_trades():
    idx, book, nifty = series()
    h = pd.Series([1.0, 1.02, 1.04, 1.07, 1.07, 1.0, 1.0, 1.0, 1.0, 1.0], index=idx)
    out = implement(h, book, nifty, 1e7, band=0.05, slippage=0.0, roll_days=set())
    assert list(out["held"].round(2)) == [1.0, 1.0, 1.0, 1.07, 1.07, 1.0, 1.0, 1.0, 1.0, 1.0]
    assert out["trades"].sum() == 3  # open, step up, step down


def test_roll_costs_on_expiry_only():
    idx, book, nifty = series()
    h = pd.Series(1.0, index=idx)
    out = implement(h, book, nifty, 1e7, band=0.0, slippage=0.0, roll_days={idx[4]})
    t = idx[4]
    expect = order_cost(1e7, "buy", 0, stt_rate(t)) + order_cost(1e7, "sell", 0, stt_rate(t))
    assert out["costs"].iloc[4] == pytest.approx(expect)
    assert out["costs"].iloc[5] == 0


def test_short_cover_is_a_buy_and_net_return():
    idx, book, nifty = series(3)
    book.iloc[:] = [0.0, 0.02, 0.0]
    nifty.iloc[:] = [0.0, 0.01, 0.0]
    h = pd.Series([1.0, 0.5, 0.5], index=idx)
    out = implement(h, book, nifty, 1e7, band=0.0, slippage=0.0, roll_days=set())
    # day 1: the ₹1 crore short loses on NIFTY's +1% (less cash); cutting it to ₹50 lakh is a buy
    dt = 1 / 365.25
    cover = order_cost(5e6, "buy", 0, stt_rate(idx[1]))
    assert out["net"].iloc[1] == pytest.approx(0.02 - 1.0 * (0.01 - 0.065 * dt) - cover / 1e7)


def test_whole_lots():
    idx, book, nifty = series(3)
    level = pd.Series(10000.0, index=idx)
    h = pd.Series([1.0, 1.0, 0.2], index=idx)
    out = implement(h, book, nifty, 1e7, band=0.0, slippage=0.0, roll_days=set(), lot_units=75,
                    level=level)
    # ₹1 crore / ₹7.5 lakh a lot = 13.33 → 13 lots; 0.2 → 2.67 → 3 lots
    assert out["held"].iloc[0] == pytest.approx(13 * 75 * 10000 / 1e7)
    assert out["held"].iloc[2] == pytest.approx(3 * 75 * 10000 / 1e7)
    assert np.isclose(out["held"].iloc[1], out["held"].iloc[0])


def test_dividends_reduce_what_the_short_earns():
    idx, book, nifty = series(3)
    h = pd.Series([1.0, 1.0, 1.0], index=idx)
    q = pd.Series([0.0, 0.001, 0.0], index=idx)  # a 0.1% dividend on day 1
    a = implement(h, book, nifty, 1e7, band=0.0, slippage=0.0, roll_days=set())
    b = implement(h, book, nifty, 1e7, band=0.0, slippage=0.0, roll_days=set(), dividend=q)
    assert b["net"].iloc[1] == pytest.approx(a["net"].iloc[1] - 0.001)
