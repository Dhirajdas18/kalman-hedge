"""A Kalman filter for a regression whose slopes drift: y_t = x_t'θ_t + ε_t, θ_t = θ_{t−1} + η_t,
ε ~ N(0, R), η ~ N(0, δ·R·D), D = diag(0, 1, …, 1): the intercept (first column) stays fixed, the
betas wander. Everything runs at R = 1 and R is estimated from the innovations (the concentrated
likelihood), so δ — how fast the betas may drift relative to the noise — is the one setting."""

import numpy as np


def kfilter(y: np.ndarray, X: np.ndarray, delta: float, theta0=None, p0: float = 1e6) -> dict:
    """`pred[t]` = θ_{t|t−1} (yesterday's estimate: what a hedge on day t may use),
    `post[t]` = θ_{t|t}, innovations `e`, their variances `S` (in units of R), posterior
    covariances `P`. A day with a missing y or x is skipped: the prediction carries forward.
    `p0`: starting variance in units of R; diffuse by default, since a tight start makes the filter
    catch up slowly and the likelihood then favours too large a δ."""
    n, k = X.shape
    theta = np.zeros(k) if theta0 is None else np.asarray(theta0, float)
    P = np.eye(k) * p0
    Q = np.diag([0.0] + [delta] * (k - 1))  # the intercept doesn't drift
    pred, post = np.empty((n, k)), np.empty((n, k))
    e, S = np.full(n, np.nan), np.full(n, np.nan)
    Ps, Pp = np.empty((n, k, k)), np.empty((n, k, k))
    for t in range(n):
        P = P + Q
        pred[t], Pp[t] = theta, P
        x = X[t]
        if np.isnan(y[t]) or np.isnan(x).any():
            post[t], Ps[t] = theta, P
            continue
        s = x @ P @ x + 1.0
        e[t], S[t] = y[t] - x @ theta, s
        gain = P @ x / s
        theta = theta + gain * e[t]
        P = P - np.outer(gain, x @ P)
        post[t], Ps[t] = theta, P
    return {"pred": pred, "post": post, "e": e, "S": S, "P": Ps, "Pp": Pp}


def loglik(y: np.ndarray, X: np.ndarray, delta: float, burn: int = 20) -> tuple[float, float]:
    """Concentrated log-likelihood (R = mean of e²/S) and that R, skipping the first `burn` days."""
    out = kfilter(y, X, delta)
    e, S = out["e"][burn:], out["S"][burn:]
    ok = ~np.isnan(e)
    e, S = e[ok], S[ok]
    r = float(np.mean(e**2 / S))
    return float(-0.5 * (len(e) * (np.log(2 * np.pi * r) + 1) + np.log(S).sum())), r


def fit_delta(y: np.ndarray, X: np.ndarray, grid=None) -> tuple[float, np.ndarray]:
    """δ with the highest likelihood on a log grid (1e-4 to 1e2; daily returns of ~1% make realistic
    δ of order 0.1-1); returns it and every grid value's log-likelihood."""
    grid = np.logspace(-4, 2, 61) if grid is None else np.asarray(grid)
    ll = np.array([loglik(y, X, d)[0] for d in grid])
    return float(grid[int(np.argmax(ll))]), ll


def smooth(out: dict, delta: float) -> np.ndarray:
    """Rauch–Tung–Striebel smoother: each day's θ using all days, past and future (look-ahead)."""
    post, P, Pp = out["post"], out["P"], out["Pp"]
    sm = post.copy()
    for t in range(len(post) - 2, -1, -1):
        c = P[t] @ np.linalg.inv(Pp[t + 1])
        sm[t] = post[t] + c @ (sm[t + 1] - post[t])
    return sm
