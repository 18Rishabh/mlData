"""Deterministic five-second mock batches. Never used as a live-provider fallback."""
import math
import random
from datetime import timedelta

from app.models.schemas import Candle, Greeks, MarketInputs, OptionRow, Quote
from app.services.market_data import build_chain, utcnow


class MockMarketProvider:
    def supported_symbols(self):
        return ["NIFTY", "BANKNIFTY", "SENSEX"]

    async def fetch(self, symbol):
        if symbol not in self.supported_symbols():
            raise ValueError("Unsupported index")
        now = utcnow()
        base, step = {"NIFTY": (24980.0, 50), "BANKNIFTY": (55320.0, 100), "SENSEX": (81200.0, 100)}[symbol]
        rng = random.Random(f"{symbol}:{int(now.timestamp()) // 5}")
        minute = now.replace(second=0, microsecond=0)
        candles = []
        for index in range(60):
            close = base + math.sin(index / 5) * 20 + index * 0.9
            candles.append(Candle(
                time=minute - timedelta(minutes=60 - index), open=close - 1,
                high=close + 5, low=close - 5, close=close, volume=None,
            ))
        spot = round(candles[-1].close + rng.uniform(-2, 2), 2)
        atm = round(spot / step) * step
        rows = []
        for strike in range(int(atm - 5 * step), int(atm + 5 * step + 1), step):
            values = {}
            for side, delta in (("ce", 0.5), ("pe", -0.5)):
                oi = rng.randint(500000, 2500000)
                prev = oi - rng.randint(-100000, 150000)
                values.update({
                    f"{side}_ltp": round(70 + abs(spot - strike) * 0.2, 2),
                    f"{side}_oi": oi, f"{side}_prev_oi": prev, f"{side}_oi_change": oi - prev,
                    f"{side}_volume": rng.randint(50000, 350000), f"{side}_iv": round(rng.uniform(11, 18), 2),
                    f"{side}_greeks": Greeks(delta=delta, gamma=0.001, theta=-12, vega=10),
                })
            rows.append(OptionRow(strike=strike, **values))
        chain = build_chain(symbol, "MOCK", spot, rows, now)
        quote = Quote(spot=spot, prev_close=base-30, open=base, high=max(c.high for c in candles),
                      low=min(c.low for c in candles), source_at=now, received_at=now)
        return MarketInputs(quote=quote, chain=chain, candles=candles, simulated=True)

    async def close(self):
        pass
