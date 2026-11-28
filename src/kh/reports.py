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
    ir["q"] = dividend_yield(idx)
    days = b["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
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
    ir["q"] = dividend_yield(idx)
    days = b["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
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
    out["book's Kalman beta (yesterday's), from its 60th day (2014-2019): min to max"] = (
        f"{lake['range'][0]:.2f} to {lake['range'][1]:.2f}")
    kalman_chart(synth, lake, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "kalman.json").write_text(json.dumps({"synthetic": synth, "lake": lake}, indent=1))
    return out


SCORE_START = "2015-01-01"  # 2014 is the warm-up for 252-day ratios
RF = 0.065
REFERENCE = "Blume, monthly"


def _stock_returns(panel: pd.DataFrame, holdings: dict) -> pd.DataFrame:
    held = sorted({s for v in holdings.values() for s in v})
    px = panel[panel["symbol"].isin(held)].pivot(index="date", columns="symbol", values="adj_close")
    return px.astype(float).pct_change(fill_method=None)


def hedge_ratios(panel, b, book, ir, deltas: dict | None = None) -> tuple[dict, dict]:
    """Every method's ratio series on the book's days, and the δ values used (fitted on these
    days unless `deltas` is given — the later windows reuse the pick-zone values)."""
    from kh import ratios as R
    from kh.kalman import fit_delta, loglik

    x = ir["nifty"]
    grid = np.logspace(-3, 3, 37)
    X = np.column_stack([np.ones(len(x)), x.to_numpy()])
    if deltas is None:
        d_day = fit_delta(book.to_numpy(), X, grid)[0]
        d_lag = fit_delta(book.to_numpy(), np.column_stack([X, x.shift(1).fillna(0)]), grid)[0]
        wk = (1 + pd.DataFrame({"b": book, "n": x})).resample("W-FRI").prod() - 1
        Xw = np.column_stack([np.ones(len(wk)), wk["n"]])
        d_wk = fit_delta(wk["b"].to_numpy(), Xw, grid)[0]
        r_wk = loglik(wk["b"].to_numpy(), Xw, d_wk)[1]
        r_day = loglik(book.to_numpy(), X, d_wk / 5)[1]
        d_wd = R.weekly_to_daily(d_wk, r_wk, r_day)
        stocks = _stock_returns(panel, b["holdings"]).reindex(x.index)
        pooled = []
        for d in np.logspace(-2, 2, 13):
            tot = 0.0
            for c in stocks.columns:
                s = stocks[c].to_numpy()
                if np.isfinite(s).sum() > 120:
                    tot += loglik(s, X, d)[0]
            pooled.append((tot, d))
        d_hold = max(pooled)[1]
        deltas = {"day": d_day, "lag": d_lag, "week": d_wd, "hold": d_hold}
    stocks = _stock_returns(panel, b["holdings"]).reindex(x.index)
    h = {"none": R.fixed(x, 0.0), "fixed 1.0": R.fixed(x, 1.0),
         "rolling 252 days": R.rolling(book, x, 252), "rolling 60 days": R.rolling(book, x, 60),
         "EWMA (63-day half-life)": R.ewma(book, x, 63), "Blume, daily": R.blume(book, x),
         REFERENCE: R.blume(book, x, monthly=True),
         "Kalman, daily δ": R.kalman(book, x, deltas["day"]),
         "Kalman, with yesterday's NIFTY": R.kalman(book, x, deltas["lag"], lag=True),
         "Kalman, weekly δ": R.kalman(book, x, deltas["week"]),
         "Kalman, per stock": R.holdings_kalman(stocks, x, b["holdings"], deltas["hold"])}
    return h, deltas


def dividend_yield(idx: pd.DataFrame) -> pd.Series:
    """NIFTY's daily dividend yield from its dividend-points index (points paid so far this year,
    reset each April): the day's new points over yesterday's level. Points are carried across
    missing days, so a gap's dividends land once; only a fall below half the previous value counts
    as the yearly reset. Days before the series starts (April 2015) get the average daily yield."""
    pts = idx["div"]
    start = pts.first_valid_index()
    p = pts.ffill()
    step = p.diff()
    reset = p < 0.5 * p.shift(1)
    step = step.where(~reset, p).clip(lower=0)
    q = step / idx["nifty"].shift(1)
    q = q.where(q.index > start)
    return q.fillna(q.mean()).where(q.index > start, q.mean()).fillna(0.0)


def hedged_returns(book: pd.Series, nifty: pd.Series, h: pd.Series,
                   q: pd.Series | None = None) -> pd.Series:
    """book − h·(NIFTY + dividend − cash): a future tracks the index plus its dividends minus the
    cash rate, so a short gives up the dividends and earns the cash rate."""
    dt = book.index.to_series().diff().dt.days.fillna(1) / 365.25
    q = 0.0 if q is None else q.reindex(book.index).fillna(0)
    return book - h * (nifty + q - RF * dt)


def ratios_chart(res: dict, paths: dict, out_dir: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 5.2), gridspec_kw={"width_ratios": [1.1, 1]})
    names = [n for n in res if n != "none"]
    eff = [100 * res[n]["effectiveness"] for n in names]
    def colour(n):
        if n == REFERENCE:
            return plots.SERIES[1]
        return plots.SERIES[0] if n.startswith("Kalman") else plots.MUTED

    # dots, not bars: the axis doesn't start at zero, and bar lengths would exaggerate the gaps
    a.scatter(eff, range(len(names)), s=60, color=[colour(n) for n in names], zorder=3)
    a.set_yticks(range(len(names)), names, fontsize=9)
    a.invert_yaxis()
    a.set_xlim(min(eff) - 1, max(eff) + 1)
    a.set_xlabel("Share of the book's daily variance removed (%)")
    a.set_title("Hedge effectiveness, 2015-2019", loc="left")
    for j, n in enumerate(("Kalman, daily δ", REFERENCE, "Kalman, weekly δ")):
        p = paths[n].loc[SCORE_START:]
        b.plot(p.index, p.to_numpy(), lw=1.6 if j else 1.0, color=plots.SERIES[j], label=n)
    b.set_ylabel("Hedge ratio (₹ of NIFTY short per ₹ of book)")
    b.set_title("Three of the ratios", loc="left")
    b.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3)
    b.grid(axis="x", visible=False)
    fig.subplots_adjust(wspace=0.55)
    plots.save(fig, out_dir, "ratios")


