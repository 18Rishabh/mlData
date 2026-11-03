from datetime import datetime
from app.models.schemas import Candle, HistoryDay, HistoryResponse
from app.services.market_data import IST


def compare_archives(chains):
    if len(chains)<2:
        return {"status":"insufficient_history","message":"Exact full-chain comparison needs at least two recorded dates."}
    first,last=chains[0],chains[-1]
    base={"from":first["received_at"],"to":last["received_at"],"from_expiry":first["expiry"],"to_expiry":last["expiry"]}
    if first["expiry"]!=last["expiry"]:
        return {**base,"status":"expiry_changed","message":"Expiry rolled. Full-chain OI totals are not compared across different expiries."}
    old={row["strike"]:row for row in first["rows"]}
    new={row["strike"]:row for row in last["rows"]}
    matched=old.keys() & new.keys()
    result={**base,"status":"recorded_dates_only","matched_strikes":len(matched),
        "added_strikes":len(new.keys()-old.keys()),"removed_strikes":len(old.keys()-new.keys()),
        "message":"Comparison uses matching strikes on the same expiry and only the recorded dates."}
    for side in ("ce","pe"):
        valid=[strike for strike in matched if old[strike].get(f"{side}_oi") is not None and new[strike].get(f"{side}_oi") is not None]
        result[f"{side}_matched_oi_change"]=sum(new[strike][f"{side}_oi"]-old[strike][f"{side}_oi"] for strike in valid) if valid else None
        result[f"{side}_covered_strikes"]=len(valid)
    return result


def build_history(symbol, provider, inputs, now, archives=None):
    today=now.astimezone(IST).date()
    daily={bar.time.astimezone(IST).date():bar for bar in inputs.daily if bar.time.astimezone(IST).date()<today}
    sessions=sorted(daily)[-7:]
    start=sessions[0] if sessions else today
    end=sessions[-1] if sessions else today
    issues=list(inputs.issues)
    if len(sessions)<7:
        issues.append(f"Only {len(sessions)} completed sessions returned; seven are requested. Missing sessions are not invented.")
    baseline_days=[day for day in daily if day<start]
    baseline_day=max(baseline_days) if baseline_days else None
    calls={}; puts={}
    for source,target in ((inputs.calls,calls),(inputs.puts,puts)):
        for point in sorted(source,key=lambda p:p.time):
            day=point.time.astimezone(IST).date()
            if day in sessions:
                target[day]=point
    chains=sorted([c for c in (archives or []) if datetime.fromisoformat(c["received_at"]).astimezone(IST).date() in sessions],key=lambda value:value["received_at"])
    archived={}
    for chain in chains:
        day=datetime.fromisoformat(chain["received_at"]).astimezone(IST).date()
        archived[day]={"as_of":chain["received_at"],"expiry":chain["expiry"],"pcr":chain["pcr"],
                       "rows":len(chain["rows"]),"max_call_oi_strike":chain["max_call_oi_strike"],
                       "max_put_oi_strike":chain["max_put_oi_strike"]}
    days=[]
    for day in sessions:
        bar=daily.get(day)
        earlier=[date for date in daily if date<day]
        previous=daily[max(earlier)].close if earlier else None
        days.append(HistoryDay(date=day.isoformat(),status="COMPLETED SESSION",
            price=bar,close_change_pct=round((bar.close/previous-1)*100,2) if bar and previous else None,
            call=calls.get(day),put=puts.get(day),archived_chain=archived.get(day)))
    return HistoryResponse(symbol=symbol,provider=provider,start_date=start.isoformat(),end_date=end.isoformat(),
        baseline_date=baseline_day.isoformat() if baseline_day else None,baseline_close=daily[baseline_day].close if baseline_day else None,
        days=days,issues=issues,archive_comparison=compare_archives(chains),
        notes=[
            "Latest seven completed sessions before today, identified by returned daily index bars. Today is excluded; weekend/holiday dates without bars are skipped. Missing provider bars cannot be distinguished from exchange closures.",
            "Index return uses the last returned close before this window; its baseline date is shown.",
            "Rolling ATM OI/IV are the latest returned 5m samples per date, not a historical full chain or guaranteed closing sample.",
            "ATM strike and expiry can roll. Changes across these samples are not constant-contract returns or full-chain PCR.",
            "Rolling series: near weekly expiry for NIFTY/SENSEX; near monthly expiry for BANKNIFTY.",
            "Exact full-chain history starts when this app records it; recorded timestamps and expiry coverage are shown.",
        ])
