import numpy as np
import pandas as pd

from kh.book import momentum_book


def panel(n_stocks=30, days=320, seed=0, spike=None):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2013-01-01", periods=days)
    rows = []
    for j in range(n_stocks):
        px = 100 * np.cumprod(1 + rng.normal(0.0005 * j / n_stocks, 0.01, days))
        if spike is not None and j == spike[0]:
            px[spike[1]:] *= 3  # a jump after the decision day
        for i, d in enumerate(idx):
            rows.append({"date": d, "symbol": f"S{j:02d}", "adj_close": px[i], "in_uni": True})
    return pd.DataFrame(rows)


def test_top_n_held_from_next_day():
    p = panel()
    b = momentum_book(p, "2013-12-01", "2014-03-31", n=5)
    first = min(b["holdings"])
    assert len(b["holdings"][first]) == 5
    assert b["ret"].index[0] > first


def test_no_look_ahead():
    p = panel()
    idx = pd.DatetimeIndex(p["date"].unique())
    t = idx[idx <= pd.Timestamp("2013-12-31")][-1]
    a = momentum_book(p, "2013-12-01", "2014-01-31", n=5)["holdings"][t]
    b = momentum_book(panel(spike=(0, idx.get_loc(t) + 1)), "2013-12-01", "2014-01-31", n=5)
    assert b["holdings"][t] == a  # a jump after t can't change the picks made at t


def test_missing_return_counts_as_zero():
    p = panel(n_stocks=3, days=300)
    b0 = momentum_book(p, "2013-12-01", "2014-01-31", n=3)
    d = b0["ret"].index[3]
    held = b0["holdings"][max(k for k in b0["holdings"] if k < d)]
    p.loc[(p.symbol == held[0]) & (p.date == d), "adj_close"] = np.nan
    b1 = momentum_book(p, "2013-12-01", "2014-01-31", n=3)
    assert not np.isnan(b1["ret"].loc[d])


def test_fewer_than_n_eligible():
    p = panel(n_stocks=4, days=300)
    b = momentum_book(p, "2013-12-01", "2014-01-31", n=20)
    assert all(len(v) == 4 for v in b["holdings"].values())
