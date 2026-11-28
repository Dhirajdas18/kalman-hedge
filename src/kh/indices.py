"""NIFTY 50 and Bank NIFTY daily closes from the lake's daily index files
(lake/index/YYYY-MM-DD.parquet). Files are named by date, so those after `end` are never opened."""

from pathlib import Path

import pandas as pd

from kh.data import LAST_DAY, START, lake

ALIASES = {"nifty": ("S&P CNX Nifty", "CNX Nifty", "Nifty 50"),
           "bank": ("Nifty Bank", "CNX Bank", "Bank Nifty"),
           "div": ("Nifty50 Dividend Points",)}  # NIFTY dividends so far this year, in index points


def index_closes(lake_dir=None, end: str = LAST_DAY, start: str = START) -> pd.DataFrame:
    """Daily closes, columns `nifty`, `bank` and `div` (NIFTY's dividend points, reset each
    year), for files dated in [start, min(end, LAST_DAY)]."""
    end = min(pd.Timestamp(end), pd.Timestamp(LAST_DAY))
    files = [f for f in sorted(Path(lake(lake_dir), "index").glob("*.parquet"))
             if pd.Timestamp(start) <= pd.Timestamp(f.stem) <= end]
    rows = []
    for f in files:
        d = pd.read_parquet(f, columns=["index", "close"])
        row = {"date": pd.Timestamp(f.stem)}
        for key, names in ALIASES.items():
            hit = d.loc[d["index"].isin(names), "close"]
            row[key] = float(hit.iloc[0]) if len(hit) else float("nan")
        rows.append(row)
    return pd.DataFrame(rows).set_index("date")
