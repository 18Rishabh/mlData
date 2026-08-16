from __future__ import annotations
from datetime import datetime, timezone
import math, random
from app.models.schemas import MarketSnapshot, OptionChainResponse, OptionRow
from app.services.indicators import ema, rsi, vwap


class MockMarketProvider:
    def __init__(self):
        self.base = 24980.0

    async def market_snapshot(self) -> MarketSnapshot:
        closes = [self.base + math.sin(i / 4) * 22 + i * 0.9 for i in range(40)]
        closes[-1] += random.uniform(-8, 8)
        highs = [x + random.uniform(3, 10) for x in closes]
        lows = [x - random.uniform(3, 10) for x in closes]
        vols = [random.randint(8000, 25000) for _ in closes]
        spot = round(closes[-1], 2)
        vw = vwap(highs, lows, closes, vols)
        e20 = ema(closes, 20)
        r14 = rsi(closes, 14)
        score = 0
        score += 25 if spot > vw else -25
        score += 20 if spot > e20 else -20
        score += 10 if r14 > 55 else (-10 if r14 < 45 else 0)
        regime = "BULLISH" if score >= 25 else "BEARISH" if score <= -25 else "NEUTRAL"
        prev = 24950.0
        return MarketSnapshot(
            spot=spot, change=round(spot-prev,2), change_pct=round((spot-prev)/prev*100,2),
            open=24960.0, high=round(max(highs),2), low=round(min(lows),2), prev_close=prev,
            vwap=vw, ema20=e20, rsi14=r14, support=24900.0, resistance=25050.0,
            regime=regime, score=score, updated_at=datetime.now(timezone.utc)
        )

    async def option_chain(self) -> OptionChainResponse:
        snap = await self.market_snapshot()
        atm = round(snap.spot / 50) * 50
        rows = []
        for strike in range(int(atm - 250), int(atm + 251), 50):
            distance = abs(strike - snap.spot)
            ce_oi = int(1_200_000 + max(0, 250-distance)*6200 + random.randint(-120000,120000))
            pe_oi = int(1_250_000 + max(0, 250-distance)*5900 + random.randint(-120000,120000))
            ce_prev = max(1, ce_oi-random.randint(-140000,180000))
            pe_prev = max(1, pe_oi-random.randint(-140000,180000))
            rows.append(OptionRow(
                strike=float(strike), ce_ltp=round(max(4, snap.spot-strike)+70*math.exp(-distance/180),2),
                ce_oi=ce_oi, ce_prev_oi=ce_prev, ce_oi_change=ce_oi-ce_prev, ce_volume=random.randint(50000,350000), ce_iv=round(random.uniform(11,18),2),
                pe_ltp=round(max(4, strike-snap.spot)+70*math.exp(-distance/180),2),
                pe_oi=pe_oi, pe_prev_oi=pe_prev, pe_oi_change=pe_oi-pe_prev, pe_volume=random.randint(50000,350000), pe_iv=round(random.uniform(11,18),2)
            ))
        total_ce = sum(r.ce_oi for r in rows)
        total_pe = sum(r.pe_oi for r in rows)
        return OptionChainResponse(
            expiry="MOCK-WEEKLY", spot=snap.spot, pcr=round(total_pe/total_ce,2),
            max_call_oi_strike=max(rows,key=lambda r:r.ce_oi).strike,
            max_put_oi_strike=max(rows,key=lambda r:r.pe_oi).strike, rows=rows
        )
