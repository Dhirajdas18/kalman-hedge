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
- [ ] One hedge (NIFTY): Kalman against fixed, rolling, EWMA and Blume ratios
- [ ] Two hedges: NIFTY plus Bank NIFTY
- [ ] Whole lots, rolls and costs
- [ ] Once-only checks on later years
- [ ] What to use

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
  about as well), so yesterday's Kalman beta swings from 0.30 to 2.54 over 2015-2019, against 0.31 to 1.99 for
  a 63-day rolling beta.
- **Most of that drift goes away once timing and daily noise are taken out.** Adding yesterday's NIFTY return to the
  model (correlation with the book 0.110) cuts δ to 21.5; on weekly returns (309 weeks) δ falls to 0.001, the
  bottom of the grid: no measurable drift. A daily Kalman hedge would trade on noise; finding 3 tests what that
  costs.

## Quick start

```bash
uv sync
KH_LAKE_DIR=/path/to/lake uv run kh report book   # topics: book, kalman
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
- `src/kh/reports.py`, `plots.py`, `site.py`: report numbers and charts, chart style, the lab page.
- Conventions: methods are chosen on 2014-2019 (2013 only as lookback) and checked once on 2020-2022 and
  2023 – Nov 2025; annual figures by calendar time.
- Data: NSE daily bhavcopy archive and index closes, local only.
- Charts: every chart is a PNG plus an animated GIF made by `kh report`.

Research only, not investment advice. MIT licence.
