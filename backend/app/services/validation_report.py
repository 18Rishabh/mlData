"""Validation report for a backtest: connects engine output to the validation modules.

Inputs:
- trades: closed trades from backtest_engine.run_backtest (with status CLOSED and net, entry_time).
- days: the trading days covered by the run (date objects or ISO strings), including days with no trades.

Output:
- holdout: the last fraction of days, reported separately and labelled REPORT_ONLY. It is never used
  to choose parameters or to compute the development statistics.
- folds: walk-forward folds with the net P&L and trade count in each test window. Folds with no
  trainable history are kept and marked. Windows with fewer than min_obs trades are flagged
  INSUFFICIENT.
- regimes: day counts and net P&L per regime (Nov 2024, Sep 2025, Apr 2026 cuts).
- deflated_sharpe: on development daily P&L (rupees, zero on days without trades). Needs the
  variance of trial Sharpe ratios; without it the value is None.

Missing data is never zero: an empty window reports None for its statistics.
"""
from datetime import date

from app.services.deflated_sharpe import deflated_sharpe
from app.services.validation_splits import holdout_split, regime_counts, regime_of, walk_forward_folds


def _to_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _trade_day(trade):
    return _to_date(trade.get("entry_time"))


def _window_stats(trades, start, end, min_obs):
    inside = [t for t in trades if start <= _trade_day(t) <= end] if start and end else []
    count = len(inside)
    net = round(sum(t["net"] for t in inside), 2) if count else None
    return {"trades": count, "net_pnl": net,
            "status": "OK" if count >= min_obs else "INSUFFICIENT"}


def build_validation_report(trades, days, n_folds=5, purge_days=5, embargo_days=5,
                            holdout_fraction=0.2, min_obs=20, n_trials=1, trial_sr_variance=None):
    clean_days = sorted({_to_date(d) for d in days if _to_date(d) is not None}) if days else []
    if not clean_days:
        return None
    closed = [t for t in trades if t.get("status") == "CLOSED" and t.get("net") is not None
              and _trade_day(t) is not None]
    split = holdout_split(clean_days, holdout_fraction)
    folds = walk_forward_folds(clean_days, n_folds=n_folds, purge_days=purge_days,
                               embargo_days=embargo_days, holdout_fraction=holdout_fraction)
    if split is None or folds is None:
        return None
    dev, holdout = split
    for fold in folds["folds"]:
        fold["test_window"] = _window_stats(closed, date.fromisoformat(fold["test_start"]),
                                            date.fromisoformat(fold["test_end"]), min_obs)
    holdout_stats = _window_stats(closed, holdout[0], holdout[-1], min_obs)
    regimes = regime_counts(clean_days, min_obs=min_obs)
    for name, row in regimes.items():
        in_regime = [t for t in closed if regime_of(_trade_day(t)) == name]
        row["trades"] = len(in_regime)
        row["net_pnl"] = round(sum(t["net"] for t in in_regime), 2) if in_regime else None
    daily = {d: 0.0 for d in dev}
    for t in closed:
        d = _trade_day(t)
        if d in daily:
            daily[d] += t["net"]
    returns = [round(daily[d], 2) for d in dev]
    dsr = deflated_sharpe(returns, n_trials, trial_sr_variance) if n_trials >= 2 else None
    return {
        "holdout": {"start": holdout[0].isoformat(), "end": holdout[-1].isoformat(),
                    "trades": holdout_stats["trades"], "net_pnl": holdout_stats["net_pnl"],
                    "sample_status": holdout_stats["status"], "status": "REPORT_ONLY",
                    "note": "Untouched. Reported once; not used to choose parameters."},
        "folds": folds["folds"],
        "regimes": regimes,
        "development_days": len(dev),
        "deflated_sharpe": dsr,
        "deflated_sharpe_note": None if dsr is not None else
            "Not computed: needs n_trials >= 2 and the variance of trial Sharpe ratios.",
    }