def report_ratios(out_dir: Path) -> dict:
    """Every hedge ratio on 2015-2019 before costs: share of variance removed, beta left, worst
    month, how much the ratio moves a day, and a paired test against Blume monthly."""
    from kh import ratios as R

    panel, idx = _inputs(PICK_END)
    from kh.book import momentum_book

    b = momentum_book(panel, SIGNAL_START, PICK_END)
    ir = idx.pct_change(fill_method=None)
    ir["q"] = dividend_yield(idx)
    days = b["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
    book, ir = b["ret"].loc[days], ir.loc[days]
    h, deltas = hedge_ratios(panel, b, book, ir)
    ready = pd.concat(h, axis=1).notna().all(axis=1).to_numpy()
    score = (book.index >= pd.Timestamp(SCORE_START)) & ready  # every method on the same days
    base_var = float(book[score].var())
    hedged = {n: hedged_returns(book, ir["nifty"], v, ir["q"])[score] for n, v in h.items()}
    res, out = {}, {"δ used (daily, with lag, weekly converted to daily, per stock)": ", ".join(
        f"{v:.3g}" for v in deltas.values()), "days scored": int(score.sum())}
    for n, e in hedged.items():
        hv = h[n][score]
        nif = ir["nifty"][score]
        dm = R.dm_test(e, hedged[REFERENCE]) if n != REFERENCE else (0.0, 1.0)
        res[n] = {"effectiveness": 1 - float(e.var()) / base_var,
                  "beta_left": float(np.cov(e, nif, ddof=1)[0, 1] / nif.var()),
                  "worst_month": float((1 + e).groupby(e.index.to_period("M")).prod().min() - 1),
                  "mean_ratio": float(hv.mean()), "ratio_move": float(hv.diff().abs().mean()),
                  "dm_t": dm[0], "dm_p": dm[1]}
        rr = res[n]
        out[f"{n}: variance removed; beta left; worst month; average ratio, daily change; DM t vs "
            f"{REFERENCE} (p)"] = (
            f"{100 * rr['effectiveness']:.1f}%; {rr['beta_left']:+.3f}; "
            f"{100 * rr['worst_month']:.1f}%; {rr['mean_ratio']:.2f}, {rr['ratio_move']:.3f}; "
            f"{rr['dm_t']:+.2f} ({rr['dm_p']:.3f})")
    ratios_chart(res, h, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "ratios.json").write_text(json.dumps({"methods": res, "deltas": deltas,
                                                  "days": int(score.sum())}, indent=1))
    return out


def _two_hedged(book, ir, H: pd.DataFrame) -> pd.Series:
    dt = book.index.to_series().diff().dt.days.fillna(1) / 365.25
    # Bank NIFTY's dividends aren't in the lake: its leg carries the cash rate only
    return (book - H["nifty"] * (ir["nifty"] + ir["q"] - RF * dt)
            - H["bank"] * (ir["bank"] - RF * dt))


def two_chart(res: dict, bank: dict, out_dir: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.1, 1]})
    names = list(res)
    eff = [100 * res[n]["effectiveness"] for n in names]
    a.scatter(eff, range(len(names)), s=60, zorder=3,
              color=[plots.SERIES[0] if "two" in n else plots.SERIES[1] for n in names])
    a.set_yticks(range(len(names)), names, fontsize=9)
    a.invert_yaxis()
    a.set_xlim(min(eff) - 1, max(eff) + 1)
    a.set_xlabel("Share of the book's daily variance removed (%)")
    a.set_title("One hedge (orange) vs two (blue), 2015-2019", loc="left")
    x = pd.to_datetime(list(bank))
    b.plot(x, list(bank.values()), color=plots.SERIES[0], lw=1.6)
    b.axhline(0, color=plots.TEXT, lw=1)
    b.set_ylabel("Bank NIFTY ratio (rolling 252 days)")
    b.set_title("The second hedge's size", loc="left")
    b.grid(axis="x", visible=False)
    fig.subplots_adjust(wspace=0.6)
    plots.save(fig, out_dir, "two")


