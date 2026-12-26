"""Read-only MCP tools for ChatGPT.

This deliberately exposes the existing dashboard service instead of creating a
second Dhan client.  It has no order, account-write, or token-management tools.
"""

import hmac
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from app.core.config import Settings, settings
from app.services.market_data import ProviderError


router = APIRouter()

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_SYMBOLS = ("NIFTY", "BANKNIFTY", "SENSEX")


def _tools() -> list[dict[str, Any]]:
    return [
        {
            "name": "get_market_snapshot",
            "description": (
                "Use this for a fresh read-only snapshot of NIFTY, BANKNIFTY, or SENSEX. "
                "Returns quote, freshness, option summary, and observed indicators. "
                "Never places or modifies orders."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {"symbol": {"type": "string", "enum": list(SUPPORTED_SYMBOLS), "default": "NIFTY"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "get_option_chain",
            "description": (
                "Use this for the current read-only option chain for NIFTY, BANKNIFTY, or SENSEX. "
                "Returns CE/PE LTP, OI, change in OI, volume, IV, bid/ask and Greeks. "
                "By default returns strikes around spot; set full_chain true when the complete chain is required. "
                "Missing values remain null and are not interpreted as zero."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "enum": list(SUPPORTED_SYMBOLS), "default": "NIFTY"},
                    "expiry": {"type": "string", "description": "Optional active expiry in YYYY-MM-DD format."},
                    "strike_count": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
                    "full_chain": {"type": "boolean", "default": False},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "analyze_market",
            "description": (
                "Use this to explain the current market using the existing closed-bar, freshness-aware analysis. "
                "Return evidence, data-quality status, conditions and concerns; do not present it as a guaranteed prediction "
                "or an instruction to place a live order."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {"symbol": {"type": "string", "enum": list(SUPPORTED_SYMBOLS), "default": "NIFTY"}},
                "additionalProperties": False,
            },
        },
        {
            "name": "get_historical_candles",
            "description": (
                "Use this for the latest closed candles already fetched by the dashboard. "
                "These are observations, not tick-by-tick data, and incomplete or missing data is preserved."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "enum": list(SUPPORTED_SYMBOLS), "default": "NIFTY"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 300, "default": 60},
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "get_nse_market_context",
            "description": (
                "Use this for the latest cached NSE end-of-day market context: breadth, India VIX, "
                "NIFTY 50 and NIFTY BANK returns, and leading/lagging indices. "
                "This is informational EOD context, not a live quote, news sentiment, forecast, or order instruction. "
                "Missing fields remain unavailable."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    ]


def _symbol(arguments: dict[str, Any]) -> str:
    value = arguments.get("symbol", "NIFTY")
    if value not in SUPPORTED_SYMBOLS:
        raise ValueError("Choose NIFTY, BANKNIFTY or SENSEX")
    return value


def _result(value: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": _json(value)}], "isError": False}


def _json(value: Any) -> str:
    import json
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _compact_snapshot(snapshot) -> dict[str, Any]:
    data = snapshot.model_dump(mode="json")
    research = data.get("research") or {}
    return {
        "symbol": data["market"]["symbol"],
        "provider": data.get("provider"),
        "generated_at": data.get("generated_at"),
        "market": data.get("market"),
        "quality": data.get("quality"),
        "option_summary": {
            key: data.get("options", {}).get(key)
            for key in ("symbol", "expiry", "spot", "pcr", "max_call_oi_strike", "max_put_oi_strike", "received_at", "source_at", "oi_change_basis")
        },
        "analysis": {
            key: research.get(key)
            for key in ("market_view", "buying_watch", "daily_regime", "setups", "scenarios", "notes")
            if key in research
        },
        "order_execution": False,
        "note": "Read-only market observation; not a live order or guaranteed forecast.",
    }


async def _call_tool(request: Request, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "get_nse_market_context":
        context = getattr(request.app.state, "market_context", None)
        if context is None:
            raise RuntimeError("NSE market context is not configured")
        status = context.status()
        data = status.get("data")
        return {
            "status": status.get("status"),
            "enabled": bool(status.get("enabled")),
            "as_of": data.get("as_of") if isinstance(data, dict) else None,
            "fetched_at": data.get("fetched_at") if isinstance(data, dict) else None,
            "missing": data.get("missing", []) if isinstance(data, dict) else ["snapshot"],
            "warnings": data.get("warnings", []) if isinstance(data, dict) else [],
            "stock_breadth": data.get("stock_breadth") if isinstance(data, dict) else None,
            "index_breadth": data.get("index_breadth") if isinstance(data, dict) else None,
            "vix": data.get("vix") if isinstance(data, dict) else None,
            "indices": data.get("indices", []) if isinstance(data, dict) else [],
            "movers": data.get("movers", {}) if isinstance(data, dict) else {},
            "source_url": status.get("source_url"),
            "order_execution": False,
            "note": "Cached NSE end-of-day research context; not live market data or a guaranteed forecast.",
        }
    dashboard = getattr(request.app.state, "dashboard", None)
    if dashboard is None:
        raise RuntimeError("Market service is not ready")
    symbol = _symbol(arguments)

    if name in ("get_market_snapshot", "analyze_market"):
        snapshot = await dashboard.get(symbol)
        return _compact_snapshot(snapshot)

    if name == "get_option_chain":
        provider = dashboard.provider
        expiry = arguments.get("expiry") or None
        if expiry and not isinstance(expiry, str):
            raise ValueError("expiry must be YYYY-MM-DD text")
        if not hasattr(provider, "option_chain"):
            raise RuntimeError("The configured provider does not expose a live option chain")
        chain = await provider.option_chain(symbol, expiry=expiry)
        data = chain.model_dump(mode="json")
        if not arguments.get("full_chain", False):
            count = int(arguments.get("strike_count", 10))
            rows = data.get("rows", [])
            rows.sort(key=lambda row: abs(float(row["strike"]) - float(data["spot"])))
            data["rows"] = sorted(rows[:count * 2 + 1], key=lambda row: row["strike"])
            data["returned_strikes"] = len(data["rows"])
            data["selection"] = "nearest strikes around current spot"
        else:
            data["selection"] = "full chain"
        data["order_execution"] = False
        return data

    if name == "get_historical_candles":
        snapshot = await dashboard.get(symbol)
        limit = int(arguments.get("limit", 60))
        # Candle data is intentionally sourced from the dashboard snapshot and
        # not fetched through a new unaudited broker path.
        raw = (await dashboard._refresh(symbol))[0].candles[-limit:]
        return {"symbol": symbol, "candles": [item.model_dump(mode="json") for item in raw],
                "count": len(raw), "note": "Latest provider candles; closed-bar status depends on source quality."}

    raise ValueError("Unsupported read-only market tool")


def _authorized(request: Request, config: Settings) -> bool:
    if config.mcp_allow_unauthenticated and not config.mcp_bearer_token:
        return True
    expected = config.mcp_bearer_token
    if not expected:
        return False
    value = request.headers.get("authorization", "")
    supplied = value[7:] if value.lower().startswith("bearer ") else ""
    return bool(supplied) and hmac.compare_digest(supplied, expected)


@router.post("/mcp")
async def mcp(request: Request):
    config = getattr(request.app.state, "config", settings)
    if not _authorized(request, config):
        return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON"}}, status_code=400)
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return JSONResponse({"jsonrpc": "2.0", "id": body.get("id") if isinstance(body, dict) else None,
                             "error": {"code": -32600, "message": "Invalid JSON-RPC request"}}, status_code=400)
    request_id = body.get("id")
    method = body.get("method")
    if method == "notifications/initialized":
        return Response(status_code=202)
    if method == "initialize":
        return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "index-desk-readonly", "version": "1.0.0"},
            "instructions": "Read-only Dhan market analysis. No order placement, modification or cancellation is available.",
        }})
    if method == "tools/list":
        return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": {"tools": _tools()}})
    if method == "tools/call":
        params = body.get("params") or {}
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            value = await _call_tool(request, name, arguments)
            return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": _result(value)})
        except (ValueError, TypeError, ProviderError) as exc:
            return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": str(exc)}], "isError": True}}, status_code=200)
        except Exception:
            return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": "Market data is temporarily unavailable."}], "isError": True}}, status_code=200)
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}, status_code=404)
