import numpy as np
import pytest

from kh.kalman import fit_delta, kfilter, loglik, smooth


def walk(n=3000, delta=0.5, seed=0, r=1e-4):
    # beta drifts by √(δ·r) a day: 0.7% at δ = 0.5, about 11% over a year
    rng = np.random.default_rng(seed)
    beta = 1.0 + np.cumsum(rng.normal(0, np.sqrt(delta * r), n))
    x = rng.normal(0, 0.01, n)
    y = beta * x + rng.normal(0, np.sqrt(r), n)
    return y, np.column_stack([np.ones(n), x]), beta


def test_zero_delta_is_least_squares():
    y, X, _ = walk(500)
    out = kfilter(y, X, 0.0, p0=1e8)
    ols, *_ = np.linalg.lstsq(X, y, rcond=None)
    assert np.allclose(out["post"][-1], ols, atol=1e-6)


def test_pred_ignores_today():
    y, X, _ = walk(300)
    a = kfilter(y, X, 0.5)
    y2 = y.copy()
    y2[200] += 1.0
    b = kfilter(y2, X, 0.5)
    assert np.allclose(a["pred"][:201], b["pred"][:201])
    assert not np.allclose(a["pred"][201], b["pred"][201])


def test_missing_day_skips_update():
    y, X, _ = walk(300)
    y[100] = np.nan
    out = kfilter(y, X, 0.5)
    assert np.allclose(out["post"][100], out["pred"][100])
    assert np.isfinite(out["post"][-1]).all()


def test_smoother_looks_ahead_filter_does_not():
    y, X, _ = walk(400)
    y2 = y.copy()
    y2[350:] += 0.05
    f1, f2 = kfilter(y, X, 0.5), kfilter(y2, X, 0.5)
    assert np.allclose(f1["post"][300], f2["post"][300])
    assert not np.allclose(smooth(f1, 0.5)[300], smooth(f2, 0.5)[300])


def test_fit_recovers_delta_and_tracks_beta():
    # on 3,000 days the likelihood is nearly flat in δ (finding 2); on 20,000 it pins δ down
    y, X, beta = walk(20000, delta=0.5)
    d, _ = fit_delta(y, X, grid=np.logspace(-2, 1, 13))
    assert 0.5 / 3 < d < 0.5 * 3
    b = kfilter(y, X, d)["post"][:, 1]
    assert np.corrcoef(b[200:], beta[200:])[0, 1] > 0.9


def test_loglik_peaks_near_truth():
    y, X, _ = walk(3000, delta=0.5)
    assert loglik(y, X, 0.5)[0] > loglik(y, X, 1e-3)[0]
    assert loglik(y, X, 0.5)[0] > loglik(y, X, 50.0)[0]
    assert loglik(y, X, 0.5)[1] == pytest.approx(1e-4, rel=0.2)


def test_short_sample_fit_not_pulled_up_by_the_start():
    # a tight starting prior made the filter catch up slowly, and the likelihood then favoured a
    # large δ (a true 0.05 came out near 5); with a diffuse prior it stays in range
    y, X, _ = walk(1500, delta=0.05, seed=3)
    d, _ = fit_delta(y, X, grid=np.logspace(-3, 2, 31))
    assert d < 0.5
