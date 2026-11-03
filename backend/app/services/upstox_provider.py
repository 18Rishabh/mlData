import asyncio
from datetime import date
from urllib.parse import quote as urlquote
from app.core.config import Settings, settings
from app.models.schemas import Greeks, MarketInputs, OptionRow, Quote
from app.services.broker_http import BrokerHTTP
from app.services.cache import AsyncTTLCache
from app.services.market_data import IST, ProviderError, build_chain, count, normalize_candles, number, utcnow
from app.services.upstox_market_data_v3 import UpstoxMarketDataV3Client


class UpstoxProvider:
    def __init__(self, config: Settings = settings, client=None):
        self.config = config
        self.cache = AsyncTTLCache()
        self.http = BrokerHTTP("Upstox", "https://api.upstox.com/", {
            "Authorization": f"Bearer {config.upstox_access_token}", "Accept": "application/json",
        }, client=client)
        self.feeds = {}

    def supported_symbols(self):
        return [symbol for symbol in ("NIFTY", "BANKNIFTY", "SENSEX") if self._config(symbol)[0]]

    def _config(self, symbol):
        if symbol not in ("NIFTY", "BANKNIFTY", "SENSEX"):
            raise ProviderError("Unsupported index")
        prefix = f"upstox_{symbol.lower()}"
        return getattr(self.config, f"{prefix}_instrument_key"), getattr(self.config, f"{prefix}_expiry")

    async def _get(self, path, **kwargs):
        if not self.config.upstox_access_token:
            raise ProviderError("UPSTOX_ACCESS_TOKEN is required")
        return await self.http.request("GET", path, **kwargs)

    async def _expiry(self, symbol):
        instrument, configured = self._config(symbol)
        today = utcnow().astimezone(IST).date().isoformat()
        async def load():
            payload = await self._get("v2/option/contract", params={"instrument_key": instrument})
            try:
                return sorted({date.fromisoformat(row["expiry"]).isoformat() for row in payload["data"]})
            except (KeyError, TypeError, ValueError):
                raise ProviderError("Upstox: invalid option-contract response") from None
        values = await self.cache.get(f"expiries:{symbol}:{today}", 3600, load)
        active = [value for value in values if value >= today]
        if configured:
            if configured not in active:
                raise ProviderError(f"UPSTOX_{symbol}_EXPIRY is not active; clear it for automatic selection")
            return configured
        if not active:
            raise ProviderError(f"Upstox: no active expiry returned for {symbol}")
        return active[0]

    async def option_chain(self, symbol):
        async def load():
            instrument, _ = self._config(symbol)
            expiry = await self._expiry(symbol)
            payload = await self._get("v2/option/chain", params={"instrument_key": instrument, "expiry_date": expiry})
            data = payload.get("data")
            if not isinstance(data, list) or not data:
                raise ProviderError("Upstox: option chain is empty")
            rows = []
            for entry in data:
                values = {}
                for side, name in (("ce", "call_options"), ("pe", "put_options")):
                    leg = entry.get(name) or {}
                    market, greek = leg.get("market_data") or {}, leg.get("option_greeks") or {}
                    oi, prev = count(market.get("oi")), count(market.get("prev_oi"))
                    values.update({
                        f"{side}_ltp": number(market.get("ltp")), f"{side}_oi": oi,
                        f"{side}_prev_oi": prev, f"{side}_oi_change": oi - prev if oi is not None and prev is not None else None,
                        f"{side}_volume": count(market.get("volume")), f"{side}_iv": number(greek.get("iv")),
                        f"{side}_greeks": Greeks(**{key: number(greek.get(key)) for key in ("delta", "gamma", "theta", "vega")}),
                    })
                strike = number(entry.get("strike_price"))
                if strike is None:
                    raise ProviderError("Upstox: strike is missing")
                rows.append(OptionRow(strike=strike, **values))
            return build_chain(symbol, expiry, number(data[0].get("underlying_spot_price")), rows, utcnow())
        return await self.cache.get(f"chain:{symbol}", 3.1, load)

    async def _candles(self, symbol):
        instrument, _ = self._config(symbol)
        today = utcnow().astimezone(IST).date()
        async def load():
            payload = await self._get(f"v3/historical-candle/intraday/{urlquote(instrument, safe='')}/minutes/1")
            rows = payload.get("data", {}).get("candles")
            if not isinstance(rows, list):
                raise ProviderError("Upstox: unexpected candle structure")
            return normalize_candles(rows)
        return await self.cache.get(f"candles:{symbol}:{today}", 60, load)

    async def fetch(self, symbol):
        if not self.config.upstox_access_token:
            raise ProviderError("UPSTOX_ACCESS_TOKEN is required")
        instrument, _ = self._config(symbol)
        if symbol not in self.feeds:
            self.feeds[symbol] = UpstoxMarketDataV3Client(
                self.config.upstox_access_token, instrument, self.config.upstox_market_feed_mode,
            )
        feed = self.feeds[symbol]
        chain, candles, live = await asyncio.gather(
            self.option_chain(symbol), self._candles(symbol), feed.get_latest(), return_exceptions=True,
        )
        if isinstance(chain, Exception):
            raise chain
        issues = []
        if isinstance(candles, Exception):
            issues.append(str(candles) if isinstance(candles, ProviderError) else "Candle history unavailable")
            candles = []
        if isinstance(live, Exception) or live is None:
            # No invented daily change or candle-close-as-live-price fallback.
            raise ProviderError(feed.last_error or "Upstox stream has not delivered a quote")
        if feed.last_error:
            issues.append(feed.last_error)
        quote = Quote(
            spot=live.spot, prev_close=live.prev_close or None, open=live.open or None,
            high=live.high or None, low=live.low or None, source_at=live.updated_at,
            received_at=feed.received_at or utcnow(),
        )
        return MarketInputs(quote=quote, chain=chain, candles=candles, issues=issues)

    async def close(self):
        await self.cache.close()
        await asyncio.gather(*(feed.close() for feed in self.feeds.values()))
        await self.http.close()
