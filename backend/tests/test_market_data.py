import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.analysis_engine import analyze, build_alerts
from app.services.broker_http import BrokerHTTP
from app.services.cache import AsyncTTLCache, RequestPacer
from app.services.dashboard import DashboardService
from app.services.dhan_provider import DhanProvider
from app.services.indicators import ema, rsi, vwap
from app.services.market_data import IST, ProviderError, normalize_candles, timestamp, utcnow
from app.services.mock_provider import MockMarketProvider
from app.services.upstox_provider import UpstoxProvider
from app.services.upstox_market_data_v3 import UpstoxMarketDataV3Client
from app.services import upstox_market_data_v3_pb2 as proto

NOW = datetime(2026, 9, 18, 5, 0, 30, tzinfo=timezone.utc)


def config(**overrides):
    return Settings(_env_file=None, broker_provider="mock", dhan_client_id="test-client",
                    dhan_access_token="test-token", dhan_nifty_security_id="13",
                    dhan_banknifty_security_id="25", dhan_nifty_expiry="",
                    dhan_banknifty_expiry="", **overrides)


def chain_payload():
    return {"status": "success", "data": {"last_price": 25000, "oc": {
        "25000.000000": {
            "ce": {"last_price": 120, "oi": 1000, "previous_oi": 900, "volume": 10,
                   "implied_volatility": 14, "greeks": {"delta": 0.5, "gamma": 0.001, "theta": -10, "vega": 9}},
            "pe": {"last_price": 110, "oi": 1200, "previous_oi": 1000, "volume": 12},
        },
        "24950.000000": {
            "ce": {"last_price": 140, "oi": 500},
            "pe": {"last_price": 90, "oi": 800},
        },
    }}}


def candle_payload(now=NOW):
    minute = now.replace(second=0, microsecond=0)
    return {"timestamp": [int((minute - timedelta(minutes=30-i)).timestamp()) for i in range(30)],
            "open": [25000+i for i in range(30)], "high": [25005+i for i in range(30)],
            "low": [24995+i for i in range(30)], "close": [25001+i for i in range(30)],
            "volume": [0]*30}


class IndicatorTests(unittest.TestCase):
    def test_wilder_reference(self):
        prices = [44.34,44.09,44.15,43.61,44.33,44.83,45.10,45.42,45.84,46.08,45.89,46.03,45.61,46.28,46.28]
        self.assertEqual(rsi(prices), 70.46)
        self.assertEqual(rsi(prices+[46.00]), 66.25)

    def test_flat_and_insufficient_history(self):
        self.assertEqual(rsi([10]*20), 50)
        self.assertIsNone(rsi([10]*14))
        self.assertIsNone(ema([10]*19,20))
        self.assertEqual(ema([10]*20,20),10)

    def test_zero_or_missing_volume_is_unavailable(self):
        self.assertIsNone(vwap([11],[9],[10],[0]))
        self.assertIsNone(vwap([11],[9],[10],[None]))
        self.assertEqual(vwap([11],[9],[10],[2]),10)

    def test_timestamps_use_ist_and_reject_sentinel(self):
        self.assertEqual(timestamp("18/09/2026 10:30:30"), NOW)
        self.assertIsNone(timestamp("01/01/1980 00:00:00"))
        self.assertIsNone(timestamp("invalid"))

    def test_candles_sort_deduplicate_and_reject_bad_ohlc(self):
        stamp = int(NOW.timestamp())
        rows = [[stamp,10,12,9,11,0], [stamp-60,9,11,8,10,0], [stamp,10,13,9,12,0]]
        candles = normalize_candles(rows)
        self.assertEqual(len(candles),2)
        self.assertEqual(candles[-1].close,12)
        with self.assertRaises(ProviderError):
            normalize_candles([[stamp,10,9,8,11,0]])

    def test_dhan_columnar_and_wrapped_candles(self):
        payload = candle_payload()
        self.assertEqual(len(DhanProvider.parse_candles(payload)),30)
        self.assertEqual(len(DhanProvider.parse_candles({"data":payload})),30)
        payload["close"].pop()
        with self.assertRaises(ProviderError):
            DhanProvider.parse_candles(payload)

    def test_option_missing_previous_oi_is_not_zero(self):
        chain = DhanProvider.parse_chain(chain_payload(),"NIFTY","2026-09-22")
        self.assertEqual(chain.rows[0].strike,24950)
        self.assertIsNone(chain.rows[0].ce_oi_change)
        self.assertEqual(chain.rows[1].ce_oi_change,100)
        self.assertEqual(chain.rows[1].ce_greeks.delta,0.5)
        self.assertEqual(chain.pcr,1.333)

    def test_missing_or_zero_call_oi_does_not_fabricate_pcr(self):
        payload=chain_payload()
        for row in payload["data"]["oc"].values():
            row["ce"]["oi"]=0
        self.assertIsNone(DhanProvider.parse_chain(payload,"NIFTY","2026-09-22").pcr)
        payload["data"]["oc"]["25000.000000"]["ce"]["oi"]="NaN"
        with self.assertRaises(ProviderError):
            DhanProvider.parse_chain(payload,"NIFTY","2026-09-22")


class CacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_pacer_spaces_concurrent_request_starts(self):
        pacer = RequestPacer(0.21)
        times = iter([100.0, 100.0, 100.01, 100.21])
        with patch("app.services.cache.time.monotonic", side_effect=lambda: next(times)), patch("app.services.cache.asyncio.sleep", new_callable=AsyncMock) as sleep:
            await pacer.wait()
            await pacer.wait()
            self.assertAlmostEqual(sleep.await_args.args[0], 0.20, places=5)

    async def test_fifty_concurrent_requests_share_one_operation(self):
        cache=AsyncTTLCache()
        calls=0
        async def fetch():
            nonlocal calls
            calls+=1
            await asyncio.sleep(0.01)
            return "result"
        result=await asyncio.gather(*(cache.get("key",10,fetch) for _ in range(50)))
        self.assertEqual(calls,1)
        self.assertEqual(result,["result"]*50)
        self.assertEqual(cache.stats()["shared"],49)
        await cache.close()

    async def test_failure_cooldown_prevents_retry_storm(self):
        cache=AsyncTTLCache()
        fetch=AsyncMock(side_effect=ProviderError("rate limited",retry_after=30))
        results=await asyncio.gather(*(cache.get("key",3,fetch) for _ in range(10)),return_exceptions=True)
        self.assertTrue(all(isinstance(value,ProviderError) for value in results))
        with self.assertRaises(ProviderError):
            await cache.get("key",3,fetch)
        self.assertEqual(fetch.await_count,1)
        await cache.close()

    async def test_caller_cancellation_does_not_cancel_shared_work(self):
        cache=AsyncTTLCache()
        release=asyncio.Event()
        async def fetch():
            await release.wait()
            return 7
        first=asyncio.create_task(cache.get("key",3,fetch))
        await asyncio.sleep(0)
        second=asyncio.create_task(cache.get("key",3,fetch))
        first.cancel()
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await first
        self.assertEqual(await second,7)
        await cache.close()


class DhanTests(unittest.IsolatedAsyncioTestCase):
    async def test_requests_segments_expiries_quotes_and_cadence(self):
        calls=Counter()
        bodies=[]
        def handler(request):
            calls[request.url.path]+=1
            body=json.loads(request.content)
            bodies.append((request.url.path,body))
            if request.url.path.endswith("expirylist"):
                self.assertEqual(body["UnderlyingSeg"],"IDX_I")
                return httpx.Response(200,json={"data":["2026-09-24","2026-09-17","2026-09-22"],"status":"success"})
            if request.url.path.endswith("optionchain"):
                self.assertEqual(body["UnderlyingSeg"],"IDX_I")
                self.assertEqual(body["Expiry"],"2026-09-22")
                return httpx.Response(200,json=chain_payload())
            if request.url.path.endswith("quote"):
                self.assertEqual(body,{"IDX_I":[13,25,51,21]})
                quote={"last_price":25000,"last_trade_time":"18/09/2026 10:30:30",
                       "depth":{"buy":[{"price":999}]},
                       "ohlc":{"open":24900,"high":25100,"low":24800,"close":24950}}
                return httpx.Response(200,json={"data":{"IDX_I":{"13":quote,"25":quote}},"status":"success"})
            self.assertEqual(body["instrument"],"INDEX")
            self.assertEqual(body["exchangeSegment"],"IDX_I")
            return httpx.Response(200,json=candle_payload())
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fixture/v2/")
        provider=DhanProvider(config(),client=client)
        with patch("app.services.dhan_provider.utcnow",return_value=NOW):
            data=await provider.fetch("NIFTY")
            await asyncio.gather(*(provider.option_chain("NIFTY") for _ in range(20)))
            await provider._quote(provider._symbol_config("BANKNIFTY"))
        self.assertEqual(calls["/v2/optionchain"],1)
        self.assertEqual(calls["/v2/marketfeed/quote"],1)
        self.assertEqual(data.quote.spot,25000)
        self.assertEqual(data.quote.prev_close,24950)
        self.assertEqual(len(data.candles),30)
        self.assertEqual(data.quote.source_at,NOW)
        await provider.close()

    async def test_expired_configured_expiry_rejected(self):
        cfg=config()
        cfg.dhan_nifty_expiry="2020-01-01"
        client=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"data":["2026-09-22"]})),base_url="https://fixture/")
        provider=DhanProvider(cfg,client)
        with patch("app.services.dhan_provider.utcnow",return_value=NOW):
            with self.assertRaisesRegex(ProviderError,"not an active expiry"):
                await provider.option_chain("NIFTY")
        await provider.close()

    async def test_failure_does_not_expose_response_body(self):
        client=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(401,json={"errorCode":"DH-901","errorMessage":"test-private-token"})),base_url="https://fixture/")
        transport=BrokerHTTP("Dhan","",{},client)
        with self.assertRaises(ProviderError) as captured:
            await transport.request("POST","optionchain",json={})
        self.assertIn("401",str(captured.exception))
        self.assertIn("DH-901",str(captured.exception))
        self.assertNotIn("test-private-token",str(captured.exception))
        await transport.close()


class AnalysisTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with patch("app.services.mock_provider.utcnow",return_value=NOW):
            self.inputs=await MockMarketProvider().fetch("NIFTY")

    async def test_mock_is_coherent_and_has_no_index_vwap(self):
        market,quality=analyze(self.inputs,NOW)
        self.assertEqual(quality.status,"mock")
        self.assertEqual(market.spot,self.inputs.chain.spot)
        self.assertIsNone(market.vwap)
        self.assertLessEqual(abs(market.score),60)

    async def test_stale_quote_suppresses_score_and_directional_alerts(self):
        self.inputs.quote.source_at=NOW-timedelta(seconds=16)
        market,quality=analyze(self.inputs,NOW)
        self.assertEqual(quality.status,"stale")
        self.assertIsNone(market.score)
        self.assertEqual(build_alerts(market,self.inputs.chain,quality).items[0].title,"Assessment withheld")

    async def test_unknown_timestamp_and_missing_history(self):
        self.inputs.quote.source_at=None
        self.inputs.candles=[]
        market,quality=analyze(self.inputs,NOW)
        self.assertEqual(quality.status,"degraded")
        self.assertIsNone(market.ema20)
        self.assertIsNone(market.rsi14)
        self.assertIsNone(market.score)

    async def test_gap_and_future_quote_are_not_usable(self):
        self.inputs.candles.pop(-3)
        self.inputs.quote.source_at=NOW+timedelta(minutes=1)
        market,quality=analyze(self.inputs,NOW)
        self.assertFalse(quality.usable_for_analysis)
        self.assertTrue(any("gap" in message for message in quality.issues))
        self.assertIsNone(market.score)

    async def test_inputs_are_not_mutated(self):
        before=self.inputs.model_dump()
        analyze(self.inputs,NOW)
        self.assertEqual(self.inputs.model_dump(),before)

    async def test_dashboard_cached_input_still_ages(self):
        provider=MockMarketProvider()
        provider.fetch=AsyncMock(return_value=self.inputs)
        service=DashboardService(provider,"mock")
        with patch("app.services.dashboard.utcnow",return_value=NOW):
            first=await service.get("NIFTY")
        with patch("app.services.dashboard.utcnow",return_value=NOW+timedelta(seconds=30)):
            second=await service.get("NIFTY")
        self.assertEqual(first.snapshot_id,second.snapshot_id)
        self.assertEqual(second.quality.status,"stale")
        self.assertEqual(provider.fetch.await_count,1)
        await service.close()


