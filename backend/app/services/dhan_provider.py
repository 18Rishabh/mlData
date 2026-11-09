from dataclasses import dataclass
from datetime import date, timedelta
import asyncio
import time
from pathlib import Path

from app.core.config import Settings, settings
from app.models.schemas import Greeks, HistoryInputs, MarketInputs, OptionRow, Quote, RollingPoint
from app.services.broker_http import BrokerHTTP
from app.services.cache import AsyncTTLCache, RequestPacer
from app.services.dhan_auth import DhanAuth
from app.services.candle_archive import CandleArchive
from app.services.dhan_stream import DhanShadowStream
from app.services.stream_quality import StreamQuality
from app.services.futures_recorder import FuturesRecorder, download_index_records
from app.services.market_data import (
    IST, ProviderError, build_chain, count, normalize_candles, number, timestamp, utcnow,
)


@dataclass(frozen=True)
class DhanSymbolConfig:
    symbol: str
    security_id: str
    expiry: str
    underlying_segment: str = "IDX_I"


class DhanProvider:
    def __init__(self, config: Settings = settings, client=None):
        self.config = config
        self.cache = AsyncTTLCache()
        self.chain_cache = AsyncTTLCache(max_keys=16)
        self.candle_archive = CandleArchive(Path(config.snapshot_db_path).with_name('dhan-candles.sqlite3'))
        self.request_metrics = {}
        # Data APIs: <=5/s; quote APIs: <=1/s. Chain has its own 3.1s cache.
        self.data_pacer = RequestPacer(0.21)
        self.quote_pacer = RequestPacer(1.05)
        self.http = BrokerHTTP("Dhan", "https://api.dhan.co/v2/", {
            "access-token": config.dhan_access_token, "client-id": config.dhan_client_id,
            "Accept": "application/json",
        }, client=client)
        self.auth_gate = asyncio.Lock()
        self.auth = DhanAuth(config, self.http, self.auth_gate)
        self.stream = DhanShadowStream(self.auth,config.dhan_client_id,
            [self._symbol_config(s).security_id for s in self.supported_symbols()])
        self.stream_quality = StreamQuality(Path(config.snapshot_db_path).with_name('stream-quality.sqlite3'),self.stream.stats)
        self.futures_recorder = FuturesRecorder(Path(config.snapshot_db_path).with_name('futures-minutes.sqlite3'),
            self.stream, download_index_records)
        self.stream.listener = self.futures_recorder.on_row

    def start_stream(self):
        if self.config.app_env=='production' and self.auth.lock_file is not None:
            self.stream.start()
            self.stream_quality.start()
            self.futures_recorder.start()

    def supported_symbols(self):
        return [symbol for symbol in ("NIFTY", "BANKNIFTY", "SENSEX") if self._symbol_config(symbol).security_id]

    def _symbol_config(self, symbol):
        if symbol not in ("NIFTY", "BANKNIFTY", "SENSEX"):
            raise ProviderError("Unsupported index")
        prefix = f"dhan_{symbol.lower()}"
        security_id = getattr(self.config, f"{prefix}_security_id")
        if security_id and (not security_id.isdigit() or int(security_id) <= 0):
            raise ProviderError(f"DHAN_{symbol}_SECURITY_ID must be a positive instrument ID")
        return DhanSymbolConfig(symbol, security_id, getattr(self.config, f"{prefix}_expiry"))

    async def _post(self, path, body):
        if not self.auth.token or not self.config.dhan_client_id:
            raise ProviderError("DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN are required")
        async with self.auth_gate:
            await (self.quote_pacer if path == "marketfeed/quote" else self.data_pacer).wait()
            metric=self.request_metrics.setdefault(path,dict(requests=0,failures=0,total_ms=0,last_ms=0))
            metric['requests']+=1
            started=time.monotonic()
            try:return await self.http.request("POST", path, json=body)
            except Exception:
                metric['failures']+=1
                raise
            finally:
                elapsed=round((time.monotonic()-started)*1000,2)
                metric['last_ms']=elapsed;metric['total_ms']=round(metric['total_ms']+elapsed,2)

    async def fetch(self, symbol) -> MarketInputs:
        cfg = self._symbol_config(symbol)
        # Quote API has a global budget: both indices share one batched quote request.
        results = await asyncio.gather(
            self.option_chain(symbol), self._quote(cfg), self._candles(cfg), self._daily(cfg), return_exceptions=True,
        )
        chain, quote, candles, daily = results
        if not isinstance(chain,Exception):
            try:self.stream.observe_chain(chain)
            except Exception:self.stream.error='comparison_error'
        for required in (chain, quote):
            if isinstance(required, Exception):
                raise required
        issues = []
        if isinstance(candles, Exception):
            issues.append(str(candles) if isinstance(candles, ProviderError) else "Candle history unavailable")
            candles = []
        context_issues = []
        if isinstance(daily, Exception):
            context_issues.append("Previous-day reference levels unavailable: daily history request failed")
            daily = []
        return MarketInputs(quote=quote, chain=chain, candles=candles, daily_candles=daily, issues=issues, context_issues=context_issues)

    async def evidence_quotes(self, security_ids, *, segment='NSE_FNO'):
        """Internal bounded recorder helper. Same authenticated pool and quote budget."""
        from app.services.options_quotes import project_quote
        if segment not in ('NSE_FNO', 'BSE_FNO'):
            raise ProviderError('Invalid evidence exchange segment')
        if not isinstance(security_ids, (list, tuple)):
            raise ProviderError('Invalid evidence contract batch')
        ids = list(security_ids)
        if (not 1 <= len(ids) <= 14 or
                any(not isinstance(i, str) or not i.isascii() or not i.isdigit() or
                    len(i) > 10 or not 0 < int(i) <= 2147483647 or str(int(i)) != i for i in ids) or
                len(set(ids)) != len(ids)):
            raise ProviderError('Invalid evidence contract batch')
        payload = await self._post('marketfeed/quote', {segment: [int(i) for i in ids]})
        received = utcnow()
        data = payload.get('data') if isinstance(payload, dict) else None
        rows = data.get(segment) if isinstance(data, dict) else None
        if not isinstance(rows, dict):
            raise ProviderError('Evidence quotes unavailable')
        return [project_quote(rows.get(i), i, received) for i in ids]

    async def expiries(self, symbol):
        cfg = self._symbol_config(symbol)
        today = utcnow().astimezone(IST).date()
        async def load():
            payload = await self._post("optionchain/expirylist", {
                "UnderlyingScrip": int(cfg.security_id), "UnderlyingSeg": cfg.underlying_segment,
            })
            values = payload.get("data")
            if not isinstance(values, list):
                raise ProviderError("Dhan: unexpected expiry-list structure")
            try:
                return sorted({date.fromisoformat(value).isoformat() for value in values})
            except (ValueError, TypeError):
                raise ProviderError("Dhan: invalid expiry date in response") from None
        values = await self.cache.get(f"expiries:{cfg.symbol}:{today}", 3600, load)
        active = [value for value in values if value >= today.isoformat()]
        return active

    async def _resolve_expiry(self, cfg):
        active = await self.expiries(cfg.symbol)
        if cfg.expiry:
            if cfg.expiry not in active:
                raise ProviderError(f"DHAN_{cfg.symbol}_EXPIRY is not an active expiry; clear it for automatic selection")
            return cfg.expiry
        if not active:
            raise ProviderError(f"Dhan: no active expiry returned for {cfg.symbol}")
        return active[0]

    async def explorer_expiries(self, symbol):
        active = await self.expiries(symbol)
        configured = self._symbol_config(symbol).expiry
        # At most five choices per index: keeps all allowed chains within the cache.
        return sorted(set(active[:4] + ([configured] if configured in active else [])))

    async def option_chain(self, symbol, expiry=None):
        cfg = self._symbol_config(symbol)
        if expiry is None:
            expiry = await self._resolve_expiry(cfg)
        elif expiry not in await self.expiries(symbol):
            raise ProviderError("Select an active expiry returned by Dhan", status_code=400)
        async def load():
            payload = await self._post("optionchain", {
                "UnderlyingScrip": int(cfg.security_id), "UnderlyingSeg": cfg.underlying_segment, "Expiry": expiry,
            })
            return self.parse_chain(payload, cfg.symbol, expiry)
        return await self.chain_cache.get(f"chain:{symbol}:{expiry}", 3.1, load, error_ttl=3.1)

    @staticmethod
    def parse_chain(payload, symbol, expiry):
        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("oc"), dict):
            raise ProviderError("Dhan: unexpected option-chain structure")
        rows = []
        for strike, entry in data["oc"].items():
            if not isinstance(entry, dict):
                raise ProviderError("Dhan: invalid option-chain row")
            values = {}
            for side in ("ce", "pe"):
                leg = entry.get(side) or {}
                if not isinstance(leg, dict):
                    raise ProviderError("Dhan: invalid option leg")
                oi, prev = count(leg.get("oi")), count(leg.get("previous_oi"))
                greek = leg.get("greeks") or {}
                if not isinstance(greek, dict):
                    raise ProviderError("Dhan: invalid option Greeks")
                contract_id = count(leg.get("security_id"))
                values.update({
                    f"{side}_security_id": str(contract_id) if contract_id else None,
                    f"{side}_bid": number(leg.get("top_bid_price")),
                    f"{side}_ask": number(leg.get("top_ask_price")),
                    f"{side}_bid_quantity": count(leg.get("top_bid_quantity")),
                    f"{side}_ask_quantity": count(leg.get("top_ask_quantity")),
                    f"{side}_ltp": number(leg.get("last_price")), f"{side}_oi": oi,
                    f"{side}_previous_close": number(leg.get("previous_close_price")),
                    f"{side}_prev_oi": prev, f"{side}_oi_change": oi - prev if oi is not None and prev is not None else None,
                    f"{side}_volume": count(leg.get("volume")), f"{side}_iv": number(leg.get("implied_volatility")),
                    f"{side}_greeks": Greeks(**{key: number(greek.get(key)) for key in ("delta", "gamma", "theta", "vega")}),
                })
            strike_price = number(strike)
            if strike_price is None:
                raise ProviderError("Dhan: missing strike")
            rows.append(OptionRow(strike=strike_price, **values))
        return build_chain(symbol, expiry, number(data.get("last_price")), rows, utcnow())

    async def _quote(self, cfg):
        async def load():
            ids = [int(self._symbol_config(s).security_id) for s in self.supported_symbols()]
            ids = list(dict.fromkeys(ids + [21]))
            payload = await self._post("marketfeed/quote", {"IDX_I": ids})
            data = payload.get("data", {}).get("IDX_I", {})
            if not isinstance(data, dict):
                raise ProviderError("Dhan: unexpected quote structure")
            return data, utcnow()
        quotes, received = await self.cache.get("quotes", 1.1, load)
        quote = quotes.get(cfg.security_id)
        if not isinstance(quote, dict):
            raise ProviderError(f"Dhan: quote missing for {cfg.symbol}")
        ohlc = quote.get("ohlc") or {}
        spot = number(quote.get("last_price"))
        if spot is None or spot <= 0 or not isinstance(ohlc, dict):
            raise ProviderError("Dhan: invalid underlying quote")
        return Quote(
            spot=spot, prev_close=number(ohlc.get("close")) or None,
            open=number(ohlc.get("open")) or None, high=number(ohlc.get("high")) or None,
            low=number(ohlc.get("low")) or None,
            source_at=timestamp(quote.get("last_trade_time")), received_at=received,
        )

    async def informational_vix(self):
        return await self._quote(DhanSymbolConfig("INDIA VIX", "21", ""))

    async def _candles(self, cfg):
        today = utcnow().astimezone(IST).date()
        async def request(start):
            payload = await self._post("charts/intraday", {
                "securityId": cfg.security_id, "exchangeSegment": cfg.underlying_segment,
                "instrument": "INDEX", "interval": "1", "oi": False,
                # The historical endpoint treats the end date as exclusive.
                # Same-day timestamp bounds can return an empty session.
                "fromDate": start.isoformat(),
                "toDate": (today+timedelta(days=1)).isoformat(),
            })
            return self.parse_candles(payload)
        async def load():
            return await self.candle_archive.fetch(f'{cfg.underlying_segment}:{cfg.security_id}:INDEX:1',today,request)
        return await self.cache.get(f"candles:{cfg.symbol}:{today}", 60, load)

    async def _daily(self, cfg):
        today = utcnow().astimezone(IST).date()
        async def load():
            payload = await self._post("charts/historical", {
                "securityId": cfg.security_id, "exchangeSegment": "IDX_I", "instrument": "INDEX",
                "expiryCode": 0, "oi": False, "fromDate": (today-timedelta(days=30)).isoformat(),
                "toDate": today.isoformat(),
            })
            return [bar for bar in self.parse_candles(payload) if bar.time.astimezone(IST).date() < today]
        return await self.cache.get(f"daily:{cfg.symbol}:{today}", 3600, load, error_ttl=60)

    async def option_candles(self, symbol, security_id):
        today=utcnow().astimezone(IST).date()
        async def request(start):
            payload=await self._post("charts/intraday", {
                "securityId":security_id,"exchangeSegment":"BSE_FNO" if symbol=="SENSEX" else "NSE_FNO",
                "instrument":"OPTIDX","interval":"1","oi":False,
                "fromDate":start.isoformat(),"toDate":(today+timedelta(days=1)).isoformat()})
            return self.parse_candles(payload)
        async def load():
            return await self.candle_archive.fetch(f'{symbol}:{security_id}:OPTIDX:1',today,request)
        return await self.cache.get(f"option-candles:{symbol}:{security_id}:{today}",60,load,error_ttl=30)

    async def _rolling(self, cfg, side):
        today = utcnow().astimezone(IST).date()
        async def load():
            payload = await self._post("charts/rollingoption", {
                "securityId": int(cfg.security_id), "exchangeSegment": "BSE_FNO" if cfg.symbol == "SENSEX" else "NSE_FNO",
                "instrument": "OPTIDX", "interval": "5", "expiryFlag": "MONTH" if cfg.symbol == "BANKNIFTY" else "WEEK",
                "expiryCode": 1, "strike": "ATM", "drvOptionType": "CALL" if side == "ce" else "PUT",
                "requiredData": ["close", "iv", "oi", "strike", "spot"],
                "fromDate": (today-timedelta(days=30)).isoformat(), "toDate": today.isoformat(),
            })
            return self.parse_rolling(payload, side)
        return await self.cache.get(f"rolling:{cfg.symbol}:{side}:{today}", 3600, load, error_ttl=60)

    @staticmethod
    def parse_rolling(payload, side):
        data = payload.get("data", {}).get(side)
        if data is None:
            return []
        if not isinstance(data, dict) or not isinstance(data.get("timestamp"), list):
            raise ProviderError("Dhan: invalid rolling-options response")
        stamps = data["timestamp"]
        keys = ("strike", "spot", "close", "oi", "iv")
        for key in keys:
            if not isinstance(data.get(key), list) or len(data[key]) != len(stamps):
                raise ProviderError("Dhan: rolling-options columns have unequal lengths")
        result = {}
        for i, raw_time in enumerate(stamps):
            stamp = timestamp(raw_time)
            if stamp is None:
                raise ProviderError("Dhan: invalid rolling-options timestamp")
            result[stamp] = RollingPoint(time=stamp, **{
                key: count(data[key][i]) if key == "oi" else number(data[key][i]) for key in keys
            })
        return [result[key] for key in sorted(result)]

    async def history(self, symbol):
        cfg = self._symbol_config(symbol)
        results = await asyncio.gather(self._daily(cfg), self._rolling(cfg, "ce"), self._rolling(cfg, "pe"), return_exceptions=True)
        issues = []
        for i, label in enumerate(("Daily index history", "Rolling ATM call history", "Rolling ATM put history")):
            if isinstance(results[i], Exception):
                issues.append(f"{label} unavailable")
                results[i] = []
        return HistoryInputs(daily=results[0], calls=results[1], puts=results[2], issues=issues)

    @staticmethod
    def parse_candles(payload):
        # Direct REST returns columns at the top level; also tolerate a data wrapper.
        data = payload.get("data", payload)
        if not isinstance(data, dict):
            raise ProviderError("Dhan: unexpected candle structure")
        keys = ("timestamp", "open", "high", "low", "close")
        columns = [data.get(key) for key in keys]
        if any(not isinstance(column, list) for column in columns):
            raise ProviderError("Dhan: candle columns are missing")
        lengths = {len(column) for column in columns}
        if len(lengths) != 1:
            raise ProviderError("Dhan: candle columns have unequal lengths")
        volumes = data.get("volume")
        if volumes is None:
            volumes = [None] * len(columns[0])
        if not isinstance(volumes, list) or len(volumes) != len(columns[0]):
            raise ProviderError("Dhan: volume column has an unequal length")
        return normalize_candles([list(row) for row in zip(*columns, volumes)])

    async def debug_option_chain(self, symbol):
        cfg = self._symbol_config(symbol)
        chain = await self.option_chain(symbol)
        return {"symbol": symbol, "security_id": cfg.security_id, "underlying_segment": cfg.underlying_segment,
                "selected_expiry": chain.expiry, "row_count": len(chain.rows),
                "received_at": chain.received_at, "cache": self.cache.stats()}

    async def close(self):
        await self.stream_quality.close()
        await self.futures_recorder.close()
        await self.stream.close()
        await self.auth.close()
        await self.cache.close()
        await self.chain_cache.close()
        await self.http.close()

    def diagnostics(self):
        return dict(scope='since process start; not account-wide quota usage',
                    endpoints={k:dict(v) for k,v in self.request_metrics.items()},
                    candles=self.candle_archive.stats(),chain_cache=self.chain_cache.stats(),stream=self.stream.stats())
