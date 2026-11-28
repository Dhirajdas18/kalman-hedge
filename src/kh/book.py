"""The book being hedged: each month-end, the top 20 of the point-in-time top 200 by 12-1
momentum, equal weight, held from the next trading day to the next month-end. Daily return = mean
of the holdings' adjusted returns (a missing return counts as 0; equal weights restored daily, a
simplification)."""

import pandas as pd

from kh.data import read_panel

SKIP, LOOKBACK = 21, 252  # 12-1 momentum: price 21 days ago over price 252 days ago


def load(end: str, lake_dir=None) -> pd.DataFrame:
    return read_panel(["date", "symbol", "adj_close", "in_uni"], lake_dir, end)


def momentum_book(panel: pd.DataFrame, start, end, n: int = 20) -> dict:
    """`ret`: daily book returns after the first month-end in [start, end]; `holdings`: month-end →
    list of symbols held from the next day."""
    px = panel.pivot(index="date", columns="symbol", values="adj_close").astype(float)
    uni = panel.pivot(index="date", columns="symbol", values="in_uni").astype("boolean")
    uni = uni.fillna(False).astype(bool)
    ret = px.pct_change(fill_method=None)
    mom = px.shift(SKIP) / px.shift(LOOKBACK) - 1
    idx = px.index
    days = idx[(idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(end))]
    ends = pd.Series(days, index=days).groupby(days.to_period("M")).last().tolist()
    holdings, out = {}, {}
    for j, t in enumerate(ends):
        m = mom.loc[t].where(uni.loc[t]).dropna()
        held = list(m.nlargest(n).index)
        holdings[t] = held
        stop = ends[j + 1] if j + 1 < len(ends) else days[-1]
        span = idx[(idx > t) & (idx <= stop)]
        if held and len(span):
            out.update((ret.loc[span, held].fillna(0).mean(axis=1)).to_dict())
    return {"ret": pd.Series(out, name="book").sort_index(), "holdings": holdings}


