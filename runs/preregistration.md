# Pre-registration: Kalman against Blume (finding 6)

Written 28 Nov 2026, after the 2014-2019 work and before any lake row after 31 Dec 2019 was read for it. The
two later windows are read once, by `kh report check`, into `runs/check.json`.

## Fixed from 2014-2019
- The book: top-20 momentum from each month's point-in-time top 200; hedged with NIFTY futures (index minus
  cash) on a ₹1 crore book, 5% re-hedging band, monthly rolls, Zerodha futures costs (STT by date), 0.01%
  slippage.
- Every ratio of finding 3; Kalman δ values fixed at their 2014-2019 fits (daily 68.1, with lag 21.5, weekly
  converted 0.00103, per stock 1).
- The Kalman entry is the best Kalman after costs on 2015-2019: **Kalman, per stock** (50.8% of variance removed
  against 50.1% for Blume monthly, Diebold–Mariano t −0.95, p 0.341).

## The rule (chosen by the owner before the work)
Kalman beats Blume if, after costs, it leaves a lower variance than Blume monthly with a Diebold–Mariano test
significant at 5% on 2014-2019 (scored 2015-2019), **and** a lower variance again in both windows:
2020-01-01 – 2022-12-31 and 2023-01-01 – 2025-11-26.

## Already known
The 2014-2019 test is not significant (p 0.341), so the rule fails whatever the windows show. Reported anyway:
each window's variance removed and test for the winner, the best ratio in each window, and Blume's cost.
2023-2025 had been viewed in earlier work for other questions (caveat).
