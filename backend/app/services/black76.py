"""Black-76 European option pricing, greeks and implied volatility.

Pure functions, no I/O. Inputs are a forward price (F), strike (K), time to expiry in
years (T), a continuously compounded risk-free rate (r) and volatility (sigma).
Callers should supply a forward taken from the ATM synthetic future or put-call parity.
Every function returns None when inputs are missing, non-finite or outside the domain,
so that missing data is never reported as a zero price or zero greek.

Units:
- price: index points (same units as F and K)
- delta: change in price per 1 point move in F
- gamma: change in delta per 1 point move in F
- vega: change in price per 1.00 (100 vol points) change in sigma; divide by 100 for per vol point
- theta: change in price per 1 year of calendar time (negative for long options); divide by 365 for per day
"""
from math import erf, exp, isfinite, log, pi, sqrt

_SQRT_2PI = sqrt(2 * pi)


def _finite_positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def _norm_cdf(x):
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def _norm_pdf(x):
    return exp(-0.5 * x * x) / _SQRT_2PI


def _d1_d2(forward, strike, expiry, vol):
    sd = vol * sqrt(expiry)
    d1 = (log(forward / strike) + 0.5 * sd * sd) / sd
    return d1, d1 - sd


def _valid(forward, strike, expiry, rate, vol):
    if not (_finite_positive(forward) and _finite_positive(strike) and
            _finite_positive(expiry) and _finite_positive(vol)):
        return False
    return type(rate) in (int, float) and isfinite(rate)


def intrinsic(forward, strike, option_type, rate=0.0, expiry=0.0):
    """Discounted intrinsic value. option_type is 'CE' or 'PE'."""
    if not (_finite_positive(forward) and _finite_positive(strike)):
        return None
    if option_type not in ('CE', 'PE') or type(rate) not in (int, float) or not isfinite(rate):
        return None
    if type(expiry) not in (int, float) or not isfinite(expiry) or expiry < 0:
        return None
    raw = max(forward - strike, 0.0) if option_type == 'CE' else max(strike - forward, 0.0)
    return raw * exp(-rate * expiry)


def price(forward, strike, expiry, rate, vol, option_type):
    """Black-76 premium. Returns None on invalid inputs."""
    if option_type not in ('CE', 'PE') or not _valid(forward, strike, expiry, rate, vol):
        return None
    d1, d2 = _d1_d2(forward, strike, expiry, vol)
    df = exp(-rate * expiry)
    if option_type == 'CE':
        return df * (forward * _norm_cdf(d1) - strike * _norm_cdf(d2))
    return df * (strike * _norm_cdf(-d2) - forward * _norm_cdf(-d1))


def greeks(forward, strike, expiry, rate, vol, option_type):
    """Return dict(price, delta, gamma, vega, theta) or None on invalid inputs."""
    if option_type not in ('CE', 'PE') or not _valid(forward, strike, expiry, rate, vol):
        return None
    d1, d2 = _d1_d2(forward, strike, expiry, vol)
    df = exp(-rate * expiry)
    pdf1 = _norm_pdf(d1)
    if option_type == 'CE':
        p = df * (forward * _norm_cdf(d1) - strike * _norm_cdf(d2))
        delta = df * _norm_cdf(d1)
    else:
        p = df * (strike * _norm_cdf(-d2) - forward * _norm_cdf(-d1))
        delta = -df * _norm_cdf(-d1)
    gamma = df * pdf1 / (forward * vol * sqrt(expiry))
    vega = df * forward * pdf1 * sqrt(expiry)
    # Calendar theta dV/dt (t moves toward expiry), same form for CE and PE via put-call parity:
    # theta = r * price - df * F * n(d1) * vol / (2 * sqrt(T))
    theta = rate * p - df * forward * pdf1 * vol / (2 * sqrt(expiry))
    return {'price': p, 'delta': delta, 'gamma': gamma, 'vega': vega, 'theta': theta}


def implied_vol(market_price, forward, strike, expiry, rate, option_type,
                low=1e-4, high=5.0, tol=1e-8, max_iter=200):
    """Implied volatility by bisection. Returns None if no solution in [low, high]."""
    if option_type not in ('CE', 'PE') or not _valid(forward, strike, expiry, rate, 1.0):
        return None
    if type(market_price) not in (int, float) or not isfinite(market_price) or market_price <= 0:
        return None
    lower_bound = intrinsic(forward, strike, option_type, rate, expiry)
    if lower_bound is None or market_price < lower_bound - 1e-9:
        return None
    lo_p = price(forward, strike, expiry, rate, low, option_type)
    hi_p = price(forward, strike, expiry, rate, high, option_type)
    if lo_p is None or hi_p is None or not (lo_p <= market_price <= hi_p):
        return None
    lo, hi = low, high
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        mid_p = price(forward, strike, expiry, rate, mid, option_type)
        if abs(mid_p - market_price) < tol:
            return mid
        if mid_p < market_price:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
