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
- [ ] A Kalman filter from scratch, its noise settings fitted by maximum likelihood, tested on known answers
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

## Quick start

```bash
uv sync
KH_LAKE_DIR=/path/to/lake uv run kh report book   # topics: book
uv run python scripts/build_site.py              # site/index.html from docs/data
uv run pytest
```

The findings need a local NSE archive with `panel.parquet` and the daily index files (`KH_LAKE_DIR`); it is
not committed, and nothing after 26 Nov 2025 is read from it. Tests run on hand-made cases.

## Design

- `src/kh/data.py`: the lake reader, filtered at read time to 26 Nov 2025.
- `src/kh/indices.py`: NIFTY 50 and Bank NIFTY closes, joined across the indices' name changes.
- `src/kh/book.py`: the top-20 momentum book from each month's top 200.
- `src/kh/reports.py`, `plots.py`, `site.py`: report numbers and charts, chart style, the lab page.
- Conventions: methods are chosen on 2014-2019 (2013 only as lookback) and checked once on 2020-2022 and
  2023 – Nov 2025; annual figures by calendar time.
- Data: NSE daily bhavcopy archive and index closes, local only.
- Charts: every chart is a PNG plus an animated GIF made by `kh report`.

Research only, not investment advice. MIT licence.
