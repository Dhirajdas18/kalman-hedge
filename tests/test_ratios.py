import numpy as np
import pandas as pd
import pytest

from kh import ratios as R


def data(n=700, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2013-01-01", periods=n)
    x = pd.Series(rng.normal(0, 0.009, n), index=idx)
    y = 1.2 * x + pd.Series(rng.normal(0, 0.01, n), index=idx)
    return y, x


def test_ratios_use_only_the_past():
    y, x = data()
    a = R.rolling(y, x, 252)
    y2 = y.copy()
    y2.iloc[500] += 1.0
    b = R.rolling(y2, x, 252)
    assert a.iloc[500] == b.iloc[500] and a.iloc[501] != b.iloc[501]
    k1 = R.kalman(y, x, 0.5)
    k2 = R.kalman(y2, x, 0.5)
    assert k1.iloc[500] == pytest.approx(k2.iloc[500])
    assert k1.iloc[501] != pytest.approx(k2.iloc[501])


def test_blume_monthly_holds_between_month_ends():
    y, x = data()
    b = R.blume(y, x, monthly=True)
    m = b.loc["2014-03-03":"2014-03-28"]
    assert m.nunique() == 1
    assert R.blume(y, x).iloc[400] == pytest.approx(0.67 * R.rolling(y, x, 252).iloc[400] + 0.33)


def test_ewma_and_fixed_near_truth():
    y, x = data(2000)
    assert R.ewma(y, x, 63).iloc[-1] == pytest.approx(1.2, abs=0.25)
    assert (R.fixed(x, 1.0) == 1.0).all()


def test_dm_sign_and_zero():
    rng = np.random.default_rng(1)
    a = rng.normal(0, 1, 1000)
    t, _ = R.dm_test(a, a)
    assert t == 0
    t2, p = R.dm_test(0.5 * a, a)
    assert t2 < 0 and p < 0.01


def test_weekly_delta_to_daily_keeps_weekly_variance():
    assert R.weekly_to_daily(0.5, r_week=5e-4, r_day=1e-4) == pytest.approx(0.5)


def test_holdings_level_uses_current_holdings():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2013-01-01", periods=400)
    x = pd.Series(rng.normal(0, 0.009, 400), index=idx)
    stocks = pd.DataFrame({"A": 0.5 * x + rng.normal(0, 0.005, 400),
                           "B": 2.0 * x + rng.normal(0, 0.005, 400)}, index=idx)
    t = idx[300]
    holdings = {idx[299]: ["A"], idx[349]: ["B"]}
    h = R.holdings_kalman(stocks, x, holdings, 1e-3)
    assert h.loc[idx[320]] == pytest.approx(0.5, abs=0.1)
    assert h.loc[idx[380]] == pytest.approx(2.0, abs=0.1)
    assert t in h.index


def test_multi_ratios_find_two_betas_and_use_the_past():
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2013-01-01", periods=900)
    n = pd.Series(rng.normal(0, 0.009, 900), index=idx)
    b = 0.8 * n + pd.Series(rng.normal(0, 0.005, 900), index=idx)
    X = pd.DataFrame({"nifty": n, "bank": b})
    y = 1.0 * n + 0.0 * b + pd.Series(rng.normal(0, 0.008, 900), index=idx)
    r = R.rolling_multi(y, X, 252)
    assert r["nifty"].iloc[-1] == pytest.approx(1.0, abs=0.25)
    assert r["bank"].iloc[-1] == pytest.approx(0.0, abs=0.3)
    y2 = y.copy()
    y2.iloc[600] += 1
    assert R.rolling_multi(y2, X, 252).iloc[600].equals(r.iloc[600])
    k = R.kalman_multi(y, X, 0.01)
    assert list(k.columns) == ["nifty", "bank"]
    assert R.ewma_multi(y, X, 63).iloc[-1]["nifty"] == pytest.approx(1.0, abs=0.35)
