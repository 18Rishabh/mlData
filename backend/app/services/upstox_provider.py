from __future__ import annotations
from datetime import datetime, timezone
import time
import httpx
from app.core.config import settings
from app.models.schemas import MarketSnapshot, OptionChainResponse, OptionRow
from app.services.indicators import ema, rsi, vwap
from app.services.upstox_market_data_v3 import UpstoxMarketDataV3Client


class UpstoxProvider:
    BASE = "https://api.upstox.com"

    def __init__(self):
        self._chain_cache: OptionChainResponse | None = None
        self._chain_cache_at = 0.0
        self._intraday_cache: tuple[list[list[float]], float] | None = None
        self._feed_client = UpstoxMarketDataV3Client(
            access_token=settings.upstox_access_token,
            instrument_key=settings.upstox_nifty_instrument_key,
            mode=settings.upstox_market_feed_mode,
        )

    def _headers(self):
        if not settings.upstox_access_token:
            raise RuntimeError("UPSTOX_ACCESS_TOKEN is missing")
        return {"Authorization": f"Bearer {settings.upstox_access_token}", "Accept": "application/json"}

    async def option_chain(self) -> OptionChainResponse:
        if self._chain_cache and (time.time() - self._chain_cache_at) < 3:
            return self._chain_cache
        if not settings.upstox_nifty_expiry:
            raise RuntimeError("UPSTOX_NIFTY_EXPIRY is required in live mode (YYYY-MM-DD)")
        params = {"instrument_key": settings.upstox_nifty_instrument_key, "expiry_date": settings.upstox_nifty_expiry}
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{self.BASE}/v2/option/chain", headers=self._headers(), params=params)
            r.raise_for_status()
            payload = r.json()["data"]
        rows=[]
        for x in payload:
            ce=x.get("call_options") or {}; pe=x.get("put_options") or {}
            cem=ce.get("market_data") or {}; pem=pe.get("market_data") or {}
            ceg=ce.get("option_greeks") or {}; peg=pe.get("option_greeks") or {}
            ce_oi=int(cem.get("oi") or 0); pe_oi=int(pem.get("oi") or 0)
            ce_prev=int(cem.get("prev_oi") or 0); pe_prev=int(pem.get("prev_oi") or 0)
            rows.append(OptionRow(
                strike=float(x["strike_price"]), ce_ltp=float(cem.get("ltp") or 0), ce_oi=ce_oi,
                ce_prev_oi=ce_prev, ce_oi_change=ce_oi-ce_prev, ce_volume=int(cem.get("volume") or 0), ce_iv=ceg.get("iv"),
                pe_ltp=float(pem.get("ltp") or 0), pe_oi=pe_oi, pe_prev_oi=pe_prev,
                pe_oi_change=pe_oi-pe_prev, pe_volume=int(pem.get("volume") or 0), pe_iv=peg.get("iv")
            ))
        spot=float(payload[0].get("underlying_spot_price") or 0) if payload else 0
        total_ce=sum(r.ce_oi for r in rows) or 1; total_pe=sum(r.pe_oi for r in rows)
        response = OptionChainResponse(symbol="NIFTY", expiry=settings.upstox_nifty_expiry, spot=spot,
            pcr=round(total_pe/total_ce,2), max_call_oi_strike=max(rows,key=lambda r:r.ce_oi).strike,
            max_put_oi_strike=max(rows,key=lambda r:r.pe_oi).strike, rows=rows)
        self._chain_cache = response
        self._chain_cache_at = time.time()
        return response

    async def market_snapshot(self) -> MarketSnapshot:
        chain = await self.option_chain()
        live = await self._feed_client.get_latest(timeout=6)
        candles = await self._intraday_candles()

        if live is None:
            fallback_error = self._feed_client.last_error or "Upstox Market Data Feed V3 did not yield a snapshot yet"
            if not candles:
                raise RuntimeError(fallback_error)
            spot = float(candles[-1][4])
            prev_close = float(candles[0][1] if len(candles) == 1 else candles[-2][4])
            updated_at = datetime.now(timezone.utc)
            live_open = spot
            live_high = max(c[2] for c in candles)
            live_low = min(c[3] for c in candles)
        else:
            spot = live.spot
            prev_close = live.prev_close or chain.spot or spot
            updated_at = live.updated_at
            live_open = live.open
            live_high = live.high
            live_low = live.low

        closes = [float(candle[4]) for candle in candles] if candles else [spot]
        highs = [float(candle[2]) for candle in candles] if candles else [live_high]
        lows = [float(candle[3]) for candle in candles] if candles else [live_low]
        volumes = [float(candle[5]) for candle in candles] if candles else [1.0]

        if candles:
            closes[-1] = spot
            highs[-1] = max(highs[-1], spot)
            lows[-1] = min(lows[-1], spot)
            live_open = float(candles[0][1]) if len(candles) == 1 else live_open
            live_high = max(max(highs), live_high)
            live_low = min(min(lows), live_low)

        vw = vwap(highs, lows, closes, volumes)
        e20 = ema(closes, 20)
        r14 = rsi(closes, 14)
        change = round(spot - prev_close, 2)
        change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0
        score = 0
        score += 25 if spot > vw else -25
        score += 20 if spot > e20 else -20
        score += 10 if r14 > 55 else (-10 if r14 < 45 else 0)
        regime = "BULLISH" if score >= 25 else "BEARISH" if score <= -25 else "NEUTRAL"

        return MarketSnapshot(
            symbol="NIFTY",
            spot=round(spot, 2),
            change=change,
            change_pct=change_pct,
            open=round(live_open, 2),
            high=round(live_high, 2),
            low=round(live_low, 2),
            prev_close=round(prev_close, 2),
            vwap=vw,
            ema20=e20,
            rsi14=r14,
            support=chain.max_put_oi_strike,
            resistance=chain.max_call_oi_strike,
            regime=regime,
            score=score,
            updated_at=updated_at,
        )

    async def _intraday_candles(self) -> list[list[float]]:
        if self._intraday_cache and (time.time() - self._intraday_cache[1]) < 60:
            return self._intraday_cache[0]

        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{self.BASE}/v3/historical-candle/intraday/{settings.upstox_nifty_instrument_key}/minutes/1",
                headers={**self._headers(), "Content-Type": "application/json"},
            )
            response.raise_for_status()
            payload = response.json().get("data", {}).get("candles", [])

        candles = [list(candle) for candle in reversed(payload)]
        self._intraday_cache = (candles, time.time())
        return candles