def report_two(out_dir: Path) -> dict:
    """NIFTY plus Bank NIFTY as hedges (rolling, EWMA, Kalman two-factor) against one-hedge Blume,
    2015-2019, before costs."""
    from kh import ratios as R
    from kh.book import momentum_book
    from kh.kalman import fit_delta, loglik

    panel, idx = _inputs(PICK_END)
    b = momentum_book(panel, SIGNAL_START, PICK_END)
    ir = idx.pct_change(fill_method=None)
    ir["q"] = dividend_yield(idx)
    days = b["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
    book, ir = b["ret"].loc[days], ir.loc[days]
    X = ir[["nifty", "bank"]]
    grid = np.logspace(-3, 3, 37)
    Xa = np.column_stack([np.ones(len(X)), X.to_numpy()])
    d_day = fit_delta(book.to_numpy(), Xa, grid)[0]
    wk = (1 + pd.concat([book.rename("b"), X], axis=1)).resample("W-FRI").prod() - 1
    Xw = np.column_stack([np.ones(len(wk)), wk[["nifty", "bank"]].to_numpy()])
    d_wk = fit_delta(wk["b"].to_numpy(), Xw, grid)[0]
    d_wd = R.weekly_to_daily(d_wk, loglik(wk["b"].to_numpy(), Xw, d_wk)[1],
                             loglik(book.to_numpy(), Xa, d_wk / 5)[1])
    two = {"rolling 252 days, two hedges": R.rolling_multi(book, X, 252),
           "EWMA (63-day), two hedges": R.ewma_multi(book, X, 63),
           "Kalman, two hedges": R.kalman_multi(book, X, d_day),
           "Kalman weekly δ, two hedges": R.kalman_multi(book, X, d_wd)}
    one = {REFERENCE: R.blume(book, ir["nifty"], monthly=True),
           "Blume, daily": R.blume(book, ir["nifty"])}
    hedged = {n: _two_hedged(book, ir, H) for n, H in two.items()}
    hedged |= {n: hedged_returns(book, ir["nifty"], h, ir["q"]) for n, h in one.items()}
    ready = pd.concat(hedged, axis=1).notna().all(axis=1).to_numpy()
    score = (book.index >= pd.Timestamp(SCORE_START)) & ready
    base = float(book[score].var())
    res, out = {}, {"δ, two hedges (daily; weekly converted to daily)": f"{d_day:.3g}; {d_wd:.3g}"}
    for n, e in hedged.items():
        e = e[score]
        t, p = R.dm_test(e, hedged[REFERENCE][score]) if n != REFERENCE else (0.0, 1.0)
        res[n] = {"effectiveness": 1 - float(e.var()) / base, "dm_t": t, "dm_p": p}
        out[f"{n}: variance removed; DM t vs {REFERENCE} (p)"] = (
            f"{100 * res[n]['effectiveness']:.1f}%; {t:+.2f} ({p:.3f})")
    rb = two["rolling 252 days, two hedges"]["bank"][score]
    out["two-hedge rolling Bank NIFTY ratio: average; days below 0; NIFTY ratio average"] = (
        f"{rb.mean():.2f}; {100 * (rb < 0).mean():.0f}%; "
        f"{two['rolling 252 days, two hedges']['nifty'][score].mean():.2f}")
    bank = {str(t.date()): float(v) for t, v in rb.iloc[::5].items()}
    two_chart(res, bank, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    res_all = {"methods": res, "bank": bank, "days": int(score.sum()),
               "bank_mean": float(rb.mean()), "bank_negative": float((rb < 0).mean())}
    (DATA / "two.json").write_text(json.dumps(res_all, indent=1))
    return out


CAPITAL = 1e7  # ₹1 crore book
BAND = 0.05  # re-hedge when the target moves more than 5% of the book
LOT_UNITS = 75  # NIFTY units per lot (NSE 2015-2021; other years not confirmed)
CAPITALS = {"₹1 crore": 1e7, "₹5 crore": 5e7, "₹25 crore": 2.5e8}
FOCUS = (REFERENCE, "Blume, daily", "Kalman, daily δ", "Kalman, per stock")


def _roll_days(end: str) -> set:
    """Expiry days: the last day of each near-month contract (the day before the most common
    near-month expiry in the lake changes)."""
    from kh.data import read_panel

    p = read_panel(["date", "fut_near_expiry"], end=end).dropna()
    e = p.groupby("date")["fut_near_expiry"].agg(lambda s: s.mode().iloc[0])
    v = e.to_numpy()
    return set(e.index[:-1][v[:-1] != v[1:]])


def _setup(end: str):
    """Book, index returns and closes, every ratio, and the scoring mask (2015 on, all ready)."""
    from kh.book import momentum_book

    panel, idx = _inputs(end)
    b = momentum_book(panel, SIGNAL_START, end)
    ir = idx.pct_change(fill_method=None)
    ir["q"] = dividend_yield(idx)
    days = b["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
    book, ir, level = b["ret"].loc[days], ir.loc[days], idx["nifty"].loc[days]
    h, deltas = hedge_ratios(panel, b, book, ir)
    ready = pd.concat(h, axis=1).notna().all(axis=1).to_numpy()
    score = (book.index >= pd.Timestamp(SCORE_START)) & ready
    return book, ir, level, h, deltas, score


def _after_costs(h, book, ir, score, rolls, **kw) -> dict:
    from kh.implement import implement

    out = {}
    base = float(book[score].var())
    years = (book.index[score][-1] - book.index[score][0]).days / 365.25
    for n, ratio in h.items():
        x = implement(ratio.shift(-1), book, ir["nifty"], kw.get("capital", CAPITAL),
                      kw.get("band", BAND), kw.get("slippage", 0.0001), rolls,
                      kw.get("lot_units"), kw.get("level"), ir["q"])
        x = x[score]
        yrs = (x.index[-1] - x.index[0]).days / 365.25
        out[n] = {"net": x["net"], "effectiveness": 1 - float(x["net"].var()) / base,
                  "annual": float((1 + x["net"]).prod() ** (1 / yrs) - 1),
                  "worst_month": float((1 + x["net"]).groupby(x.index.to_period("M")).prod().min()
                                       - 1),
                  "cost": float(x["costs"].sum() / kw.get("capital", CAPITAL) / years),
                  "trades": float(x["trades"].sum() / years),
                  "unhedged_days": float((x["held"] == 0).mean())}
    return out


def costs_chart(main: dict, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 4.8))
    names = [n for n in main if n != "none"]
    for n in names:
        m = main[n]
        c = plots.SERIES[1] if n == REFERENCE else (plots.SERIES[0] if n.startswith("Kalman")
                                                     else plots.MUTED)
        ax.scatter(100 * m["cost"], 100 * m["effectiveness"], s=60, color=c, zorder=3)
        below = n == REFERENCE  # sits next to Blume daily; its label goes underneath
        ax.annotate(n, (100 * m["cost"], 100 * m["effectiveness"]), xytext=(6, -10 if below else 2),
                    textcoords="offset points", fontsize=8, color=plots.TEXT)
    ax.set_xlabel("Hedging cost a year, % of the book (₹1 crore, 5% band, 0.01% slippage)")
    ax.set_ylabel("Variance removed after costs (%)")
    ax.set_title("After costs: what each hedge ratio removes and what it pays, 2015-2019",
                 loc="left")
    plots.save(fig, out_dir, "costs")


def report_costs(out_dir: Path) -> dict:
    """Each ratio as a NIFTY futures position on a ₹1 crore book, 2015-2019: re-hedging band,
    monthly rolls, Zerodha costs (STT by date), slippage; band, slippage and whole-lot grids."""
    from kh import ratios as R

    book, ir, level, h, deltas, score = _setup(PICK_END)
    rolls = _roll_days(PICK_END)
    main = _after_costs(h, book, ir, score, rolls)
    out = {"expiry days (rolls)": len([d for d in rolls if d >= pd.Timestamp(SCORE_START)])}
    ref = main[REFERENCE]["net"]
    for n, m in main.items():
        t, p = R.dm_test(m["net"], ref) if n != REFERENCE else (0.0, 1.0)
        m["dm_t"], m["dm_p"] = t, p
        out[f"{n}: variance removed after costs; cost a year; orders a year (rolls included); "
            f"DM t vs {REFERENCE} (p)"] = (
            f"{100 * m['effectiveness']:.1f}%; {100 * m['cost']:.2f}%; "
            f"{m['trades']:.0f}; {t:+.2f} ({p:.3f})")
    focus = {n: h[n] for n in FOCUS}
    grids = {}
    settings = (("band 0", {"band": 0.0}), ("band 0.10", {"band": 0.10}),
                ("slippage 0.02%", {"slippage": 0.0002}), ("slippage 0.05%", {"slippage": 0.0005}))
    for label, kw in settings:
        g = _after_costs(focus, book, ir, score, rolls, **kw)
        grids[label] = {n: {"effectiveness": v["effectiveness"], "cost": v["cost"]}
                        for n, v in g.items()}
        out[f"{label}: variance removed / cost a year"] = "; ".join(
            f"{n} {100 * v['effectiveness']:.1f}% / {100 * v['cost']:.2f}%" for n, v in g.items())
    lots = {}
    for label, cap in CAPITALS.items():
        g = _after_costs({n: h[n] for n in (REFERENCE, "Kalman, daily δ")}, book, ir, score, rolls,
                         capital=cap, lot_units=LOT_UNITS, level=level)
        lots[label] = {n: {"effectiveness": v["effectiveness"], "cost": v["cost"],
                           "unhedged_days": v["unhedged_days"]} for n, v in g.items()}
        out[f"whole lots of 75, {label}: variance removed / cost a year"] = "; ".join(
            f"{n} {100 * v['effectiveness']:.1f}% / {100 * v['cost']:.2f}%" for n, v in g.items())
    costs_chart(main, out_dir)
    DATA.mkdir(parents=True, exist_ok=True)
    keep = {n: {k: v for k, v in m.items() if k != "net"} for n, m in main.items()}
    (DATA / "costs.json").write_text(json.dumps({"main": keep, "grids": grids, "lots": lots,
                                                 "deltas": deltas}, indent=1))
    return out


CHECK = Path(__file__).resolve().parents[2] / "runs" / "check.json"
WINDOWS = {"2020-2022": ("2020-01-01", "2022-12-31"),
           "2023 - Nov 2025": ("2023-01-01", "2025-11-26")}
WINNER = "Kalman, per stock"  # best Kalman after costs on 2015-2019 (pre-registered)


def _pick_deltas() -> dict:
    return json.loads((DATA / "costs.json").read_text())["deltas"]


def _window(a: str, b: str, deltas: dict) -> dict:
    """Every ratio on [a, b] after costs, δ fixed from 2014-2019; the book and ratios start two
    years earlier for history, scored only inside the window."""
    from kh import ratios as R
    from kh.book import momentum_book

    panel, idx = _inputs(b)
    start = str((pd.Timestamp(a) - pd.DateOffset(years=2)).date())
    bk = momentum_book(panel, start, b)
    ir = idx.pct_change(fill_method=None)
    ir["q"] = dividend_yield(idx)
    days = bk["ret"].index.intersection(ir[["nifty", "bank"]].dropna().index)
    book, ir = bk["ret"].loc[days], ir.loc[days]
    h, _ = hedge_ratios(panel, bk, book, ir, deltas=deltas)
    ready = pd.concat(h, axis=1).notna().all(axis=1).to_numpy()
    score = (book.index >= pd.Timestamp(a)) & ready
    res = _after_costs(h, book, ir, score, _roll_days(b))
    ref = res[REFERENCE]["net"]
    out = {"days": int(score.sum())}
    for n, m in res.items():
        t, p = R.dm_test(m["net"], ref) if n != REFERENCE else (0.0, 1.0)
        out[n] = {"effectiveness": m["effectiveness"], "cost": m["cost"], "trades": m["trades"],
                  "dm_t": t, "dm_p": p}
    return out


def run_checks() -> dict:
    """Once only: every ratio after costs in both later windows, into runs/check.json."""
    if CHECK.exists():
        raise FileExistsError(f"{CHECK} exists: the later windows are read once")
    deltas = _pick_deltas()
    res = {label: _window(a, b, deltas) for label, (a, b) in WINDOWS.items()}
    CHECK.parent.mkdir(exist_ok=True)
    CHECK.write_text(json.dumps(res, indent=1))
    return {k: f"{v.get('days', '?')} days" for k, v in res.items()}


def checks_chart(main: dict, chk: dict, out_dir: Path) -> None:
    periods = ["2015-2019", *chk]
    names = [n for n in ("fixed 1.0", REFERENCE, "Kalman, daily δ", WINNER)
             if n in main and all(n in chk[p] for p in chk)]
    vals = {n: [main[n]["effectiveness"], *[chk[p][n]["effectiveness"] for p in chk]]
            for n in names}
    fig, ax = plt.subplots(figsize=(12, 4.4))
    x = np.arange(len(periods))
    for j, n in enumerate(names):
        ax.scatter(x + (j - 1.5) * 0.12, [100 * v for v in vals[n]], s=60, zorder=3,
                   color=plots.SERIES[j], label=n)
    ax.set_xticks(x, periods)
    ax.set_ylabel("Variance removed after costs (%)")
    ax.set_title("Per-stock Kalman edges Blume in every period; how much is hedgeable varies most",
                 loc="left")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4)
    ax.grid(axis="x", visible=False)
    plots.save(fig, out_dir, "checks")


def report_checks(out_dir: Path) -> dict:
    """The pre-registered test: the Kalman winner against Blume monthly, 2015-2019 and later."""
    main = json.loads((DATA / "costs.json").read_text())["main"]
    w, ref = main[WINNER], main[REFERENCE]
    passed_pick = w["dm_t"] < 0 and w["dm_p"] < 0.05
    out = {f"2015-2019: {WINNER} vs {REFERENCE} after costs, variance removed; t (p); significant":
           f"{100 * w['effectiveness']:.1f}% vs {100 * ref['effectiveness']:.1f}%; "
           f"{w['dm_t']:+.2f} ({w['dm_p']:.3f}); {'yes' if passed_pick else 'no'}"}
    res = {"pick": {"winner": w, "reference": ref, "passed": passed_pick}}
    held = []
    if CHECK.exists():
        chk = json.loads(CHECK.read_text())
        for label, c in chk.items():
            cw, cr = c[WINNER], c[REFERENCE]
            lower = cw["effectiveness"] > cr["effectiveness"]
            held.append(lower)
            out[f"{label} ({c['days']} days): {WINNER} vs {REFERENCE}, variance removed; t (p)"] = (
                f"{100 * cw['effectiveness']:.1f}% vs {100 * cr['effectiveness']:.1f}%; "
                f"{cw['dm_t']:+.2f} ({cw['dm_p']:.3f})")
            best = max((n for n in c if n not in ("days", "none")),
                       key=lambda n: c[n]["effectiveness"])
            out[f"{label}: Kalman daily δ variance removed"] = (
                f"{100 * c['Kalman, daily δ']['effectiveness']:.1f}%")
            out[f"{label}: best ratio after costs; Blume monthly cost a year"] = (
                f"{best} {100 * c[best]['effectiveness']:.1f}%; {100 * cr['cost']:.2f}%")
        res["checks"] = chk
    if CHECK.exists():
        checks_chart(main, json.loads(CHECK.read_text()), out_dir)
    verdict = passed_pick and len(held) == 2 and all(held)
    out["pre-registered rule: Kalman beats Blume"] = "pass" if verdict else "fail"
    res["verdict"] = verdict
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "checks.json").write_text(json.dumps(res, indent=1))
    return out