class UpstoxTests(unittest.IsolatedAsyncioTestCase):
    async def test_rest_chain_preserves_missing_oi_and_greeks(self):
        calls = Counter()
        def handler(request):
            calls[request.url.path] += 1
            if request.url.path.endswith("contract"):
                return httpx.Response(200, json={"data": [{"expiry": "2026-09-22"}]})
            return httpx.Response(200, json={"data": [{
                "strike_price": 25000, "underlying_spot_price": 25001,
                "call_options": {"market_data": {"ltp": 100, "oi": 1000}, "option_greeks": {"iv": 15, "delta": 0.5}},
                "put_options": {"market_data": {"ltp": 90, "oi": 1200, "prev_oi": 1100}},
            }]})
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://fixture/")
        provider = UpstoxProvider(config(upstox_access_token="test"), client)
        with patch("app.services.upstox_provider.utcnow", return_value=NOW):
            results = await asyncio.gather(*(provider.option_chain("NIFTY") for _ in range(10)))
        self.assertEqual(calls["/v2/option/chain"], 1)
        self.assertIsNone(results[0].rows[0].ce_oi_change)
        self.assertEqual(results[0].rows[0].ce_greeks.delta, 0.5)
        self.assertEqual(results[0].pcr, 1.2)
        await provider.close()

    async def test_protobuf_quote_retains_source_time(self):
        feed=UpstoxMarketDataV3Client("test","NSE_INDEX|Nifty 50")
        message=proto.FeedResponse()
        message.currentTs=int(NOW.timestamp()*1000)
        full=message.feeds["NSE_INDEX|Nifty 50"].fullFeed.indexFF
        full.ltpc.ltp=25000
        full.ltpc.cp=24900
        full.ltpc.ltt=int((NOW-timedelta(seconds=30)).timestamp()*1000)
        feed._apply_message(message)
        self.assertEqual(feed._latest.updated_at,NOW-timedelta(seconds=30))
        self.assertEqual(feed._latest.spot,25000)
        self.assertIsNotNone(feed.received_at)
        full.ltpc.ltt = int((NOW-timedelta(minutes=1)).timestamp()*1000)
        full.ltpc.ltp = 24000
        feed._apply_message(message)
        self.assertEqual(feed._latest.spot,25000)
        await feed.close()

    async def test_no_stream_does_not_fabricate_live_quote(self):
        cfg=config(upstox_access_token="test")
        provider=UpstoxProvider(cfg)
        provider.option_chain=AsyncMock(return_value=DhanProvider.parse_chain(chain_payload(),"NIFTY","2026-09-22"))
        provider._candles=AsyncMock(return_value=DhanProvider.parse_candles(candle_payload()))
        feed=AsyncMock()
        feed.get_latest.return_value=None
        feed.last_error="stream unavailable"
        provider.feeds["NIFTY"]=feed
        with self.assertRaisesRegex(ProviderError,"stream unavailable"):
            await provider.fetch("NIFTY")
        await provider.close()


class ApiTests(unittest.TestCase):
    def test_sensex_overview_and_unavailable_session_history(self):
        with TestClient(create_app(config(),MockMarketProvider())) as client:
            response=client.get("/api/v1/dashboard/SENSEX")
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()["market"]["symbol"],"SENSEX")
            self.assertEqual(len(response.json()["research"]["frames"]),3)
            self.assertEqual({r["symbol"] for r in client.get("/api/v1/overview").json()},{"NIFTY","BANKNIFTY","SENSEX"})
            history=client.get("/api/v1/history/SENSEX").json()
            self.assertEqual(len(history["days"]),0)
            self.assertTrue(history["issues"])

    def test_snapshot_legacy_routes_health_and_unknown_symbol(self):
        with TestClient(create_app(config(),MockMarketProvider())) as client:
            snapshot=client.get("/api/v1/dashboard/nifty")
            self.assertEqual(snapshot.status_code,200)
            result=snapshot.json()
            self.assertEqual(result["quality"]["status"],"mock")
            self.assertEqual(client.get("/api/v1/market/NIFTY").json(),result["market"])
            self.assertEqual(client.get("/api/v1/options/NIFTY").json(),result["options"])
            self.assertEqual(client.get("/api/v1/alerts/NIFTY").json(),result["alerts"])
            self.assertEqual(client.get("/api/v1/dashboard/UNKNOWN").status_code,404)
            self.assertEqual(client.get("/api/v1/ready/NIFTY").status_code,200)
            self.assertEqual(client.get("/api/v1/health").json()["scope"],"process_liveness")
            self.assertEqual(client.get("/api/v1/diagnostics").json()["refresh_count"],1)

    def test_provider_failure_does_not_return_mock(self):
        provider=MockMarketProvider()
        provider.fetch=AsyncMock(side_effect=ProviderError("Live auth failed"))
        with TestClient(create_app(config(),provider)) as client:
            response=client.get("/api/v1/dashboard/NIFTY")
            self.assertEqual(response.status_code,502)
            self.assertEqual(response.json(),{"detail":"Live auth failed"})

    def test_readiness_fails_when_quality_is_missing(self):
        provider=MockMarketProvider()
        original=provider.fetch
        async def missing(symbol):
            data=await original(symbol)
            data.quote.source_at=None
            return data
        provider.fetch=missing
        with TestClient(create_app(config(),provider)) as client:
            self.assertEqual(client.get("/api/v1/ready/NIFTY").status_code,503)


if __name__ == "__main__":
    unittest.main()
