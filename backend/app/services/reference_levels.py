"""Informational levels, separate from the trading-analysis universe."""
import asyncio
from app.services.broker_http import BrokerHTTP
from app.services.cache import AsyncTTLCache
from app.services.market_data import number,timestamp,utcnow

INSTRUMENTS=(
    ("INDIA VIX","NSE_INDEX|India VIX",None),
    ("GIFT NIFTY","GLOBAL_INDEX|SGX NIFTY",120),
    ("DOW JONES","GLOBAL_INDEX|^DJI",20),
)

class ReferenceLevels:
    def __init__(self,provider,config,client=None):
        self.provider=provider
        self.config=config
        self.cache=AsyncTTLCache(max_keys=1)
        self.http=BrokerHTTP("Upstox","https://api.upstox.com/",{
            "Authorization":f"Bearer {config.upstox_access_token}","Accept":"application/json"},client=client)

    async def load(self):
        rows={name:{"name":name,"level":None,"change":None,"change_pct":None,"source_at":None,"received_at":None,
                    "provider":"Upstox","published_refresh_seconds":delay,
                    "note":"Configure a valid UPSTOX_ACCESS_TOKEN for this informational feed."}
              for name,_,delay in INSTRUMENTS}
        async def dhan_vix():
            row=rows["INDIA VIX"];row["provider"]="Dhan"
            try:
                quote=await self.provider.informational_vix()
                previous=getattr(quote,"prev_close",None)
                change=quote.spot-previous if previous is not None and previous>0 else None
                row.update(change=change,change_pct=change/previous*100 if change is not None else None,level=quote.spot,source_at=quote.source_at,received_at=quote.received_at,note="Volatility index, not an index price target.")
            except Exception:
                row["note"]="India VIX unavailable; check Dhan authentication and data entitlement."
        async def global_quotes():
            wanted=[(name,key) for name,key,_ in INSTRUMENTS if name!="INDIA VIX" or not hasattr(self.provider,"informational_vix")]
            if not self.config.upstox_access_token:return
            try:
                payload=await self.http.request("GET","v2/market-quote/quotes",params={"instrument_key":",".join(key for _,key in wanted)})
                data=payload.get("data",{})
                if not isinstance(data,dict):raise ValueError()
                for name,key in wanted:
                    quote=next((q for q in data.values() if isinstance(q,dict) and q.get("instrument_token")==key),None)
                    if quote is None:
                        quote=data.get(key) or data.get(key.replace("|",":",1))
                    if not isinstance(quote,dict):
                        rows[name]["note"]="Provider did not return this instrument."
                        continue
                    value=number(quote.get("last_price"))
                    if value is None or value<=0:raise ValueError()
                    rows[name].update(level=value,source_at=timestamp(quote.get("last_trade_time")),
                        received_at=utcnow(),note="Informational feed; refresh interval is not a guarantee of current exchange data.")
            except Exception:
                for name,_ in wanted:
                    if rows[name]["level"] is None:rows[name]["note"]="Upstox feed unavailable; check token and instrument access."
        work=[global_quotes()]
        if hasattr(self.provider,"informational_vix"):work.append(dhan_vix())
        await asyncio.gather(*work)
        return list(rows.values())

    async def get(self):
        values=await self.cache.get("levels",60,self.load,error_ttl=60)
        now=utcnow()
        rows=[]
        for value in values:
            row=dict(value)
            source=row["source_at"]
            age=(now-source).total_seconds() if source else None
            row["age_seconds"]=round(age,1) if age is not None else None
            row["status"]="unavailable" if row["level"] is None else "time_unverified" if age is None or age<0 else "last_available" if age>max(60,(row["published_refresh_seconds"] or 0)*2) else "recent_quote"
            rows.append(row)
        return {"items":rows,"informational_only":True,"refresh_seconds":60}

    async def close(self):
        await self.cache.close()
        await self.http.close()
