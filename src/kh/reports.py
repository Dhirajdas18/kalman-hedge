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


TRUE_DELTAS = (0.05, 0.5, 5.0)
NOISE = 1e-4  # synthetic residual variance: 1% a day


def rolling_beta(y: pd.Series, x: pd.Series, window: int) -> pd.Series:
    """OLS slope of y on x over the `window` days before each day (today excluded)."""
    cov = (y * x).rolling(window).mean() - y.rolling(window).mean() * x.rolling(window).mean()
    var = (x * x).rolling(window).mean() - x.rolling(window).mean() ** 2
    return (cov / var).shift(1)


def _book_and_nifty(end: str):
    from kh.book import momentum_book

    panel, idx = _inputs(end)
    b = momentum_book(panel, SIGNAL_START, end)
    ir = idx.pct_change(fill_method=None)
    days = b["ret"].index.intersection(ir.dropna().index)
    return b, b["ret"].loc[days], ir.loc[days]


def kalman_chart(synth: dict, lake: dict, out_dir: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.5]})
    names = list(synth["0.5"]["rmse"])
    a.barh(range(len(names)), [synth["0.5"]["rmse"][n] for n in names],
           color=[plots.SERIES[1] if "smoother" in n else plots.SERIES[0] for n in names])
    a.set_yticks(range(len(names)), names)
    a.invert_yaxis()
    a.set_xlabel("Error in beta (root mean square)")
    a.set_title("Made-up data, true δ = 0.5", loc="left")
    a.grid(axis="y", visible=False)
    x = pd.to_datetime(list(lake["path"]))
    names = ("Kalman (yesterday's)", "rolling 252 days", "smoother (uses the future)")
    for j, name in enumerate(names):
        b.plot(x, [v[j] for v in lake["path"].values()], lw=2 if j < 2 else 1.2,
               color=plots.SERIES[[0, 2, 1][j]], ls="-" if j < 2 else "--", label=name)
    b.set_ylabel("Book's beta to NIFTY")
    b.set_title("The book, 2014-2019", loc="left")
    b.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3)
    b.grid(axis="x", visible=False)
    fig.subplots_adjust(wspace=0.45)
    plots.save(fig, out_dir, "kalman")


def report_kalman(out_dir: Path, seeds: int = 50, n_days: int = 1500) -> dict:
    """The filter on made-up betas with a known drift (how well δ and β are recovered from
    `n_days`), then on the book against NIFTY, 2014-2019."""
    from kh.kalman import fit_delta, kfilter, smooth

    synth, out = {}, {}
    grid = np.logspace(-3, 2, 31)
    for td in TRUE_DELTAS:
        fits, err = [], {"Kalman, fitted δ": [], "Kalman, true δ": [], "rolling 252 days": [],
                         "rolling 60 days": [], "smoother (uses the future)": []}
        for s in range(seeds):
            rng = np.random.default_rng(1000 * s + int(td * 100))
            beta = 1.0 + np.cumsum(rng.normal(0, np.sqrt(td * NOISE), n_days))
            xr = rng.normal(0, 0.01, n_days)
            y = beta * xr + rng.normal(0, np.sqrt(NOISE), n_days)
            X = np.column_stack([np.ones(n_days), xr])
            d, _ = fit_delta(y, X, grid)
            fits.append(d)
            f = kfilter(y, X, d)
            keep = slice(252, None)
            ys, xs = pd.Series(y), pd.Series(xr)
            est = {"Kalman, fitted δ": f["pred"][:, 1],
                   "Kalman, true δ": kfilter(y, X, td)["pred"][:, 1],
                   "rolling 252 days": rolling_beta(ys, xs, 252).to_numpy(),
                   "rolling 60 days": rolling_beta(ys, xs, 60).to_numpy(),
                   "smoother (uses the future)": smooth(f, d)[:, 1]}
            for k, v in est.items():
                err[k].append(float(np.sqrt(np.nanmean((v[keep] - beta[keep]) ** 2))))
        synth[str(td)] = {"fit_median": float(np.median(fits)),
                          "fit_p10": float(np.percentile(fits, 10)),
                          "fit_p90": float(np.percentile(fits, 90)),
                          "rmse": {k: float(np.mean(v)) for k, v in err.items()}}
        sy = synth[str(td)]
        out[f"made-up, true δ = {td:g} ({n_days} days): fitted δ median (10-90%)"] = (
            f"{sy['fit_median']:.3g} ({sy['fit_p10']:.3g}-{sy['fit_p90']:.3g})")
        out[f"made-up, true δ = {td:g}: beta error (RMS)"] = ", ".join(
            f"{k} {v:.3f}" for k, v in sy["rmse"].items())
    _, book, ir = _book_and_nifty(PICK_END)
    X = np.column_stack([np.ones(len(book)), ir["nifty"].to_numpy()])
    y = book.to_numpy()
    wide = np.logspace(-3, 3, 37)  # the daily fit runs to the edge of the narrower grid
    d, ll = fit_delta(y, X, wide)
    grid = wide
    nl = ir["nifty"].shift(1).fillna(0).to_numpy()
    d_lag = fit_delta(y, np.column_stack([X, nl]), wide)[0]
    wk = (1 + pd.DataFrame({"b": book, "n": ir["nifty"]})).resample("W-FRI").prod() - 1
    d_week = fit_delta(wk["b"].to_numpy(), np.column_stack([np.ones(len(wk)), wk["n"]]), wide)[0]
    r63 = rolling_beta(book, ir["nifty"], 63)
    from kh.kalman import loglik

    f = kfilter(y, X, d)
    r_hat = loglik(y, X, d)[1]
    kb, sb = f["pred"][:, 1], smooth(f, d)[:, 1]
    rb = rolling_beta(book, ir["nifty"], 252).to_numpy()
    half = float(ll.max() - 2)  # likelihood within 2 log points of the best
    near = grid[ll >= half]
    lake = {"delta": d, "R": r_hat, "drift_sd": float(np.sqrt(d * r_hat)),
            "edge": bool(d >= wide[-1]), "delta_lag": d_lag, "delta_week": d_week,
            "weeks": len(wk), "lag_corr": float(book.corr(ir["nifty"].shift(1))),
            "r63": [float(r63.min()), float(r63.max())],
            "near": [float(near.min()), float(near.max())],
            "range": [float(np.nanmin(kb[60:])), float(np.nanmax(kb[60:]))],
            "path": {str(t.date()): [float(a), float(c), float(e)] for t, a, c, e in
                     list(zip(book.index, kb, rb, sb, strict=True))[252::5]}}
    out["book vs NIFTY 2014-2019: fitted δ; δ within 2 log-likelihood points; beta drift a day"] = (
        f"{d:.3g}; {lake['near'][0]:.3g}-{lake['near'][1]:.3g}; {lake['drift_sd']:.4f}")
    out["book vs NIFTY: δ with yesterday's NIFTY added; δ on weekly returns (weeks)"] = (
        f"{d_lag:.3g}; {d_week:.3g} ({len(wk)})")
    out["book vs yesterday's NIFTY: correlation; rolling 63-day beta min to max"] = (
        f"{lake['lag_corr']:.3f}; {lake['r63'][0]:.2f} to {lake['r63'][1]:.2f}")
    out["book's Kalman beta (yesterday's), after 60 days: min to max"] = (
        f"{lake['range'][0]:.2f} to {lake['range'][1]:.2f}")
    kalman_chart(synth, lake, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "kalman.json").write_text(json.dumps({"synthetic": synth, "lake": lake}, indent=1))
    return out


REPORTS = {"book": report_book, "kalman": report_kalman}
