"""Receipt-based changes only; never infer participant intent or direction."""
from datetime import date
from math import isfinite
from app.services.market_data import IST, timestamp


def valid(value, positive=False):
    return type(value) in (int, float) and isfinite(value) and (value > 0 if positive else value >= 0)


def observe(chain, baseline, now, usable, earlier=None):
    result = {"status": "UNAVAILABLE", "contracts": [], "reason": "Fresh same-session snapshots about five minutes apart are required.",
              "note": "Observed broker snapshots only. OI update and per-contract trade times are unverified; unchanged OI may reflect no provider update. No buyer/seller intent inferred."}
    current = chain.model_dump(mode="json")
    end = timestamp(current.get("received_at"))
    start = timestamp((baseline or {}).get("received_at"))
    if not usable:
        result['reason']='Current market data failed freshness or completeness checks.'
        return result
    if not end or not 0 <= (now-end).total_seconds() <= 15:
        result['reason']='Current option snapshot is missing a valid time or is stale.'
        return result
    if not start:
        result['reason']='No recorded comparison snapshot about five minutes earlier.'
        return result
    if not 300 <= (end-start).total_seconds() <= 360 or start.astimezone(IST).date() != end.astimezone(IST).date():
        result['reason']='Comparison snapshot is outside the same-session 300-360 second window.'
        return result
    if current["symbol"] != baseline.get("symbol") or current["expiry"] != baseline.get("expiry") or current["expiry"] < end.astimezone(IST).date().isoformat():
        result['reason']='Comparison symbol/expiry differs, or the option expiry has passed.'
        return result
    try:
        date.fromisoformat(current["expiry"])
    except (TypeError, ValueError):
        return result
    for snap, stamp in ((current, end), (baseline, start)):
        source = timestamp(snap.get("source_at"))
        if source and not 0 <= (stamp-source).total_seconds() <= 15:
            result['reason']='Broker source time is stale for one comparison snapshot.'
            return result
    rows = [r for r in current["rows"] if valid(r.get("strike"), True)]
    if not rows or not valid(current.get("spot"), True):
        result['reason']='Valid option strikes or underlying price are missing.'
        return result
    row = min(rows, key=lambda r: (abs(r["strike"]-current["spot"]), r["strike"]))
    old = next((r for r in baseline.get("rows", []) if r.get("strike") == row["strike"]), None)
    if not old:
        result['reason']='Current ATM strike was not present in the earlier snapshot.'
        return result
    result['reason']='Matching contract IDs or valid comparison values are missing.'
    for side in ("ce", "pe"):
        identity = row.get(side+"_security_id")
        if not identity or identity != old.get(side+"_security_id"):
            continue
        changes = {}
        for field in ("oi", "ltp", "iv"):
            a, b = row.get(side+"_"+field), old.get(side+"_"+field)
            ok = valid(a, field != "oi") and valid(b, field != "oi")
            changes[field+"_change"] = round(a-b, 4) if ok else None
            if field == "oi":
                changes["oi_pct"] = round(100*(a-b)/b, 2) if ok and b > 0 else None
        changes['volume'] = volume_activity(current, baseline, earlier, row, old, side)
        if all(changes[k+"_change"] is None for k in ("oi", "ltp", "iv")) and changes['volume']['added'] is None:
            continue
        result["contracts"].append({"strike": row["strike"], "side": side.upper(), "security_id": identity, **changes})
    if result["contracts"]:
        result.update(status="READY", reason=None, expiry=current["expiry"], **{"from": start.isoformat(), "to": end.isoformat(), "seconds": int((end-start).total_seconds())})
    return result


def volume_activity(current, baseline, earlier, row, old, side):
    """Day-volume deltas on exact contracts; compare rates, not cumulative totals."""
    result=dict(added=None, previous_added=None, rate_ratio=None, trend='UNAVAILABLE',
                reason='Two matched same-session intervals required; provider volume units.')
    key=side+'_volume'
    a,b=row.get(key),old.get(key)
    if not valid(a) or not valid(b) or a<b:
        result['reason']='Volume missing or cumulative counter reset/corrected.'
        return result
    result['added']=a-b
    end,start=timestamp(current['received_at']),timestamp(baseline['received_at'])
    before=timestamp((earlier or {}).get('received_at'))
    if not before or not 300 <= (start-before).total_seconds() <= 360:
        return result
    if any(earlier.get(k)!=current.get(k) for k in ('symbol','expiry')) or before.astimezone(IST).date()!=end.astimezone(IST).date():
        return result
    source=timestamp(earlier.get('source_at'))
    if source and not 0 <= (before-source).total_seconds() <= 15:return result
    previous=next((r for r in earlier.get('rows',[]) if r.get('strike')==row['strike'] and
                   r.get(side+'_security_id')==row.get(side+'_security_id')),None)
    c=(previous or {}).get(key)
    if not valid(c) or b<c:return result
    result.update(previous_added=b-c, previous_from=before.isoformat(), previous_seconds=int((start-before).total_seconds()))
    if b==c:
        result.update(trend='NEW ACTIVITY' if a>b else 'NO ADDED VOLUME',reason='Previous interval had zero added volume; ratio unavailable.')
        return result
    ratio=((a-b)/(end-start).total_seconds())/((b-c)/(start-before).total_seconds())
    result.update(rate_ratio=round(ratio,2),trend='INCREASING' if ratio>1.2 else 'DECREASING' if ratio<.8 else 'SIMILAR',
                  reason='Receipt-window rate versus prior interval; +/-20% descriptive band, not directional proof.')
    return result
