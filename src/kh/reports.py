"""`kh report <topic>`: each topic's numbers and charts. Every README figure is printed here."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from kh import plots
from kh.data import PICK_END

DATA = Path("docs/data")
SIGNAL_START = "2014-01-01"


def _inputs(end: str):
    from kh.book import load
    from kh.indices import index_closes

    return load(end), index_closes(end=end)


def profile(r: pd.Series, mkt: pd.Series | None = None) -> dict:
    """Return a year (compounded, calendar), volatility a year, worst calendar month; beta and
    correlation to `mkt` when given."""
    years = (r.index[-1] - r.index[0]).days / 365.25
    per_year = len(r) / years
    out = {"annual": float((1 + r).prod() ** (1 / years) - 1),
           "vol": float(r.std() * np.sqrt(per_year)),
           "worst_month": float((1 + r).groupby(r.index.to_period("M")).prod().min() - 1)}
    if mkt is not None:
        m = mkt.reindex(r.index)
        out["beta"] = float(np.cov(r, m, ddof=1)[0, 1] / m.var())
        out["corr"] = float(r.corr(m))
    return out


def book_chart(book: pd.Series, nifty: pd.Series, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 4.4))
    for j, (name, r) in enumerate((("momentum book (top 20)", book), ("NIFTY 50", nifty))):
        c = (1 + r).cumprod()
        ax.plot(c.index, c.to_numpy(), color=plots.SERIES[j], lw=2)
        plots.label_line_end(ax, c.index[-1], c.iloc[-1], name, plots.SERIES[j])
    ax.set_ylabel("Growth of ₹1")
    ax.set_title("The book to hedge, 2014-2019: it moves with NIFTY, more steeply", loc="left")
    years = range(book.index[0].year, book.index[-1].year + 2)
    ticks = pd.to_datetime([f"{y}-01-01" for y in years])
    ax.set_xticks(ticks, [str(t.year) for t in ticks])
    ax.set_xlim(right=ax.get_xlim()[1] + 400)  # room for the line labels
    ax.grid(axis="x", visible=False)
    plots.save(fig, out_dir, "book")


def report_book(out_dir: Path) -> dict:
    """The unhedged momentum book against NIFTY 50, 2014-2019."""
    from kh.book import momentum_book

    panel, idx = _inputs(PICK_END)
    b = momentum_book(panel, SIGNAL_START, PICK_END)
    ir = idx.pct_change(fill_method=None)
    days = b["ret"].index.intersection(ir.dropna().index)
    book, nifty, bank = b["ret"].loc[days], ir["nifty"].loc[days], ir["bank"].loc[days]
    held = list(b["holdings"].values())
    changes = [len(set(b) - set(a)) for a, b in zip(held, held[1:], strict=False)]
    res = {"book": profile(book, nifty), "nifty": profile(nifty), "days": len(days),
           "first": str(days[0].date()), "last": str(days[-1].date()),
           "changes": float(np.mean(changes)), "nifty_bank_corr": float(nifty.corr(bank))}
    bk, nf = res["book"], res["nifty"]

    def three(p):
        return f"{100 * p['annual']:+.1f}%, {100 * p['vol']:.1f}%, {100 * p['worst_month']:.1f}%"

    out = {"days": f"{len(days)}, {res['first']} to {res['last']}",
           "book: a year, volatility, worst month": three(bk),
           "NIFTY 50: a year, volatility, worst month": three(nf),
           "book vs NIFTY: beta, correlation": f"{bk['beta']:.2f}, {bk['corr']:.3f}",
           "names changed a month (of 20)": f"{res['changes']:.1f}",
           "NIFTY vs Bank NIFTY daily correlation": f"{res['nifty_bank_corr']:.3f}"}
    book_chart(book, nifty, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    res["cum"] = {str(d.date()): [float(a), float(c)] for d, a, c in
                  zip(days, (1 + book).cumprod(), (1 + nifty).cumprod(), strict=True)}
    (DATA / "book.json").write_text(json.dumps(res, indent=1))
    return out


REPORTS = {"book": report_book}
