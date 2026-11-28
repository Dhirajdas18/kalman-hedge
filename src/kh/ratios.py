"""Hedge ratios for the book against NIFTY. Every function returns h indexed by the day it is used:
h on day t is built from data up to day t−1's close."""

from statistics import NormalDist

import numpy as np
import pandas as pd

from kh.kalman import kfilter


def fixed(x: pd.Series, value: float = 1.0) -> pd.Series:
    return pd.Series(value, index=x.index)


def rolling(y: pd.Series, x: pd.Series, window: int) -> pd.Series:
    """OLS slope over the `window` days before each day."""
    cov = (y * x).rolling(window).mean() - y.rolling(window).mean() * x.rolling(window).mean()
    var = (x * x).rolling(window).mean() - x.rolling(window).mean() ** 2
    return (cov / var).shift(1)


def ewma(y: pd.Series, x: pd.Series, halflife: float = 63) -> pd.Series:
    """Exponentially weighted slope (weights halve every `halflife` days), up to yesterday."""
    my, mx = y.ewm(halflife=halflife).mean(), x.ewm(halflife=halflife).mean()
    cov = (y * x).ewm(halflife=halflife).mean() - my * mx
    var = (x * x).ewm(halflife=halflife).mean() - mx**2
    return (cov / var).shift(1)


def blume(y: pd.Series, x: pd.Series, monthly: bool = False) -> pd.Series:
    """0.67 × the 252-day OLS beta + 0.33; with `monthly`, set at each month-end and held."""
    b = 0.67 * rolling(y, x, 252) + 0.33
    if not monthly:
        return b
    ends = b.groupby(b.index.to_period("M")).tail(1).index
    held = pd.Series(np.nan, index=b.index)
    # the value known on each month's last day is used from the next day until the next month-end
    held.loc[ends] = b.shift(-1).loc[ends]
    return held.shift(1).ffill()


def kalman(y: pd.Series, x: pd.Series, delta: float, lag: bool = False) -> pd.Series:
    """Yesterday's Kalman beta on today's NIFTY; with `lag`, yesterday's NIFTY is also in the model
    (its coefficient can't be hedged with today's futures and is ignored)."""
    cols = [np.ones(len(x)), x.to_numpy()]
    if lag:
        cols.append(x.shift(1).fillna(0).to_numpy())
    out = kfilter(y.to_numpy(), np.column_stack(cols), delta)
    return pd.Series(out["pred"][:, 1], index=x.index)


def weekly_to_daily(delta_week: float, r_week: float, r_day: float) -> float:
    """δ for a daily filter whose beta drifts as much per week as the weekly fit allows:
    Q_day = Q_week / 5, so δ_day = δ_week · R_week / (5 · R_day)."""
    return delta_week * r_week / (5 * r_day)


def holdings_kalman(stocks: pd.DataFrame, x: pd.Series, holdings: dict, delta: float) -> pd.Series:
    """One filter per stock against NIFTY (shared δ); the book's ratio on day t is the average of
    the predicted betas of the stocks held on day t (the month-end list in force)."""
    betas = pd.DataFrame({s: kalman(stocks[s], x, delta) for s in stocks.columns})
    ends = sorted(holdings)
    out = pd.Series(np.nan, index=x.index)
    for j, t in enumerate(ends):
        stop = ends[j + 1] if j + 1 < len(ends) else x.index[-1]
        span = x.index[(x.index > t) & (x.index <= stop)]
        held = [s for s in holdings[t] if s in betas]
        if held and len(span):
            out.loc[span] = betas.loc[span, held].mean(axis=1)
    return out


def dm_test(e1, e2, lags: int = 5) -> tuple[float, float]:
    """Diebold–Mariano on squared errors: t of mean(e1² − e2²) with a Newey–West standard error.
    Negative t: the first has the smaller squared errors. Returns (t, two-sided p)."""
    d = np.asarray(e1, float) ** 2 - np.asarray(e2, float) ** 2
    d = d[~np.isnan(d)]
    n, m = len(d), d.mean()
    u = d - m
    var = u @ u / n
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    if var <= 0:
        return 0.0, 1.0
    t = m / np.sqrt(var / n)
    return float(t), float(2 * (1 - NormalDist().cdf(abs(t))))
