"""A hedge ratio turned into a futures position on a book of `capital` rupees: re-hedge only when
the target ratio moves more than `band` from the held one, roll the whole position on each expiry
day, pay Zerodha futures costs, and earn the futures leg (the index return minus the cash rate)."""

import numpy as np
import pandas as pd

from kh.costs import RF, SLIPPAGE, order_cost, stt_rate


def implement(h: pd.Series, book: pd.Series, nifty: pd.Series, capital: float,
              band: float = 0.05, slippage: float = SLIPPAGE, roll_days: set = frozenset(),
              lot_units: int | None = None, level: pd.Series | None = None,
              dividend: pd.Series | None = None) -> pd.DataFrame:
    """Daily `net` hedged return on capital, `costs` (rupees), `held` ratio (short NIFTY per rupee
    of book, set at the day's close for the next day) and `trades` (orders). `h` is the ratio known
    at each day's close. With `lot_units`, the position is whole lots of `lot_units` × `level`.
    `dividend`: NIFTY's daily dividend yield; a future's price excludes it, so a short forgoes
    it."""
    idx = book.index
    dt = idx.to_series().diff().dt.days.fillna(1).to_numpy() / 365.25
    held, prev = 0.0, 0.0
    rows = []
    for i, t in enumerate(idx):
        q = 0.0 if dividend is None else dividend.iloc[i]
        pnl = book.iloc[i] - prev * (nifty.iloc[i] + q - RF * dt[i])  # on yesterday's hedge
        target = h.iloc[i]
        cost, trades = 0.0, 0
        if np.isfinite(target) and abs(target - held) > band:
            held = target
            if lot_units:
                lot = lot_units * level.iloc[i] / capital
                held = round(target / lot) * lot
        tax = stt_rate(t)
        if t in roll_days and prev != 0:  # the expiring contract is closed, the next month's opened
            cost = (order_cost(abs(prev) * capital, "buy", slippage, tax)
                    + order_cost(abs(held) * capital, "sell", slippage, tax))
            trades = 2
        elif held != prev:
            change = (held - prev) * capital  # more short = a sell; less short = a buy
            cost = order_cost(abs(change), "sell" if change > 0 else "buy", slippage, tax)
            trades = 1
        rows.append({"date": t, "net": pnl - cost / capital, "costs": cost, "held": held,
                     "trades": trades})
        prev = held
    return pd.DataFrame(rows).set_index("date")
