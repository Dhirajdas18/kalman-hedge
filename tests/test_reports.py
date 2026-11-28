import json

import numpy as np
import pandas as pd

import kh.reports as r


def fake():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2013-01-01", "2014-12-31")
    mkt = rng.normal(0.0004, 0.01, len(idx))
    rows = []
    for j in range(25):
        px = 100 * np.cumprod(1 + mkt * (0.8 + j / 50) + rng.normal(0, 0.01, len(idx)))
        rows += [{"date": d, "symbol": f"S{j}", "adj_close": px[i], "in_uni": True}
                 for i, d in enumerate(idx)]
    idx_df = pd.DataFrame({"nifty": 100 * np.cumprod(1 + mkt),
                           "bank": 100 * np.cumprod(1 + mkt * 1.2)}, index=idx)
    return pd.DataFrame(rows), idx_df


def test_report_book_runs(tmp_path, monkeypatch):
    p, i = fake()
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(r, "_inputs", lambda end: (p, i))
    out = r.report_book(tmp_path)
    d = json.loads((tmp_path / "book.json").read_text())
    assert 0.5 < d["book"]["beta"] < 2 and out
    assert (tmp_path / "book.png").exists()
