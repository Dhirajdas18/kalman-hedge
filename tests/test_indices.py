import pandas as pd
import pytest

from kh.indices import index_closes


def write(tmp, day, rows):
    (tmp / "index").mkdir(exist_ok=True)
    recs = [{"date": pd.Timestamp(day), "index": n, "open": c, "high": c, "low": c, "close": c}
            for n, c in rows]
    pd.DataFrame(recs).to_parquet(tmp / "index" / f"{day}.parquet")


def test_aliases_join_and_files_after_end_are_ignored(tmp_path):
    write(tmp_path, "2015-03-30", [("CNX Nifty", 100.0), ("Nifty Bank", 200.0)])
    write(tmp_path, "2015-03-31", [("Nifty 50", 101.0), ("Nifty Bank", 202.0)])
    write(tmp_path, "2015-04-01", [("Nifty 50", 999.0), ("Nifty Bank", 999.0)])
    c = index_closes(tmp_path, end="2015-03-31", start="2015-01-01")
    assert list(c.columns) == ["nifty", "bank", "div"]
    assert len(c) == 2 and c["nifty"].iloc[1] == pytest.approx(101.0)


def test_dividend_points_read(tmp_path):
    write(tmp_path, "2016-01-04", [("Nifty 50", 100.0), ("Nifty Bank", 200.0),
                                   ("Nifty50 Dividend Points", 5.0)])
    c = index_closes(tmp_path, end="2016-01-04", start="2016-01-01")
    assert c["div"].iloc[0] == 5.0
