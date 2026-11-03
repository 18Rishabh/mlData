import asyncio
import csv
import io
import unittest
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.contract_metadata import ContractMetadata, add_record, matching_lot
from app.services.dhan_provider import DhanProvider
from app.services.market_data import ProviderError
from app.services.mock_provider import MockMarketProvider
from tests.test_market_data import NOW, chain_payload, config


def record(**changes):
    row = dict(EXCH_ID="NSE", SEGMENT="D", SECURITY_ID="123", INSTRUMENT="OPTIDX",
               UNDERLYING_SYMBOL="NIFTY", LOT_SIZE="75.0", SM_EXPIRY_DATE="2026-09-22",
               STRIKE_PRICE="25000.0000", OPTION_TYPE="CE")
    return {**row, **changes}


def csv_payload(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(record()))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def chain():
    result = DhanProvider.parse_chain(chain_payload(), "NIFTY", "2026-09-22")
    result.rows[1].ce_security_id = "123"
    result.rows[1].pe_security_id = "124"
    return result


class MetadataTests(unittest.IsolatedAsyncioTestCase):
    def test_identity_requires_every_contract_field_and_exchange(self):
        records = {}
        add_record(records, record())
        self.assertEqual(matching_lot(records, "NIFTY", "2026-09-22", 25000, "ce", "123"), 75)
        for symbol, expiry, strike, side, identity in [
                ("BANKNIFTY", "2026-09-22", 25000, "ce", "123"),
                ("SENSEX", "2026-09-22", 25000, "ce", "123"),
                ("NIFTY", "2026-09-29", 25000, "ce", "123"),
                ("NIFTY", "2026-09-22", 25050, "ce", "123"),
                ("NIFTY", "2026-09-22", 25000, "pe", "123"),
                ("NIFTY", "2026-09-22", 25000, "ce", "999")]:
            self.assertIsNone(matching_lot(records, symbol, expiry, strike, side, identity))

    def test_invalid_lots_and_conflicting_duplicates_are_not_verified(self):
        for value in ["0", "-1", "75.5", "NaN", "Infinity", "", "100001"]:
            records = {}
            add_record(records, record(LOT_SIZE=value))
            self.assertIsNone(records[("NSE", "123")])
        records = {}
        for value in ["75", "75", "50", "75"]:
            add_record(records, record(LOT_SIZE=value))
        self.assertIsNone(records[("NSE", "123")])

    async def test_public_load_coalesces_matches_sides_and_preserves_cached_chain(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(200, text=csv_payload([record(), record(SECURITY_ID="124", OPTION_TYPE="PE")]))
        metadata = ContractMetadata(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        original = chain()
        with patch("app.services.contract_metadata.utcnow", return_value=NOW):
            results = await asyncio.gather(*(metadata.enrich(original) for _ in range(10)))
        self.assertEqual(len(requests), 1)
        self.assertNotIn("access-token", requests[0].headers)
        self.assertNotIn("client-id", requests[0].headers)
        self.assertIsNone(original.rows[1].ce_lot_size)
        self.assertEqual(results[0]["options"].rows[1].ce_lot_size, 75)
        self.assertEqual(results[0]["options"].rows[1].pe_lot_size, 75)
        self.assertIsNone(results[0]["options"].rows[0].ce_lot_size)
        await metadata.close()

    async def test_failure_has_cooldown_and_never_exposes_body(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(500, text="private fixture body")
        metadata = ContractMetadata(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        with patch("app.services.contract_metadata.utcnow", return_value=NOW):
            result = await metadata.enrich(chain())
            await metadata.enrich(chain())
        self.assertEqual(len(requests), 1)
        self.assertIsNone(result["metadata_at"])
        self.assertNotIn("private", result["metadata_error"])
        self.assertIsNone(result["options"].rows[1].ce_lot_size)
        await metadata.close()

    async def test_stale_metadata_or_different_ist_day_cannot_size_lots(self):
        metadata = ContractMetadata()
        for fetched in [NOW-timedelta(hours=2), NOW-timedelta(days=1)]:
            records = {}
            add_record(records, record())
            metadata.cache.get = AsyncMock(return_value=(records, fetched))
            with patch("app.services.contract_metadata.utcnow", return_value=NOW):
                result = await metadata.enrich(chain())
            self.assertIsNone(result["metadata_at"])
            self.assertIsNone(result["options"].rows[1].ce_lot_size)
        await metadata.close()

    async def test_bad_schema_and_bad_rows_withhold_metadata(self):
        for text in ["bad,header\n1,2\n", csv_payload([record()])+"too,few,columns\n"]:
            metadata = ContractMetadata(httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=text))))
            result = await metadata.enrich(chain())
            self.assertIsNotNone(result["metadata_error"])
            await metadata.close()


class ExplorerProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_expiry_has_separate_cache_and_does_not_change_monitoring(self):
        calls = []
        def handler(request):
            import json
            if request.url.path.endswith("expirylist"):
                return httpx.Response(200, json={"data": ["2026-09-22", "2026-09-29"]})
            calls.append(json.loads(request.content)["Expiry"])
            return httpx.Response(200, json=chain_payload())
        provider = DhanProvider(config(), httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://fixture/"))
        with patch("app.services.dhan_provider.utcnow", return_value=NOW):
            values = await asyncio.gather(provider.option_chain("NIFTY"), provider.option_chain("NIFTY", "2026-09-22"), provider.option_chain("NIFTY", "2026-09-29"))
            self.assertEqual([v.expiry for v in values], ["2026-09-22", "2026-09-22", "2026-09-29"])
            self.assertCountEqual(calls, ["2026-09-22", "2026-09-29"])
            self.assertEqual((await provider.option_chain("NIFTY")).expiry, "2026-09-22")
            with self.assertRaises(ProviderError):
                await provider.option_chain("NIFTY", "2020-01-01")
        await provider.close()

    async def test_explorer_choices_bounded_without_dropping_configured_expiry(self):
        provider = DhanProvider(config())
        provider.expiries = AsyncMock(return_value=["2026-09-22", "2026-09-29", "2026-10-06", "2026-10-13", "2026-10-20", "2026-10-27"])
        provider.config.dhan_nifty_expiry = "2026-10-27"
        self.assertEqual(len(await provider.explorer_expiries("NIFTY")), 5)
        self.assertIn("2026-10-27", await provider.explorer_expiries("NIFTY"))
        await provider.close()


class ExplorerRoutes(unittest.TestCase):
    def test_invalid_choice_is_rejected_and_errors_are_sanitized(self):
        provider = MockMarketProvider()
        provider.explorer_expiries = AsyncMock(return_value=["2026-09-22"])
        provider.option_chain = AsyncMock(return_value=chain())
        app = create_app(config(notifications_enabled=False, snapshot_db_path=""), provider)
        with TestClient(app) as client:
            app.state.contract_metadata.enrich = AsyncMock(return_value={"options": chain(), "metadata_at": NOW, "metadata_error": None})
            self.assertEqual(client.get("/api/v1/option-expiries/nifty").json()["expiries"], ["2026-09-22"])
            self.assertEqual(client.get("/api/v1/option-explorer/NIFTY?expiry=wrong").status_code, 400)
            provider.option_chain.assert_not_awaited()
            self.assertEqual(client.get("/api/v1/option-explorer/NIFTY?expiry=2026-09-22").status_code, 200)
            provider.option_chain.side_effect = RuntimeError("private error content")
            response = client.get("/api/v1/option-explorer/NIFTY?expiry=2026-09-22")
            self.assertEqual(response.status_code, 502)
            self.assertNotIn("private", response.text)

    def test_unsupported_provider_is_explicit(self):
        with TestClient(create_app(config(notifications_enabled=False, snapshot_db_path=""), MockMarketProvider())) as client:
            self.assertEqual(client.get("/api/v1/option-expiries/NIFTY").status_code, 400)
