"""Break-even check for a long ATM option, feeding risk_score. Read-only; not a trade signal.

Question: over the holding window, must the index move further than it typically moves just to cover
half the spread, round-trip charges and time decay?

Assumptions (stated in the output):
- Contract: the ATM contract of the chosen side from the option screen; premium = bid/ask mid.
- Holding window: 30 minutes.
- Theta: our Black-76 (forward approximated by spot, IV from the chain), because the provider's theta unit
  is undocumented. One calendar day of decay is charged over the 6.25-hour session (conservative).
- Charges: the dated cost model (not yet checked against the broker) for one lot, per unit.
Missing inputs stay missing and make the check fail closed.
"""
from datetime import date, datetime, time
from math import isfinite

from app.services.black76 import greeks as b76_greeks
from app.services.chain_greeks import DEFAULT_RATE, years_to_expiry
from app.services.market_data import IST
from app.services.options_contract_terms import lot_size
from app.services.options_costs import round_trip_cost
from app.services.risk_score import RiskInputs, assess

HOLDING_MINUTES = 30
SESSION_HOURS = 6.25


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def entry_risk(symbol, side, contract, spot, atr_points, expiry, now, contract_lot=None):
    """contract: option-screen dict with strike, bid, ask, iv (percent), delta. Returns risk_score output plus inputs."""
    contract = contract or {}
    bid, ask, strike, iv = (contract.get(k) for k in ("bid", "ask", "strike", "iv"))
    delta = contract.get("delta")
    today = now.astimezone(IST).date()
    premium = (bid + ask) / 2 if _num(bid) and _num(ask) and bid > 0 and ask >= bid else None
    spread = ask - bid if premium is not None else None

    theta_per_hour = None
    t = years_to_expiry(expiry, now) if expiry else None
    if all(_num(v) and v > 0 for v in (spot, strike, iv)) and _num(t) and t > 0 and side in ("CE", "PE"):
        g = b76_greeks(spot, strike, t, DEFAULT_RATE, iv / 100.0, side)
        if g and _num(g.get("theta")):
            theta_per_hour = abs(g["theta"]) / 365.0 / SESSION_HOURS

    # Prefer the contract's own lot from the exchange master; the dated table cannot express per-expiry changes.
    if type(contract_lot) is int and contract_lot > 0:
        lot, lot_source = contract_lot, "CONTRACT_MASTER"
    else:
        lot, lot_source = (lot_size(symbol, today) or {}).get("lot_size"), "DATED_TABLE"
    cost_per_unit = None
    if premium is not None and lot:
        total = round_trip_cost(ask, bid, lot, today, today, exchange="BSE" if symbol == "SENSEX" else "NSE")
        cost_per_unit = total / lot if total is not None else None

    try:
        days_to_expiry = (date.fromisoformat(expiry) - today).days if expiry else None
    except ValueError:
        days_to_expiry = None
    open_at = datetime.combine(today, time(9, 15), IST)
    minutes_since_open = max(0.0, (now - open_at).total_seconds() / 60)
    distance_atr = abs(strike - spot) / atr_points if all(_num(v) and v > 0 for v in (strike, spot, atr_points)) else None

    inputs = RiskInputs(
        premium=premium, delta=abs(delta) if _num(delta) and delta != 0 else None,
        theta_per_hour=theta_per_hour, spread=spread, round_trip_cost=cost_per_unit,
        holding_minutes=HOLDING_MINUTES, spot=spot if _num(spot) else None,
        iv_pct=iv if _num(iv) else None, atr_points=atr_points if _num(atr_points) else None, bar_minutes=5.0,
        days_to_expiry=days_to_expiry, minutes_since_open=minutes_since_open, strike_distance_atr=distance_atr)
    result = assess(inputs)
    result["inputs"] = dict(side=side, strike=strike, premium=premium, spread=spread,
                            theta_per_hour=round(theta_per_hour, 4) if theta_per_hour is not None else None,
                            cost_per_unit=round(cost_per_unit, 4) if cost_per_unit is not None else None,
                            lot_size=lot, lot_source=lot_source, holding_minutes=HOLDING_MINUTES)
    result["assumptions"] = ("ATM contract at mid; 30-minute hold; Black-76 theta with one day's decay over the "
                             "6.25-hour session; one-lot charges from the unverified cost model; ignores gamma and vega.")
    result["passed"] = result["status"] == "OK" and result["verdict"].startswith(("NOT BLOCKED", "CAUTION"))
    result["caution"] = result["status"] == "OK" and result["verdict"].startswith("CAUTION")
    return result
