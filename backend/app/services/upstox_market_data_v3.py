from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx
import websockets

from app.services import upstox_market_data_v3_pb2


@dataclass(slots=True)
class LiveMarketState:
    instrument_key: str
    mode: str
    spot: float
    prev_close: float
    open: float
    high: float
    low: float
    interval_open: float | None
    interval_high: float | None
    interval_low: float | None
    interval_close: float | None
    interval_volume: float | None
    traded_volume: float | None
    updated_at: datetime
    market_status: str | None = None


class UpstoxMarketDataV3Client:
    def __init__(self, access_token: str, instrument_key: str, mode: str = "full"):
        self.access_token = access_token
        self.instrument_key = instrument_key
        self.mode = mode
        self._lock = threading.Lock()
        self._started = False
        self._ready = threading.Event()
        self._latest: LiveMarketState | None = None
        self._last_error: str | None = None

    @property
    def last_error(self) -> str | None:
        return self._last_error

    async def get_latest(self, timeout: float = 6.0) -> LiveMarketState | None:
        self.ensure_started()
        if self._latest is not None:
            return self._latest
        await asyncio.to_thread(self._ready.wait, timeout)
        return self._latest

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return
            thread = threading.Thread(target=self._run_forever, daemon=True, name="upstox-market-data-v3")
            thread.start()
            self._started = True

    def _run_forever(self) -> None:
        asyncio.run(self._connection_loop())

    async def _connection_loop(self) -> None:
        backoff = 1.0
        while True:
            try:
                authorized_uri = await self._fetch_authorized_uri()
                await self._consume_feed(authorized_uri)
                backoff = 1.0
            except Exception as exc:
                self._last_error = str(exc)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 15.0)

    async def _fetch_authorized_uri(self) -> str:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }
        async with httpx.AsyncClient(timeout=15) as client:
            for endpoint in (
                "https://api.upstox.com/v3/feed/market-data-feed/authorize",
                "https://api.upstox.com/v2/feed/market-data-feed/authorize",
            ):
                response = await client.get(endpoint, headers=headers)
                if response.status_code == 404:
                    continue
                response.raise_for_status()
                payload = response.json()
                uri = payload.get("data", {}).get("authorized_redirect_uri")
                if not uri:
                    raise RuntimeError("Upstox authorize response did not include authorized_redirect_uri")
                return uri
        raise RuntimeError("Upstox Market Data Feed V3 authorize endpoint was not available")

    async def _consume_feed(self, authorized_uri: str) -> None:
        async with websockets.connect(authorized_uri, ping_interval=20, ping_timeout=20, max_size=None) as ws:
            request = {
                "guid": str(uuid.uuid4()),
                "method": "sub",
                "data": {
                    "mode": self.mode,
                    "instrumentKeys": [self.instrument_key],
                },
            }
            await ws.send(json.dumps(request).encode("utf-8"))
            async for message in ws:
                payload = self._decode_message(message)
                self._apply_message(payload)

    def _decode_message(self, message: bytes | str) -> upstox_market_data_v3_pb2.FeedResponse:
        if isinstance(message, str):
            message = message.encode("utf-8")
        feed_response = upstox_market_data_v3_pb2.FeedResponse()
        feed_response.ParseFromString(message)
        return feed_response

    def _apply_message(self, payload: upstox_market_data_v3_pb2.FeedResponse) -> None:
        if payload.marketInfo.segmentStatus:
            status = payload.marketInfo.segmentStatus.get("NSE_INDEX")
            if status is not None and self._latest is not None:
                self._latest.market_status = upstox_market_data_v3_pb2.MarketStatus.Name(status)

        feed = payload.feeds.get(self.instrument_key)
        if feed is None:
            return

        feed_kind = feed.WhichOneof("FeedUnion")
        if feed_kind == "ltpc":
            ltpc = feed.ltpc
            state = LiveMarketState(
                instrument_key=self.instrument_key,
                mode=self.mode,
                spot=float(ltpc.ltp),
                prev_close=float(ltpc.cp),
                open=float(ltpc.cp),
                high=float(ltpc.ltp),
                low=float(ltpc.ltp),
                interval_open=None,
                interval_high=None,
                interval_low=None,
                interval_close=float(ltpc.ltp),
                interval_volume=None,
                traded_volume=None,
                updated_at=self._ts_to_dt(payload.currentTs or ltpc.ltt),
            )
            self._latest = state
            self._ready.set()
            return

        if feed_kind == "firstLevelWithGreeks":
            first = feed.firstLevelWithGreeks
            state = LiveMarketState(
                instrument_key=self.instrument_key,
                mode=self.mode,
                spot=float(first.ltpc.ltp),
                prev_close=float(first.ltpc.cp),
                open=float(first.ltpc.cp),
                high=float(first.ltpc.ltp),
                low=float(first.ltpc.ltp),
                interval_open=None,
                interval_high=None,
                interval_low=None,
                interval_close=float(first.ltpc.ltp),
                interval_volume=None,
                traded_volume=float(first.vtt),
                updated_at=self._ts_to_dt(payload.currentTs or first.ltpc.ltt),
            )
            self._latest = state
            self._ready.set()
            return

        if feed_kind != "fullFeed":
            return

        full_kind = feed.fullFeed.WhichOneof("FullFeedUnion")
        if full_kind == "indexFF":
            state = self._state_from_index_feed(feed.fullFeed.indexFF, payload.currentTs)
        elif full_kind == "marketFF":
            state = self._state_from_market_feed(feed.fullFeed.marketFF, payload.currentTs)
        else:
            return
        self._latest = state
        self._ready.set()

    def _state_from_index_feed(self, full_feed: upstox_market_data_v3_pb2.IndexFullFeed, current_ts: int) -> LiveMarketState:
        ltpc = full_feed.ltpc
        ohlc_map = {entry.interval: entry for entry in full_feed.marketOHLC.ohlc}
        daily = ohlc_map.get("1d")
        intraday = ohlc_map.get("I1")
        return LiveMarketState(
            instrument_key=self.instrument_key,
            mode=self.mode,
            spot=float(ltpc.ltp),
            prev_close=float(ltpc.cp),
            open=float(daily.open if daily else ltpc.cp),
            high=float(daily.high if daily else ltpc.ltp),
            low=float(daily.low if daily else ltpc.ltp),
            interval_open=float(intraday.open) if intraday else None,
            interval_high=float(intraday.high) if intraday else None,
            interval_low=float(intraday.low) if intraday else None,
            interval_close=float(intraday.close) if intraday else float(ltpc.ltp),
            interval_volume=float(intraday.vol) if intraday else None,
            traded_volume=None,
            updated_at=self._ts_to_dt(current_ts or ltpc.ltt),
        )

    def _state_from_market_feed(self, full_feed: upstox_market_data_v3_pb2.MarketFullFeed, current_ts: int) -> LiveMarketState:
        ltpc = full_feed.ltpc
        ohlc_map = {entry.interval: entry for entry in full_feed.marketOHLC.ohlc}
        daily = ohlc_map.get("1d")
        intraday = ohlc_map.get("I1")
        return LiveMarketState(
            instrument_key=self.instrument_key,
            mode=self.mode,
            spot=float(ltpc.ltp),
            prev_close=float(ltpc.cp),
            open=float(daily.open if daily else ltpc.cp),
            high=float(daily.high if daily else ltpc.ltp),
            low=float(daily.low if daily else ltpc.ltp),
            interval_open=float(intraday.open) if intraday else None,
            interval_high=float(intraday.high) if intraday else None,
            interval_low=float(intraday.low) if intraday else None,
            interval_close=float(intraday.close) if intraday else float(ltpc.ltp),
            interval_volume=float(intraday.vol) if intraday else None,
            traded_volume=float(full_feed.vtt),
            updated_at=self._ts_to_dt(current_ts or ltpc.ltt),
        )

    def _ts_to_dt(self, timestamp_ms: int) -> datetime:
        if not timestamp_ms:
            return datetime.now(timezone.utc)
        return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
