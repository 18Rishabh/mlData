"""Event-driven option backtest over recorded chain snapshots (roadmap 3.5).

Rules, fixed so that results are reproducible:
- The signal is evaluated on a bar's close using only snapshots up to and including that bar.
  The engine never shows the signal a future snapshot.
- An entry signal fills on the NEXT bar, at the ask (buy at ask, report rule).
- The contract is chosen at fill time: the nearest listed expiry on or after the trade day
  (rolling past 15:30 on expiry day), and the listed strike nearest to spot.
- Position size is lots times the lot size in force on the trade day. No guessing: a date with
  no documented lot size is skipped.
- A position is closed after `exit_after_bars` bars, or at the square-off time, whichever comes
  first. The exit fills at the bid. If the square-off bar has no usable quote the trade is
  UNCLOSED and is excluded from P&L, never valued at zero.
- One position at a time. P&L always assumes the position is squared off. With
  `expiry_compare=True`, a trade that is still open on its expiry day is also compared with
  letting it exercise (options_exercise.compare_policies). That comparison is an annotation only:
  it does not change P&L, and the exercise figure excludes settlement charges (lower bound).
- Costs come from options_costs.round_trip_cost. A trade whose costs cannot be computed is
  excluded from P&L and labelled.

A snapshot is a dict: {"time": aware datetime, "spot": float, "expiries": [ISO dates],
"rows": [{"strike", "ce_bid", "ce_ask", "pe_bid", "pe_ask"}]}.
Missing or invalid input returns None.
"""
from datetime import time, timedelta, timezone

from app.services.options_contract_terms import lot_size
from app.services.options_costs import round_trip_cost
from app.services.options_exercise import compare_policies
from app.services.options_fills import fill_prices
from app.services.options_selection import select_expiry, select_strike

IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_SQUARE_OFF = time(15, 20)
SIGNALS = ("CE", "PE")


def _valid_snapshots(snapshots):
    if not snapshots:
        return False
    for snap in snapshots:
        if not isinstance(snap, dict) or snap.get("time") is None or snap["time"].tzinfo is None:
            return False
        if not isinstance(snap.get("rows"), list):
            return False
    return all(snapshots[i]["time"] < snapshots[i + 1]["time"] for i in range(len(snapshots) - 1))


def max_drawdown(pnls):
    """Largest peak-to-trough fall of cumulative P&L. Zero if the curve never falls."""
    peak = total = worst = 0.0
    for p in pnls:
        total += p
        peak = max(peak, total)
        worst = max(worst, peak - total)
    return round(worst, 2)


def _row_for(snap, strike):
    for row in snap["rows"]:
        if row.get("strike") == strike:
            return row
    return None


def _entry(snap, kind, skipped, underlying, lots):
    t = snap["time"].astimezone(IST)
    day = t.date()
    terms = lot_size(underlying, day)
    if terms is None:
        skipped["NO_LOT_SIZE"] += 1
        return None
    lot = terms["lot_size"]
    expiry = select_expiry(snap.get("expiries") or [], t)
    selection = select_strike([r["strike"] for r in snap["rows"]], snap["spot"])
    if expiry is None or selection is None:
        skipped["NO_EXPIRY_OR_STRIKE"] += 1
        return None
    row = _row_for(snap, selection["strike"])
    if row is None:
        skipped["NO_EXPIRY_OR_STRIKE"] += 1
        return None
    fill = fill_prices(row.get(kind.lower() + "_bid"), row.get(kind.lower() + "_ask"), "BUY")
    if fill is None:
        skipped["NO_QUOTE"] += 1
        return None
    return {"kind": kind, "strike": selection["strike"], "expiry": expiry, "time": snap["time"],
            "day": day, "fill": fill["fill"], "qty": lot * lots, "lot_size": lot, "bars": 0}


def _exit(pos, snap):
    row = _row_for(snap, pos["strike"])
    if row is None:
        return None
    fill = fill_prices(row.get(pos["kind"].lower() + "_bid"), row.get(pos["kind"].lower() + "_ask"), "SELL")
    return None if fill is None else fill["fill"]


