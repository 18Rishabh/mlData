"""Transparent ATM option comparison; not an execution or win-probability model."""
from datetime import date
from math import isfinite
from app.services.market_data import IST, timestamp


def number(value):
    return type(value) in (int, float) and isfinite(value)


def option_watch(chain, view, usable, now):
    result = {"status":"UNAVAILABLE", "signal":"WAIT", "side":None, "contracts":[],
              "expiry":chain.expiry, "received_at":chain.received_at.isoformat(),
              "source_at":chain.source_at.isoformat() if chain.source_at else None,
              "reasons":[], "note":"Experimental comparison, not a buy instruction or success probability. Nearest ATM only, not the best contract across expiries."}
    assessment_at=timestamp(view.get("as_of"))
    if (not usable or view.get("status")!="READY" or not assessment_at or
            not 0 <= (now-assessment_at).total_seconds() <= 90 or
            not 0 <= (now-chain.received_at).total_seconds() <= 15 or
            (chain.source_at and not 0 <= (now-chain.source_at).total_seconds() <= 15)):
        result["reasons"]=["Fresh market assessment and chain receipts are required."]
        return result
    try:
        expiry=date.fromisoformat(chain.expiry)
    except (TypeError,ValueError):
        result["reasons"]=["Contract expiry unavailable."];return result
    if expiry<now.astimezone(IST).date():
        result["reasons"]=["Contract has expired."];return result
    rows=[r for r in chain.rows if number(r.strike) and r.strike>0]
    if not rows:
        result["reasons"]=["No comparable option contracts."];return result
    row=min(rows,key=lambda r:(abs(r.strike-chain.spot),r.strike))
    result["status"]="READY"
    expiry_day=expiry==now.astimezone(IST).date()
    for side in ("ce","pe"):
        get=lambda field:getattr(row,side+"_"+field)
        g=get("greeks");bid,ask=get("bid"),get("ask")
        valid_book=all(number(v) and v>0 for v in (bid,ask,get("bid_quantity"),get("ask_quantity"))) and ask>=bid
        spread=100*(ask-bid)/((ask+bid)/2) if valid_book else None
        delta_ok=number(g.delta) and (0<g.delta<=1 if side=="ce" else -1<=g.delta<0)
        greek_ok=delta_ok and all(number(v) and v>=0 for v in (g.gamma,g.vega)) and number(g.theta) and g.theta<=0
        oi,old=get("oi"),get("prev_oi")
        oi_ok=all(number(v) and v>=0 for v in (oi,old)) and chain.oi_change_basis=="previous_day"
        ltp,previous=get("ltp"),get("previous_close")
        price_ok=all(number(v) and v>0 for v in (ltp,previous))
        reasons=[]
        if not get("security_id"):reasons.append("Exact contract identifier missing")
        if not valid_book:reasons.append("Valid two-sided quote and quantities missing")
        elif spread>3:reasons.append("Quoted spread exceeds experimental 3% limit")
        if not greek_ok:reasons.append("Greeks missing or inconsistent")
        elif not .4<=abs(g.delta)<=.7:reasons.append("Absolute delta outside experimental 0.40-0.70 comparison range")
        if not number(get("iv")) or get("iv")<=0:reasons.append("IV unavailable")
        if not oi_ok:reasons.append("Previous-day OI comparison unavailable")
        if not price_ok:reasons.append("Previous-day premium comparison unavailable")
        if expiry_day:reasons.append("Expiry day: rapid decay and changing delta; watch withheld")
        contract={"side":side.upper(),"strike":row.strike,"security_id":get("security_id"),
                  "ltp":ltp,"bid":bid,"ask":ask,"spread_pct":round(spread,2) if spread is not None else None,
                  "oi":oi,"oi_change":oi-old if oi_ok else None,
                  "premium_change":ltp-previous if price_ok else None,
                  "iv":get("iv"),"delta":g.delta,"gamma":g.gamma,"theta":g.theta,"vega":g.vega,
                  "passes_screen":not reasons,"concerns":reasons}
        result["contracts"].append(contract)
    side={"UP":"CE","DOWN":"PE"}.get(view.get("direction"))
    candidate=next((c for c in result["contracts"] if c["side"]==side),None)
    supported=(view.get("phase")=="SUPPORTED" and
               view.get("signal_quality",{}).get("tone")=={"CE":"bull","PE":"bear"}.get(side) and side is not None)
    if supported and candidate and candidate["passes_screen"]:
        result.update(signal=side+" WATCH",side=side)
        result["reasons"]=["Broader closed-bar direction supports this side; ATM contract passes the stated comparison screen."]
    else:
        result["reasons"]=["Broader direction is mixed, early or cautioned; do not infer an option buy." if not supported
                            else "Matching ATM contract does not pass the comparison screen."]
        if candidate:result["reasons"]+=candidate["concerns"]
    result["limitations"]=[
        "OI/premium changes are versus previous day, not 5m flow. OI cannot identify buyers or writers; no extra directional score points.",
        "Fresh receipt is not a per-contract trade/book timestamp. Quoted premiums are indicative, not executable fill prices.",
        "Delta describes directional sensitivity, gamma changes delta, negative theta indicates decay and vega indicates IV sensitivity. Greeks are not forecasts.",
        "Theta is shown as supplied; provider documentation does not specify its time unit. No 5/10/15m decay is inferred.",
        "No historical IV percentile: cheap/expensive premium cannot be established. A fall in IV can hurt a bought CE or PE.",
        "Thresholds are experimental, not proven optimal. Spreads, slippage and fees can overwhelm small moves; the whole paid premium is at risk."]
    return result
