import asyncio
import json
import unittest
from types import SimpleNamespace

import httpx

from app.api.mcp_routes import _authorized, _call_tool, _tools
from app.core.config import Settings
from app.main import create_app


class McpRouteHelpersTests(unittest.TestCase):
    def test_tools_are_read_only_and_have_no_order_tool(self):
        tools = _tools()
        names = {tool["name"] for tool in tools}
        self.assertIn("get_option_chain", names)
        self.assertIn("analyze_market", names)
        self.assertIn("get_nse_market_context", names)
        self.assertNotIn("place_order", names)
        self.assertNotIn("modify_order", names)
        self.assertNotIn("cancel_order", names)

    def test_authorization_requires_bearer_token(self):
        config = Settings(mcp_bearer_token="secret-value")
        self.assertFalse(_authorized(SimpleNamespace(headers={}), config))
        self.assertFalse(_authorized(SimpleNamespace(headers={"authorization": "Bearer wrong"}), config))
        self.assertTrue(_authorized(SimpleNamespace(headers={"authorization": "Bearer secret-value"}), config))

    def test_unauthenticated_mode_requires_explicit_opt_in(self):
        request = SimpleNamespace(headers={})
        self.assertFalse(_authorized(request, Settings()))
        self.assertTrue(_authorized(request, Settings(mcp_allow_unauthenticated=True)))


class McpNseContextTests(unittest.IsolatedAsyncioTestCase):
    async def test_nse_context_returns_cached_safe_fields(self):
        context = SimpleNamespace(status=lambda: {
            "status": "eod",
            "enabled": True,
            "source_url": "https://www.nseindia.com/nse-mcp",
            "data": {
                "as_of": "2026-12-24",
                "fetched_at": "2026-12-24T12:00:00+00:00",
                "missing": [],
                "warnings": [],
                "stock_breadth": {"up": 100, "down": 50, "unchanged": 10},
                "index_breadth": {"up": 8, "down": 4, "unchanged": 1},
                "vix": {"level": 13.2, "change_1d_pct": -1.0},
                "indices": [{"name": "NIFTY 50", "close": 24000}],
                "movers": {"gainers": [], "losers": []},
            },
        })
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(market_context=context)))
        result = await _call_tool(request, "get_nse_market_context", {})
        self.assertEqual(result["as_of"], "2026-12-24")
        self.assertEqual(result["stock_breadth"]["up"], 100)
        self.assertFalse(result["order_execution"])
        self.assertNotIn("DHAN_ACCESS_TOKEN", json.dumps(result))


class McpProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_json_rpc_initialize_and_tool_discovery_are_authenticated(self):
        config = Settings(
            broker_provider="mock",
            data_mode="mock",
            mcp_bearer_token="test-mcp-token",
            notifications_enabled=False,
            snapshot_db_path="",
        )
        app = create_app(config=config)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            unauthenticated = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            self.assertEqual(unauthenticated.status_code, 401)

            headers = {"Authorization": "Bearer test-mcp-token"}
            initialized = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {}
            })
            self.assertEqual(initialized.status_code, 200)
            self.assertEqual(initialized.json()["result"]["serverInfo"]["name"], "index-desk-readonly")

            listed = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}
            })
            self.assertEqual(listed.status_code, 200)
            names = {tool["name"] for tool in listed.json()["result"]["tools"]}
            self.assertEqual(len(names), 5)
            self.assertIn("get_nse_market_context", names)


if __name__ == "__main__":
    unittest.main()
