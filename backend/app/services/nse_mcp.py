"""Bounded, read-only NSE MCP access. No user-selected tools or endpoints."""
import json
import math
import asyncio
from datetime import date
from app.services.market_data import utcnow

URL = 'https://mcp.nseindia.in/bhavcopy/cm/mcp'
SOURCE = 'https://www.nseindia.com/nse-mcp'


def number(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None


def text(value, limit=120):
    return ' '.join(value.split())[:limit] if isinstance(value, str) else None


def day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


class NseMcp:
    def __init__(self, client):
        self.client = client

    async def post(self, message, headers=None):
        async with self.client.stream('POST', URL, json=message,
                headers={'Accept': 'application/json, text/event-stream', **(headers or {})}, timeout=10) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > 600_000:
                    raise ValueError('NSE response too large')
            if message['method'] == 'notifications/initialized':
                return {}, dict(response.headers)
            raw = data.decode('utf-8')
            if 'text/event-stream' in response.headers.get('content-type', ''):
                messages = [json.loads(line[5:].strip()) for line in raw.splitlines() if line.startswith('data:')]
                result = next(m for m in messages if m.get('id') == message['id'])
            else:
                result = json.loads(raw)
            if not isinstance(result, dict) or result.get('id') != message['id'] or 'error' in result:
                raise ValueError('Invalid MCP response')
            return result, dict(response.headers)

    async def call(self, tool, arguments):
        if tool not in ('get_market_mood', 'get_index_movers', 'get_index_performance'):
            raise ValueError('Unsupported context tool')
        # Public server sometimes returns "Session not found". Reinitialize once
        # on HTTP404 only; never retry Telegram delivery or loop indefinitely.
        import httpx
        for attempt in range(2):
            try:
                init, response_headers = await self.post({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                    'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                               'clientInfo': {'name': 'IndexDeskContext', 'version': '1.0'}}})
                protocol = init['result']['protocolVersion']
                headers = {'MCP-Protocol-Version': protocol}
                if response_headers.get('mcp-session-id'):
                    headers['Mcp-Session-Id'] = response_headers['mcp-session-id']
                try:
                    await self.post({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, headers)
                except httpx.HTTPStatusError as exc:
                    # This public endpoint can reject the notification while the
                    # same session still serves tools. One read-only call must
                    # validate it; a failing call follows the bounded reinit path.
                    if exc.response.status_code != 404:
                        raise
                result, _ = await self.post({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                    'params': {'name': tool, 'arguments': arguments}}, headers)
                body = result['result']
                if body.get('isError'):
                    raise ValueError('NSE tool unavailable')
                blocks = body.get('content', [])
                raw = next(b['text'] for b in blocks if b.get('type') == 'text')
                value = json.loads(raw)
                if not isinstance(value, dict) or value.get('error'):
                    raise ValueError('NSE tool unavailable')
                return value
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 404 or attempt:
                    raise

    async def fetch(self, requested, now):
        calls = [('mood', 'get_market_mood', {'date': requested}),
                 ('movers', 'get_index_movers', {'date': requested, 'period': '1D', 'n': 3, 'scope': 'equity'}),
                 ('nifty', 'get_index_performance', {'indexName': 'Nifty 50', 'date': requested}),
                 ('bank', 'get_index_performance', {'indexName': 'Nifty Bank', 'date': requested})]
        results, missing = {}, []
        for key, tool, args in calls:
            try:
                async with asyncio.timeout(25):
                    results[key] = await self.call(tool, args)
            except Exception:
                missing.append(key)  # Never retain request URLs, sessions or remote errors.
        mood = results.get('mood', {})
        effective = day(mood.get('date'))
        if not effective or effective > requested:
            raise ValueError('Dated NSE market mood unavailable')
        valid = {}
        warnings = []
        for key, value in results.items():
            if day(value.get('date')) != effective:
                missing.append(key)
                continue
            valid[key] = value
            notes = value.get('warnings')
            notes = notes if isinstance(notes, list) else []
            for warning in [value.get('warning'), *notes]:
                if text(warning):
                    warnings.append(text(warning))
        output = {'as_of': effective, 'fetched_at': utcnow().isoformat(), 'source_url': SOURCE,
                  'missing': sorted(set(missing)), 'warnings': warnings[:5], 'indices': [], 'movers': {}}
        for name in ('stock_breadth', 'index_breadth'):
            value = mood.get(name) or {}
            output[name] = {k: value[k] if type(value.get(k)) is int and 0 <= value[k] <= 1_000_000 else None
                            for k in ('up', 'down', 'unchanged')}
            p = number(value.get('up_pct'))
            output[name]['up_pct'] = p if p is not None and 0 <= p <= 100 else None
            output[name]['reading'] = value.get('reading') if value.get('reading') in ('broad advance', 'mixed', 'broad decline') else None
        vix = mood.get('india_vix') or {}
        output['vix'] = {k: number(vix.get(k)) for k in ('level', 'change_1d_pct')}
        if output['vix']['level'] is not None and output['vix']['level'] <= 0:
            output['vix']['level'] = None
        for key in ('nifty', 'bank'):
            value = valid.get(key)
            if not value:
                continue
            expected = 'nifty 50' if key == 'nifty' else 'nifty bank'
            if (text(value.get('index')) or '').casefold() != expected:
                output['missing'] = sorted(set(output['missing'] + [key]))
                continue
            returns = value.get('returns') or {}
            periods = {}
            for period in ('1D', '1W', '1M'):
                row = returns.get(period) or {}
                base = day(row.get('base_date'))
                # Longer-period figures are omitted without a checkable base date.
                if number(row.get('return_pct')) is not None and (period == '1D' or base and base <= effective):
                    periods[period] = {'percent': number(row['return_pct']), 'base_date': base}
            output['indices'].append({'name': 'NIFTY 50' if key == 'nifty' else 'NIFTY BANK',
                                      'close': number(value.get('close')), 'returns': periods})
        for direction in ('gainers', 'losers'):
            output['movers'][direction] = [{'name': text(r.get('index')), 'percent': number(r.get('return_pct'))}
                for r in (valid.get('movers', {}).get(direction) or [])[:3]
                if isinstance(r, dict) and text(r.get('index')) and number(r.get('return_pct')) is not None]
        if not any(number(output[name].get('up')) is not None for name in ('stock_breadth', 'index_breadth')):
            raise ValueError('NSE breadth unavailable')
        return output