VERDICT = ("none", "fixed 1.0", REFERENCE, WINNER, "Kalman, daily δ")


def verdict_chart(main: dict, out_dir: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.2))
    names = [n for n in VERDICT if n in main]
    labels = ["no hedge" if n == "none" else n for n in names]
    y = np.arange(len(names))
    for ax, key, title in ((a, "annual", "Return a year after costs"),
                           (b, "worst_month", "Worst month after costs")):
        ax.barh(y, [100 * main[n][key] for n in names], color=[plots.MUTED if n == "none" else
                                                               plots.SERIES[0] for n in names])
        ax.axvline(0, color=plots.TEXT, lw=1)
        ax.set_yticks(y, labels if ax is a else [])
        ax.invert_yaxis()
        ax.set_xlabel("% of the book")
        ax.set_title(title, loc="left")
        ax.grid(axis="y", visible=False)
    fig.suptitle("Hedging the book with NIFTY, 2015-2019: half the worst month, about 2 points "
                 "a year less",
                 x=0.01, ha="left", fontweight="bold")
    fig.subplots_adjust(wspace=0.08, left=0.2, top=0.82)
    plots.save(fig, out_dir, "verdict")


def report_verdict(out_dir: Path) -> dict:
    """What to use: the saved results side by side (nothing recomputed)."""
    book = json.loads((DATA / "book.json").read_text())
    kal = json.loads((DATA / "kalman.json").read_text())["lake"]
    main = json.loads((DATA / "costs.json").read_text())["main"]
    two = json.loads((DATA / "two.json").read_text())
    chk = json.loads((DATA / "checks.json").read_text())
    out = {"book vs NIFTY 2014-2019: beta; correlation": (
        f"{book['book']['beta']:.2f}; {book['book']['corr']:.3f}")}
    for n in VERDICT:
        m = main[n]
        out[f"2015-2019 after costs, {n}: a year; worst month; variance removed; cost a year"] = (
            f"{100 * m['annual']:+.1f}%; {100 * m['worst_month']:.1f}%; "
            f"{100 * m['effectiveness']:.1f}%; {100 * m['cost']:.2f}%")
    out["daily Kalman δ: daily / with yesterday's NIFTY / weekly"] = (
        f"{kal['delta']:.3g} / {kal['delta_lag']:.3g} / {kal['delta_week']:.3g}")
    out["two hedges: best variance removed; Bank NIFTY ratio below 0"] = (
        f"{100 * max(v['effectiveness'] for v in two['methods'].values()):.1f}%; "
        f"{100 * two['bank_negative']:.0f}% of days")
    for label, c in chk.get("checks", {}).items():
        out[f"{label}: variance removed, Blume monthly / Kalman per stock (p)"] = (
            f"{100 * c[REFERENCE]['effectiveness']:.1f}% / {100 * c[WINNER]['effectiveness']:.1f}% "
            f"({c[WINNER]['dm_p']:.3f})")
    out["pre-registered rule: Kalman beats Blume"] = "pass" if chk["verdict"] else "fail"
    verdict_chart(main, out_dir)
    return out


REPORTS = {"book": report_book, "kalman": report_kalman, "ratios": report_ratios,
           "two": report_two, "costs": report_costs, "check": lambda _: run_checks(),
           "checks": report_checks, "verdict": report_verdict}
