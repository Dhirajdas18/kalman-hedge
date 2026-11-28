# Kalman Hedge

[![CI](https://github.com/Dhirajdas18/kalman-hedge/actions/workflows/ci.yml/badge.svg)](https://github.com/Dhirajdas18/kalman-hedge/actions/workflows/ci.yml)
[![Dashboard](https://github.com/Dhirajdas18/kalman-hedge/actions/workflows/pages.yml/badge.svg)](https://dhirajdas18.github.io/kalman-hedge/)

Hedging a long momentum book of NSE stocks with NIFTY futures: does a Kalman filter's day-by-day hedge ratio
beat a fixed ratio, a rolling beta and the Blume beta once whole lots, rolls and costs are paid for? (Local NSE
bhavcopy and index archive, 2013 – Nov 2025; only derived results are committed.)

**Live hedge lab: [dhirajdas18.github.io/kalman-hedge](https://dhirajdas18.github.io/kalman-hedge/)**, see the
book being hedged and how each hedge ratio does.

## Features

- [x] The book to hedge and the index data it is hedged with
- [x] A Kalman filter from scratch, its noise settings fitted by maximum likelihood, tested on known answers
- [x] One hedge (NIFTY): Kalman against fixed, rolling, EWMA and Blume ratios
- [x] Two hedges: NIFTY plus Bank NIFTY
- [x] Whole lots, rolls and costs
- [x] Once-only checks on later years
- [x] What to use: Blume monthly on NIFTY futures

## Findings

### 1. The book to hedge moves with NIFTY at a beta of 1.20, with 1.7 times its volatility

<a href="docs/img/book.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/book.png"><img src="docs/img/book.gif" alt="Growth of one rupee in the top-20 momentum book and in NIFTY 50, February 2014 to December 2019" width="720"></picture></a>

The book is the one a momentum model would hold: at every month-end, the 20 stocks of that month's top 200
(by trading value) with the strongest 12-month momentum, skipping the last month, held in equal amounts until
the next month-end. NIFTY 50 and Bank NIFTY come from NSE's daily index closes. Everything here is before any
hedge or cost, on 1,440 trading days from February 2014 to December 2019.

- **The book earned more, with much bigger swings.** +16.2% a year at 23.2% volatility, against NIFTY's
  +12.4% at 13.4%; its worst month lost 16.9% (NIFTY's 7.6%).
- **About half of its daily swing is the market's.** Beta to NIFTY 1.20, correlation 0.691 (0.691² = 0.48 of
  the daily variance): a NIFTY hedge can remove at most about half of the swing.
- **The holdings turn over.** On average 6.1 of the 20 names change each month, so a beta measured on the
  book's own past mixes stocks it no longer holds.
- **Bank NIFTY is a close cousin.** Its daily correlation with NIFTY is 0.870, so a second hedge has little
  room to add.

### 2. The filter works on known answers; on the real book's daily returns it chases noise

<a href="docs/img/kalman.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/kalman.png"><img src="docs/img/kalman.gif" alt="Left: error in beta on made-up data for the Kalman filter, rolling betas and the smoother. Right: the book's beta to NIFTY 2015-2019 by the Kalman filter, a 252-day rolling beta and the smoother" width="720"></picture></a>

The model: the book's daily return is an intercept plus a beta times NIFTY's return plus noise, and the beta
drifts as a random walk. The filter, written from scratch, updates its estimate each day; a hedge may only use
yesterday's estimate. Its one setting, δ, is how fast the beta may drift compared with the noise, fitted by
maximum likelihood. First on made-up data (1,500 days, 50 seeds per true δ, beta drifting by a known amount),
then on the momentum book against NIFTY, 2014-2019. The smoother, which re-estimates every day using later
days too, is shown only as the look-ahead it is.

- **On made-up data the fit finds the truth, loosely.** True δ of 0.05, 0.5 and 5 came back as 0.039
  (10%-90%: 0.001-0.226), 0.464 (0.001-1) and 4.64 (1.47-10): six years barely pin the drift speed down.
- **There, the filter beats rolling betas.** Error in beta at true δ = 0.5: 0.079 for the filter with its own
  fitted δ, 0.084 for a 252-day rolling beta, 0.135 for a 60-day one; at δ = 5, 0.153 against 0.210 and 0.167.
- **The smoother looks better only because it peeks.** 0.061 at δ = 0.5, by using days that hadn't happened.
- **On the book's daily returns the fit says the beta moves about 0.08 a day.** δ = 68.1 (anything from 31.6 to 100 fits
  about as well), so yesterday's Kalman beta swings from 0.30 to 2.54 over 2014-2019, against 0.31 to 1.99 for
  a 63-day rolling beta.
- **Most of that drift goes away once timing and daily noise are taken out.** Adding yesterday's NIFTY return to the
  model (correlation with the book 0.110) cuts δ to 21.5; on weekly returns (309 weeks) δ falls to 0.001, the
  bottom of the grid: no measurable drift. A daily Kalman hedge would trade on noise; finding 3 tests what that
  costs.

### 3. Before costs every sensible ratio removes about half the swing; no Kalman version beats Blume

<a href="docs/img/ratios.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/ratios.png"><img src="docs/img/ratios.gif" alt="Left: share of the book's daily variance removed by each hedge ratio, 2015-2019, between 48.3% and 51.0%. Right: the daily Kalman ratio swinging far more than the monthly Blume and weekly Kalman ratios" width="720"></picture></a>

The book is hedged by shorting NIFTY futures (the index return plus its dividends minus the cash rate) in
proportion to each ratio,
always the ratio known at the previous close, on 1,183 days in 2015-2019 where every method has a value (2014
is warm-up). Ratios: fixed 1.0; rolling 252- and 60-day betas; an EWMA beta; the Blume beta (0.67 × the 252-day
beta + 0.33) updated daily and monthly, the monthly one being the reference plan; and four Kalman versions:
δ fitted on daily returns, with yesterday's NIFTY in the model, δ fitted on weekly returns, and one filter per
stock averaged over the holdings (shared δ fitted across all stocks ever held). Each is compared with Blume
monthly by a Diebold–Mariano test on squared hedged returns (Newey–West, 5 lags). No trading costs yet; the δ
values were fitted on 2014-2019 itself.

- **Every beta-based ratio removes about half the variance.** 49.7% to 51.0%, Blume monthly 50.2%; a fixed 1.0
  removes 48.3% and leaves a beta of 0.22, because the book's beta is about 1.2. Nothing can remove much more:
  NIFTY explains about half of the book's swing (finding 1).
- **No Kalman version beats Blume monthly.** The best, one filter per stock, removes 51.0% (t −1.27, p 0.205);
  the daily-δ Kalman 50.5% (t −0.28, p 0.781); the weekly-δ one 49.7%.
- **Updating Blume daily instead of monthly is the one significant gain, and it is small.** 50.5% against
  50.2% (t −2.51, p 0.012).
- **The daily Kalman ratio is restless.** It moves 0.050 a day on average, against 0.002 for Blume monthly
  and 0.001 for the weekly Kalman; finding 5 prices that turnover.

### 4. A second hedge, Bank NIFTY, adds nothing

<a href="docs/img/two.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/two.png"><img src="docs/img/two.gif" alt="Left: variance removed by two-hedge ratios (50.1% to 50.5%) and one-hedge Blume (50.2%, 50.5%). Right: the rolling Bank NIFTY ratio, mostly below zero from 2016 to 2019" width="720"></picture></a>

The same book hedged with NIFTY and Bank NIFTY together, each with its own ratio from a multiple regression:
rolling 252 days, EWMA (63-day half-life), and a two-factor Kalman filter with δ fitted on daily returns or on
weekly returns, all known at the previous close; 2015-2019, before costs, on days every method has a value,
each tested against the one-hedge Blume monthly. Bank NIFTY's dividends aren't in the archive, so its leg
carries the cash rate only.

- **Two hedges remove no more than one.** 50.1% to 50.5% of the daily variance, against 50.2% for Blume monthly
  on NIFTY alone; no difference is significant (t between −0.46 and +0.13).
- **The second "hedge" mostly points the wrong way.** The rolling Bank NIFTY ratio averaged −0.11 and was below
  zero on 71% of days, so it would usually have meant buying Bank NIFTY; the NIFTY ratio beside it averaged
  1.43.

### 5. After costs the hedge costs about 0.5-0.7% of the book a year; no Kalman version beats Blume

<a href="docs/img/costs.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/costs.png"><img src="docs/img/costs.gif" alt="Each hedge ratio's variance removed after costs (48.3% to 50.8%) against its cost a year (0.44% to 0.73% of the book), 2015-2019" width="720"></picture></a>

Each ratio becomes a NIFTY futures short on a ₹1 crore book, 2015-2019 (a future earns the index plus its
dividends, from NSE's NIFTY dividend-points index, minus the cash rate). The same trading rule for all: resize
only when the ratio moves more than 5% of the book, roll the whole position to the next month on each of the 60
expiry days, and pay Zerodha's futures charges (brokerage up to ₹20 an order, STT on sells at each date's rate,
stamp duty, exchange, SEBI and GST charges) plus 0.01% slippage each way. The position is held by value; whole
lots are tried with 75 units of NIFTY per lot (NSE's lot from late 2015; other years assumed the same). Each
after-cost hedged series is compared with Blume monthly by the Diebold–Mariano test.

- **Trading the hedge costs about half a percent a year.** Blume monthly: 0.54% of the book a year over 28
  orders; a fixed 1.0 hedge, which only rolls, 0.44%.
- **The daily Kalman ratio pays for its restlessness.** 103 orders and 0.73% a year, for 50.3% of the variance
  removed against Blume monthly's 50.1% (t −0.18, p 0.861).
- **The best Kalman still isn't significantly better.** One filter per stock: 50.8% removed at 0.59% a year
  (t −0.95, p 0.342).
- **The band and the lots barely matter.** Re-hedging at every change or only past 10% moves each method by
  at most 0.4 points; whole lots at ₹1, 5 and 25 crore keep Blume monthly at 50.0-50.1% and 0.53-0.54%.
- **Slippage matters more.** At 0.05% each way Blume monthly costs 1.71% a year and the daily Kalman 2.29%.

### 6. The later years: the per-stock Kalman edges Blume again, significantly only in 2020-2022; the rule fails

<a href="docs/img/checks.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/checks.png"><img src="docs/img/checks.gif" alt="Variance removed after costs by fixed 1.0, Blume monthly, daily Kalman and per-stock Kalman in 2015-2019, 2020-2022 and 2023 to November 2025" width="720"></picture></a>

Everything was fixed on 2014-2019 and [written down and pushed](runs/preregistration.md) first: the book, the
costs and trading rule of finding 5, the Kalman δ values, and the Kalman entry, the per-stock filter, as the best
Kalman after costs. The rule, chosen before the work: Kalman beats Blume if its after-cost hedged variance is
lower with a test significant at 5% on 2014-2019, and lower again in both later windows. Those windows were then
read once (2020-2022: 746 days; 2023 – Nov 2025: 715), the ratios given two years of earlier history.

- **The rule fails at its first step.** On 2015-2019 the per-stock Kalman removed 50.8% against Blume monthly's
  50.1%, not significant (t −0.95, p 0.342).
- **It kept a small edge later.** 62.3% against 60.3% in 2020-2022 (t −2.57, p 0.010) and 39.5% against 39.4% in
  2023 – Nov 2025 (t −0.27, p 0.785).
- **How much can be hedged moves far more than any method.** Blume monthly removed 50.1%, 60.3% and 39.4% in the
  three periods; the daily Kalman fell to 37.3% in 2023-2025, below Blume.
- **Blume monthly cost 0.45% a year in 2020-2022 and 0.66% in 2023-2025.** 2023-2025 had been viewed in
  earlier work for other questions. These windows were run before the final review added NIFTY's dividends to the
  futures leg; on 2015-2019 that change moved every variance figure by at most 0.02 points.

### 7. What to use: hedge with NIFTY futures at the Blume beta, updated monthly

<a href="docs/img/verdict.png"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/verdict.png"><img src="docs/img/verdict.gif" alt="2015-2019 after costs: return a year 6.3% unhedged, 4.2% with Blume monthly, 2.4% with the daily Kalman; worst month −16.9% unhedged, −8.1% with Blume monthly" width="720"></picture></a>

`kh report verdict` puts the saved results of findings 1-6 side by side (nothing recomputed). Returns are the
book's return on its own capital after the hedge and its costs, 2015-2019. The book's returns are price returns
(the archive has no stock dividends), so both hedged and unhedged figures leave out about the same dividends.

- **The hedge halves the worst month and costs about 2 points a year.** Unhedged: +6.3% a year, worst month
  −16.9%. Blume monthly: +4.2% a year, worst month −8.1%. The 2.1-point gap is the NIFTY return over cash that
  the short gives away plus 0.54% a year of trading costs.
- **Kalman costs more return without adding protection.** The per-stock filter: +3.3% a year, worst month −9.1%;
  the daily one +2.4% and −9.6%.
- **No Kalman version passed the pre-registered test**, though the per-stock one removed a little more of the
  swing in every period (significantly only in 2020-2022).

| Situation | Do | Don't |
|---|---|---|
| Hedging a long momentum book | Short NIFTY futures at the Blume beta (0.67 × 252-day beta + 0.33), set monthly | Hedge at a fixed 1.0 when the book's beta is 1.2 (finding 3) |
| Wanting a "smarter" ratio | Keep Blume; a per-stock Kalman edge is small and not reliably significant (findings 3, 6) | Fit a Kalman beta on daily returns: it chases a one-day lag and noise (finding 2) |
| Adding a second index | Don't: Bank NIFTY adds nothing (finding 4) | Trust a negative "hedge" ratio |
| Budgeting the hedge | About 0.5-0.7% of the book a year in trading costs at 0.01% slippage, plus NIFTY's return over cash given up (findings 5-7) | Re-hedge on every small move (more orders, no gain) |
| Setting expectations | A NIFTY hedge removes roughly 40-60% of this book's swing, depending on the years (finding 6) | Expect a market-neutral book |

## Quick start

```bash
uv sync
KH_LAKE_DIR=/path/to/lake uv run kh report book   # topics: book, kalman, ratios, two, costs, checks, verdict
uv run python scripts/build_site.py              # site/index.html from docs/data
uv run pytest
```

The findings need a local NSE archive with `panel.parquet` and the daily index files (`KH_LAKE_DIR`); it is
not committed, and nothing after 26 Nov 2025 is read from it. Tests run on hand-made cases.

## Design

- `src/kh/data.py`: the lake reader, filtered at read time to 26 Nov 2025.
- `src/kh/indices.py`: NIFTY 50 and Bank NIFTY closes, joined across the indices' name changes.
- `src/kh/book.py`: the top-20 momentum book from each month's top 200.
- `src/kh/kalman.py`: the Kalman filter with drifting betas, the likelihood fit of δ, the smoother.
- `src/kh/ratios.py`: the hedge ratios and the Diebold–Mariano test.
- `src/kh/costs.py`, `implement.py`: Zerodha futures charges by date; a ratio turned into a
  rolled, banded futures position.
- `src/kh/reports.py`, `plots.py`, `site.py`: report numbers and charts, chart style, the lab page.
- Conventions: methods are chosen on 2014-2019 (2013 only as lookback) and checked once on 2020-2022 and
  2023 – Nov 2025 (`runs/check.json`; `kh report check` refuses to run again); annual figures by calendar time.
- Data: NSE daily bhavcopy archive and index closes, local only.
- Charts: every chart is a PNG plus an animated GIF made by `kh report`.

Research only, not investment advice. MIT licence.