def run_backtest(snapshots, signal, underlying, lots=1, exit_after_bars=3,
                 square_off=DEFAULT_SQUARE_OFF, exchange="NSE", expiry_compare=False):
    if not _valid_snapshots(snapshots) or not callable(signal):
        return None
    if type(lots) is not int or lots < 1 or type(exit_after_bars) is not int or exit_after_bars < 1:
        return None
    trades = []
    skipped = {"NO_QUOTE": 0, "NO_EXPIRY_OR_STRIKE": 0, "NO_LOT_SIZE": 0, "SIGNAL_AFTER_SQUARE_OFF": 0}
    unclosed = 0
    pos = None
    pending = None
    for i, snap in enumerate(snapshots):
        t = snap["time"].astimezone(IST)
        if pos is not None:
            pos["bars"] += 1
            forced = t.time() >= square_off
            if forced or pos["bars"] >= exit_after_bars:
                exit_fill = _exit(pos, snap)
                if exit_fill is None:
                    if forced:
                        unclosed += 1
                        pos = None
                    continue
                trades.append(_close(pos, snap, exit_fill, exchange, expiry_compare))
                pos = None
        if pos is None and pending is not None:
            if t.time() < square_off:
                pos = _entry(snap, pending, skipped, underlying, lots)
            else:
                skipped["SIGNAL_AFTER_SQUARE_OFF"] += 1
            pending = None
        if pos is None and pending is None and t.time() < square_off:
            decision = signal(snapshots[: i + 1])
            if decision in SIGNALS:
                pending = decision
    if pos is not None:
        unclosed += 1
    return _report(trades, skipped, unclosed, underlying, lots, exit_after_bars, square_off,
                   expiry_compare)


def _exercise_compare(pos, snap, exit_fill, exchange, t_exit):
    """Annotation: square-off versus exercise for a trade still open on its expiry day."""
    if pos["expiry"] != t_exit.date().isoformat():
        return None
    spot, strike = snap.get("spot"), pos["strike"]
    if type(spot) not in (int, float):
        return None
    intrinsic = max(spot - strike, 0.0) if pos["kind"] == "CE" else max(strike - spot, 0.0)
    return compare_policies(intrinsic, exit_fill, pos["qty"], t_exit.date(), exchange)


def _close(pos, snap, exit_fill, exchange, expiry_compare=False):
    t_exit = snap["time"].astimezone(IST)
    costs = round_trip_cost(pos["fill"], exit_fill, pos["qty"], pos["day"], t_exit.date(), exchange)
    gross = round((exit_fill - pos["fill"]) * pos["qty"], 2)
    compare = _exercise_compare(pos, snap, exit_fill, exchange, t_exit) if expiry_compare else None
    base = {"side": pos["kind"], "strike": pos["strike"], "expiry": pos["expiry"],
            "entry_time": pos["time"].astimezone(IST).isoformat(), "exit_time": t_exit.isoformat(),
            "qty": pos["qty"], "entry_fill": pos["fill"], "exit_fill": exit_fill, "gross": gross,
            "exercise_compare": compare}
    if costs is None:
        return {**base, "status": "COST_UNAVAILABLE", "costs": None, "net": None}
    return {**base, "status": "CLOSED", "costs": round(costs, 2), "net": round(gross - costs, 2)}


def _report(trades, skipped, unclosed, underlying, lots, exit_after_bars, square_off,
            expiry_compare=False):
    closed = [t for t in trades if t["status"] == "CLOSED"]
    nets = [t["net"] for t in closed]
    wins = sum(1 for n in nets if n > 0)
    summary = {"trades": len(closed), "net_pnl": round(sum(nets), 2) if closed else None,
               "wins": wins, "win_rate": round(wins / len(closed), 4) if closed else None,
               "max_drawdown": max_drawdown(nets) if closed else None}
    compared = [t["exercise_compare"] for t in trades if t.get("exercise_compare")]
    summary["expiry_compare"] = None if not expiry_compare else {
        "compared": len(compared),
        "exercise_better": sum(1 for c in compared if c["better"] == "EXERCISE"),
        "square_off_better": sum(1 for c in compared if c["better"] == "SQUARE_OFF"),
        "note": "Annotation only; P&L assumes square-off. Exercise excludes settlement charges.",
    }
    return {"status": "OK" if trades else "NO_TRADES", "underlying": underlying, "lots": lots,
            "trades": trades, "summary": summary, "skipped": skipped, "unclosed": unclosed,
            "assumptions": {"signal_timing": "bar close, fill next bar",
                            "entry_fill": "ask (buy)", "exit_fill": "bid (sell)",
                            "exit_after_bars": exit_after_bars, "square_off": square_off.isoformat(),
                            "contract": "nearest expiry on/after trade day; nearest strike to spot at fill",
                            "exercise": "not modelled in P&L; expiry-day comparison only if enabled",
                            "pnl_excludes": "UNCLOSED and COST_UNAVAILABLE trades"}}
