import json

import numpy as np
import pandas as pd
import pytest

import kh.reports as r


def fake():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2013-01-01", "2015-12-31")
    mkt = rng.normal(0.0004, 0.01, len(idx))
    rows = []
    for j in range(25):
        px = 100 * np.cumprod(1 + mkt * (0.8 + j / 50) + rng.normal(0, 0.01, len(idx)))
        rows += [{"date": d, "symbol": f"S{j}", "adj_close": px[i], "in_uni": True}
                 for i, d in enumerate(idx)]
    idx_df = pd.DataFrame({"nifty": 100 * np.cumprod(1 + mkt),
                           "bank": 100 * np.cumprod(1 + mkt * 1.2),
                           "div": (np.arange(len(idx)) * 0.4) % 100}, index=idx)
    return pd.DataFrame(rows), idx_df


def test_report_book_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    out = r.report_book(tmp_path)
    d = json.loads((tmp_path / "book.json").read_text())
    assert 0.5 < d["book"]["beta"] < 2 and out
    assert (tmp_path / "book.png").exists()


def test_rolling_beta_uses_past_only():
    idx = pd.bdate_range("2014-01-01", periods=80)
    x = pd.Series(np.random.default_rng(1).normal(0, 0.01, 80), index=idx)
    y = 1.5 * x
    b = r.rolling_beta(y, x, 20)
    assert b.iloc[21] == __import__("pytest").approx(1.5)
    y2 = y.copy()
    y2.iloc[50] += 1.0
    assert r.rolling_beta(y2, x, 20).iloc[50] == b.iloc[50]  # day 50 uses days 30-49 only


def test_report_kalman_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    out = r.report_kalman(tmp_path, seeds=3, n_days=400)
    d = json.loads((tmp_path / "kalman.json").read_text())
    assert d["synthetic"] and d["lake"]["delta"] > 0 and out
    assert (tmp_path / "kalman.png").exists()


def test_report_ratios_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    monkeypatch.setattr(r, "SCORE_START", "2015-03-01")
    out = r.report_ratios(tmp_path)
    d = json.loads((tmp_path / "ratios.json").read_text())
    assert "Blume, monthly" in d["methods"] and out
    assert (tmp_path / "ratios.png").exists()


def test_all_methods_scored_on_the_same_days(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    monkeypatch.setattr(r, "SCORE_START", "2014-01-01")  # before the 252-day ratios exist
    r.report_ratios(tmp_path)
    d = json.loads((tmp_path / "ratios.json").read_text())
    assert all(np.isfinite(m["beta_left"]) for m in d["methods"].values())


def test_report_two_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    monkeypatch.setattr(r, "SCORE_START", "2015-03-01")
    out = r.report_two(tmp_path)
    d = json.loads((tmp_path / "two.json").read_text())
    assert "Kalman, two hedges" in d["methods"] and out
    assert (tmp_path / "two.png").exists()


def test_report_costs_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    rolls = set(pd.bdate_range("2015-01-29", periods=12, freq="BME"))
    monkeypatch.setattr(r, "_roll_days", lambda end: rolls)
    monkeypatch.setattr(r, "SCORE_START", "2015-03-01")
    out = r.report_costs(tmp_path)
    d = json.loads((tmp_path / "costs.json").read_text())
    assert d["main"]["Blume, monthly"]["cost"] > 0 and out
    assert (tmp_path / "costs.png").exists()


def test_run_checks_refuses_and_reads_to_each_window_end(tmp_path, monkeypatch):
    import pytest

    f = tmp_path / "check.json"
    f.write_text("{}")
    monkeypatch.setattr(r, "CHECK", f)
    with pytest.raises(FileExistsError):
        r.run_checks()
    seen = []
    monkeypatch.setattr(r, "CHECK", tmp_path / "new.json")
    monkeypatch.setattr(r, "_window", lambda a, b, deltas: seen.append(b) or {"x": 1})
    monkeypatch.setattr(r, "_pick_deltas", lambda: {"day": 1.0})
    r.run_checks()
    assert seen == ["2022-12-31", "2025-11-26"]


def test_report_checks_needs_both_conditions(tmp_path, monkeypatch):
    m = {"effectiveness": 0.5, "cost": 0.005, "trades": 30, "dm_t": 0.0, "dm_p": 1.0}
    main = {"Blume, monthly": dict(m), "Kalman, per stock": dict(m, dm_t=-3.0, dm_p=0.003,
                                                                    effectiveness=0.52)}
    (tmp_path / "costs.json").write_text(json.dumps({"main": main}))
    win = {"days": 10, "Blume, monthly": dict(m), "Kalman, per stock": dict(m, effectiveness=0.49),
           "Kalman, daily δ": dict(m)}
    chk = tmp_path / "check.json"
    chk.write_text(json.dumps({"a": win, "b": win}))
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "CHECK", chk)
    out = r.report_checks(tmp_path)
    assert out["pre-registered rule: Kalman beats Blume"] == "fail"  # lower in the windows: no


def test_report_verdict_reads_saved_results(tmp_path, monkeypatch):
    import shutil

    for f in ("book", "kalman", "ratios", "two", "costs", "checks"):
        shutil.copy(f"docs/data/{f}.json", tmp_path / f"{f}.json")
    monkeypatch.setattr(r, "DATA", tmp_path)
    out = r.report_verdict(tmp_path)
    assert any("worst month" in k for k in out)
    assert (tmp_path / "verdict.png").exists()


def test_dividend_yield_from_points():
    idx = pd.bdate_range("2016-03-28", periods=6)
    df = pd.DataFrame({"nifty": [100.0] * 6, "div": [90.0, 91.0, 0.5, 1.5, np.nan, 2.5]}, index=idx)
    q = r.dividend_yield(df)
    assert q.iloc[1] == 0.01 and q.iloc[2] == 0.005  # a reset day counts its own points
    assert q.iloc[4] == q.dropna().mean() or np.isfinite(q.iloc[4])


def test_dividend_yield_handles_gaps_and_small_dips():
    idx = pd.bdate_range("2016-03-24", periods=8)
    pts = [90.0, 91.0, np.nan, 92.0, 91.9, 0.5, 1.5, 2.5]  # gap, a tiny dip, then the April reset
    q = r.dividend_yield(pd.DataFrame({"nifty": [100.0] * 8, "div": pts}, index=idx))
    assert q.iloc[2] == 0 and q.iloc[3] == pytest.approx(0.01)  # the gap's points land once
    assert q.iloc[4] == 0  # a small dip is not a reset
    assert q.iloc[5] == pytest.approx(0.005)  # the reset day counts its own points
    # day 0 has no previous value
    assert q.iloc[1:].sum() == pytest.approx((1 + 1 + 0.5 + 1 + 1) / 100)
