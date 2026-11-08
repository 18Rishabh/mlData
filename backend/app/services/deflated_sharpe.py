"""Deflated Sharpe ratio (Bailey and Lopez de Prado, 2014).

Corrects a Sharpe ratio for the number of strategy variants tried and for non-normal returns.
It gives the probability that the true Sharpe ratio is above the best Sharpe expected by chance
from `n_trials` independent trials.

Inputs:
- returns: per-period returns (not annualised), at least 3 values with non-zero spread.
- n_trials: how many variants were evaluated (at least 2).
- sr_variance: variance of the Sharpe ratios across those trials (per-period units). Required.
  Without it the deflation cannot be computed, so the result is None, never a guess.

Returns dict with sharpe (per period), expected_max_sharpe, dsr (0..1) and the moments used.
Missing or invalid input returns None.
"""
from math import isfinite, sqrt
from statistics import NormalDist, mean, stdev

EULER_GAMMA = 0.5772156649015329
_N = NormalDist()


def _finite(values):
    return all(type(v) in (int, float) and isfinite(v) for v in values)


def expected_max_sharpe(n_trials, sr_variance):
    """Expected maximum Sharpe across n_trials independent trials with the given variance."""
    if type(n_trials) is not int or n_trials < 2:
        return None
    if type(sr_variance) not in (int, float) or not isfinite(sr_variance) or sr_variance < 0:
        return None
    a = _N.inv_cdf(1.0 - 1.0 / n_trials)
    b = _N.inv_cdf(1.0 - 1.0 / (n_trials * 2.718281828459045))
    return sqrt(sr_variance) * ((1 - EULER_GAMMA) * a + EULER_GAMMA * b)


def deflated_sharpe(returns, n_trials, sr_variance):
    if not returns or len(returns) < 3 or not _finite(returns):
        return None
    t = len(returns)
    mu = mean(returns)
    sd = stdev(returns)
    if sd <= 0:
        return None
    sr = mu / sd
    m2 = sum((r - mu) ** 2 for r in returns) / t
    m3 = sum((r - mu) ** 3 for r in returns) / t
    m4 = sum((r - mu) ** 4 for r in returns) / t
    skew = m3 / (m2 ** 1.5)
    kurt = m4 / (m2 ** 2)            # non-excess kurtosis (normal = 3)
    sr0 = expected_max_sharpe(n_trials, sr_variance)
    if sr0 is None:
        return None
    denom_term = 1 - skew * sr + ((kurt - 1) / 4.0) * sr * sr
    if denom_term <= 0:
        return None
    z = (sr - sr0) * sqrt(t - 1) / sqrt(denom_term)
    return {"sharpe_per_period": round(sr, 6), "expected_max_sharpe": round(sr0, 6),
            "dsr": round(_N.cdf(z), 6), "skew": round(skew, 6), "kurtosis": round(kurt, 6),
            "observations": t, "n_trials": n_trials}
