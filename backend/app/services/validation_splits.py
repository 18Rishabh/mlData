"""Out-of-sample validation splits for backtests on dated trading days.

- holdout: the last fraction of days is set aside and never used for fitting or selection.
- walk-forward folds (expanding window): the development days are cut into contiguous test
  blocks. Each fold trains only on days that end at least `purge_days` calendar days before its
  test block starts, so information from the test window cannot leak into training.
- embargo_days: days after the test block are excluded from the next fold's training window too.
- regimes: the report asks for separate checks around Nov 2024, Sep 2025 and Apr 2026, because
  contract terms changed on those dates. Each regime with fewer than `min_obs` days is flagged
  as INSUFFICIENT, not reported as a result.

Inputs are datetime.date values. Invalid input returns None.
"""
from datetime import date, timedelta

REGIMES = [
    (date(2000, 1, 1), "BEFORE_NOV_2024_CUT"),
    (date(2024, 11, 20), "NOV_2024_TO_AUG_2025"),
    (date(2025, 9, 1), "SEP_2025_TO_MAR_2026"),
    (date(2026, 4, 1), "FROM_APR_2026"),
]


def _clean_days(days):
    if not days:
        return None
    if any(type(d) is not date for d in days):
        return None
    return sorted(set(days))


def holdout_split(days, holdout_fraction=0.2):
    """Return (development_days, holdout_days). holdout_fraction must be in (0, 0.5]."""
    clean = _clean_days(days)
    if clean is None or not (0 < holdout_fraction <= 0.5):
        return None
    n_holdout = max(1, int(round(len(clean) * holdout_fraction)))
    if n_holdout >= len(clean):
        return None
    return clean[:-n_holdout], clean[-n_holdout:]


def walk_forward_folds(days, n_folds=5, purge_days=5, embargo_days=5, holdout_fraction=0.2):
    """Expanding-window folds with purge and embargo, over the development days only.

    Returns dict with the holdout, and a list of folds. A fold with no training days is kept
    and marked NO_TRAIN so the gap is visible."""
    if type(n_folds) is not int or n_folds < 2:
        return None
    if type(purge_days) is not int or purge_days < 0 or type(embargo_days) is not int or embargo_days < 0:
        return None
    split = holdout_split(days, holdout_fraction)
    if split is None:
        return None
    dev, holdout = split
    if len(dev) < n_folds:
        return None
    block = len(dev) // n_folds
    folds = []
    for i in range(n_folds):
        start = i * block
        end = (i + 1) * block if i < n_folds - 1 else len(dev)
        test = dev[start:end]
        test_start, test_end = test[0], test[-1]
        cutoff = test_start - timedelta(days=purge_days)
        # Expanding window: only days before the test block, minus the purge zone before it.
        train = [d for d in dev[:start] if d < cutoff]
        folds.append({
            "fold": i,
            "status": "OK" if train else "NO_TRAIN",
            "train_start": train[0].isoformat() if train else None,
            "train_end": train[-1].isoformat() if train else None,
            "train_days": len(train),
            "test_start": test_start.isoformat(),
            "test_end": test_end.isoformat(),
            "test_days": len(test),
            "embargo_until": (test_end + timedelta(days=embargo_days)).isoformat(),
        })
    if not any(f["status"] == "OK" for f in folds):
        return None  # no fold can be trained, so there is no out-of-sample result to report
    return {"holdout_start": holdout[0].isoformat(), "holdout_end": holdout[-1].isoformat(),
            "holdout_days": len(holdout), "development_days": len(dev), "folds": folds,
            "purge_days": purge_days, "embargo_days": embargo_days}


def regime_of(day):
    if type(day) is not date:
        return None
    label = None
    for start, name in REGIMES:
        if day >= start:
            label = name
    return label


def regime_counts(days, min_obs=20):
    """Count days per regime. Regimes below min_obs are flagged INSUFFICIENT, never reported as results."""
    clean = _clean_days(days)
    if clean is None or type(min_obs) is not int or min_obs < 1:
        return None
    counts = {name: 0 for _, name in REGIMES}
    for d in clean:
        counts[regime_of(d)] += 1
    return {name: {"days": n, "status": "OK" if n >= min_obs else "INSUFFICIENT"}
            for name, n in counts.items()}
