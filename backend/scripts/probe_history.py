"""Read-only capability probe; prints structural summaries, never credentials."""
import asyncio
from datetime import timedelta
from app.services.dhan_provider import DhanProvider
from app.services.market_data import IST, utcnow, ProviderError

async def main():
    provider=DhanProvider()
    today=utcnow().astimezone(IST).date()
    try:
        for symbol in provider.supported_symbols():
            cfg=provider._symbol_config(symbol)
            for kind in ("daily", "rolling"):
                try:
                    if kind=="daily":
                        body={"securityId":cfg.security_id,"exchangeSegment":"IDX_I","instrument":"INDEX","expiryCode":0,"oi":False,"fromDate":(today-timedelta(days=21)).isoformat(),"toDate":today.isoformat()}
                        data=await provider._post("charts/historical",body)
                        bars=provider.parse_candles(data)
                        print(symbol,kind,{"bars":len(bars),"first":str(bars[0].time) if bars else None,"last":str(bars[-1].time) if bars else None})
                    else:
                        body={"securityId":int(cfg.security_id),"exchangeSegment":"BSE_FNO" if symbol=="SENSEX" else "NSE_FNO","instrument":"OPTIDX","interval":"5","expiryFlag":"MONTH" if symbol=="BANKNIFTY" else "WEEK","expiryCode":1,"strike":"ATM","drvOptionType":"CALL","requiredData":["close","iv","oi","strike","spot"],"fromDate":(today-timedelta(days=6)).isoformat(),"toDate":today.isoformat()}
                        payload=await provider._post("charts/rollingoption",body)
                        data=payload.get("data",{}).get("ce") or {}
                        print(symbol,kind,{"keys":list(data),"counts":{k:len(v) for k,v in data.items() if isinstance(v,list)}})
                except ProviderError as exc:
                    print(symbol,kind,str(exc))
    finally:
        await provider.close()
if __name__=="__main__":
    asyncio.run(main())
