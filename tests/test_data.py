import pandas as pd

from kh.data import LAST_DAY, calendar, read_panel


def test_calendar_never_passes_last_day(tmp_path):
    days = pd.bdate_range("2025-11-20", "2025-12-05")
    pd.DataFrame({"date": days, "symbol": "A"}).to_parquet(tmp_path / "panel.parquet")
    cal = calendar(tmp_path, start="2025-01-01", end="2026-01-01")
    assert cal.max() <= pd.Timestamp(LAST_DAY) and len(cal) == 5


def test_read_panel_stops_at_end(tmp_path):
    days = pd.bdate_range("2019-12-25", "2020-01-10")
    pd.DataFrame({"date": days, "symbol": "A"}).to_parquet(tmp_path / "panel.parquet")
    last = read_panel(["date"], tmp_path, end="2019-12-31")["date"].max()
    assert last == pd.Timestamp("2019-12-31")
