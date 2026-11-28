"""Zerodha futures charges (zerodha.com/charges, F&O futures, read 2026-11-28), with STT on sells at
the rate of each date."""

import pandas as pd

RF = 0.065  # cash rate a year

RATES_DATE = "2026-11-28"
BROKERAGE, BROKERAGE_CAP = 0.0003, 20.0
STT_SELL = 0.0005  # today's rate (from 1 April 2026)
# Futures STT on sells by date (Finance Act 2023 raised it from 0.01%; then Oct 2024, Apr 2026).
# 0.01% is taken for all days before April 2023; whether it already applied in 2014-2015 is
# unconfirmed.
STT_SCHEDULE = [("2023-04-01", 0.0001), ("2024-10-01", 0.000125), ("2026-04-01", 0.0002)]
EXCHANGE = 0.0000183  # NSE transaction charge
SEBI = 10 / 1e7
GST = 0.18  # on brokerage, transaction and SEBI charges
STAMP_BUY = 0.00002
SLIPPAGE = 0.0001  # each side: NIFTY futures are the most liquid contract



def stt_rate(t: pd.Timestamp) -> float:
    """Futures STT on sells in force on day `t`."""
    for until, rate in STT_SCHEDULE:
        if t < pd.Timestamp(until):
            return rate
    return STT_SELL


def order_cost(value: float, side: str, slippage: float = SLIPPAGE, stt: float = STT_SELL) -> float:
    """Rupee cost of one futures order of `value` rupees, `side` "buy" or "sell"."""
    if value <= 0:
        return 0.0
    fees = (min(BROKERAGE * value, BROKERAGE_CAP) + (EXCHANGE + SEBI) * value) * (1 + GST)
    tax = stt * value if side == "sell" else STAMP_BUY * value
    return fees + tax + slippage * value
