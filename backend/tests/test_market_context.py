import asyncio
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from html import unescape
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest

import httpx
from app.services.market_context import MarketContext, eligible, slot, format_briefing
from app.services.nse_mcp import NseMcp

NOW = datetime(2026, 11, 4, 3, 15, tzinfo=timezone.utc)  # Wednesday08:45IST


def snapshot(now=NOW):
    return {'as_of': '2026-11-03', 'fetched_at': now.isoformat(), 'source_url': 'https://www.nseindia.com/nse-mcp',
            'stock_breadth': {'up': 10, 'down': 20, 'unchanged': 0, 'reading': 'broad decline'},
            'index_breadth': {'up': 20, 'down': 10, 'reading': 'broad advance'},
            'vix': {'level': 15, 'change_1d_pct': 0}, 'indices': [],
            'movers': {'gainers': [{'name': 'Nifty IT', 'percent': 0}]}, 'warnings': [], 'missing': ['bank']}


class BriefingRules(unittest.TestCase):
    def test_schedule_windows_and_weekends(self):
        self.assertEqual(slot(NOW), 'morning')
        self.assertIsNone(slot(NOW-timedelta(minutes=1)))
        self.assertIsNone(slot(NOW+timedelta(minutes=25)))
        self.assertEqual(slot(NOW.replace(hour=11, minute=0)), 'closing')
        self.assertIsNone(slot(NOW.replace(hour=14, minute=30)))
        self.assertIsNone(slot(NOW+timedelta(days=3)))

    def test_dated_eligibility_not_retrieval_time_alone(self):
        data = snapshot()
        self.assertTrue(eligible(data, 'morning', NOW))
        self.assertFalse(eligible(data, 'closing', NOW.replace(hour=11)))
        for field, value in [('as_of', '2026-11-04'), ('as_of', '2026-10-20'),
                             ('fetched_at', (NOW+timedelta(seconds=1)).isoformat()),
                             ('fetched_at', (NOW-timedelta(days=1)).isoformat()),
                             ('fetched_at', '2026-11-04T03:15:00')]:
            self.assertFalse(eligible({**data, field: value}, 'morning', NOW))

    def test_formatter_missing_zero_escape_and_utf16_budget(self):
        data = snapshot()
        text = format_briefing(data, 'morning')['text']
        self.assertIn('0 unchanged', text)
        self.assertIn('unknown unchanged', text)
        self.assertIn('+0.00%', text)
        self.assertIn('NIFTY / BANKNIFTY performance unavailable', text)
        self.assertIn('Partial coverage', text)
        data['warnings'] = ['<script>' + '\U0001f600'*600]*5
        data['movers']['gainers'][0]['name'] = '<unsafe>'
        text = format_briefing(data, 'morning')['text']
        self.assertIn('&lt;unsafe&gt;', text)
        self.assertNotIn('<script>', text)
        visible = unescape(re.sub('<[^>]+>', '', text))
        self.assertLessEqual(len(visible.encode('utf-16-le'))//2, 4000)
        self.assertIn('NSE data source', text)


class ContextWorker(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = SimpleNamespace(nse_context_enabled=True, nse_briefings_enabled=True,
            nse_context_db_path=str(Path(self.tmp.name)/'context.sqlite3'), news_telegram_enabled=True,
            news_telegram_bot_token='111:test', telegram_bot_token='222:test', news_telegram_chat_id='test-chat')
        self.calls = []
        self.fail_send = False
        def handler(request):
            self.calls.append(request)
            if self.fail_send:
                raise httpx.ReadTimeout('private diagnostic', request=request)
            return httpx.Response(200, json={'ok': True, 'result': {'message_id': 42}})
        self.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.provider = SimpleNamespace(fetch=self.fetch)
        self.fetches = 0
        self.fail_fetch = False
        self.worker = await self.make_worker()

    async def fetch(self, requested, now):
        self.fetches += 1
        if self.fail_fetch:
            raise ValueError('private remote error')
        return snapshot(now)

    async def make_worker(self):
        worker = MarketContext(self.config, client=self.client, provider=self.provider)
        await worker.start()
        worker.task.cancel()
        with suppress(asyncio.CancelledError):
            await worker.task
        return worker

    async def asyncTearDown(self):
        await self.worker.close()
        self.tmp.cleanup()

    async def test_persisted_delivery_not_resent_by_restart_or_second_owner(self):
        await self.worker.tick(NOW)
        self.assertEqual(len(self.calls), 1)
        other = await self.make_worker()
        await other.tick(NOW+timedelta(minutes=1))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.fetches, 1)
        self.assertEqual(other.status(NOW)['deliveries'][0]['status'], 'api_accepted')
        self.assertNotIn('test-chat', json.dumps(other.status(NOW)))

    async def test_unknown_transport_outcome_is_not_retried(self):
        self.fail_send = True
        await self.worker.tick(NOW)
        await self.worker.tick(NOW+timedelta(minutes=2))
        self.assertEqual(len(self.calls), 1)
        state = self.worker.status(NOW)
        self.assertEqual(state['deliveries'][0]['status'], 'transport_outcome_unknown')
        self.assertNotIn('private diagnostic', json.dumps(state))

    async def test_no_catch_up_or_closing_with_previous_date(self):
        await self.worker.tick(NOW+timedelta(minutes=30))
        await self.worker.tick(NOW.replace(hour=11, minute=0))
        self.assertEqual(len(self.calls), 0)

    async def test_closing_waits_for_same_day_then_sends_once(self):
        now = NOW.replace(hour=11, minute=0)
        data = snapshot(now)
        data['as_of'] = '2026-11-04'
        self.worker.data = data
        await self.worker.brief(now)
        await self.worker.brief(now+timedelta(minutes=1))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.worker.status(now)['deliveries'][0]['kind'], 'closing')

    async def test_failed_refresh_keeps_dated_cache_but_blocks_briefing(self):
        await self.worker.refresh(NOW-timedelta(minutes=16))
        self.fail_fetch = True
        await self.worker.tick(NOW)
        self.assertEqual(self.worker.status(NOW)['status'], 'cached_unavailable')
        self.assertEqual(self.worker.data['as_of'], '2026-11-03')
        self.assertEqual(len(self.calls), 0)

    async def test_persistent_fetch_spacing_and_api_cache_only(self):
        from app.api.routes import market_context
        await self.worker.refresh(NOW)
        other = await self.make_worker()
        await other.refresh(NOW+timedelta(seconds=1))
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(market_context=self.worker)))
        for _ in range(3):
            result = await market_context(request)
            self.assertEqual(result['data']['as_of'], '2026-11-03')
        self.assertEqual(self.fetches, 1)
        self.assertFalse(self.calls)

    async def test_telegram_disabled_does_not_disable_context(self):
        self.config.nse_briefings_enabled = False
        await self.worker.tick(NOW)
        self.assertEqual(self.worker.status(NOW)['status'], 'eod')
        self.assertFalse(self.calls)


class McpProtocol(unittest.IsolatedAsyncioTestCase):
    async def test_session_404_reinitializes_once_and_parses_sse(self):
        initializations = 0
        calls = 0
        def handler(request):
            nonlocal initializations, calls
            msg = json.loads(request.content)
            if msg['method'] == 'initialize':
                initializations += 1
                return httpx.Response(200, headers={'mcp-session-id': 'session'}, json={'id': 1, 'result': {'protocolVersion': '2024-11-05'}})
            if msg['method'] == 'notifications/initialized':
                return httpx.Response(404)  # Public endpoint can still accept the tool call.
            calls += 1
            if calls == 1:
                return httpx.Response(404)
            result = {'id': 2, 'result': {'content': [{'type': 'text', 'text': '{"date":"2026-11-03"}'}]}}
            return httpx.Response(200, headers={'content-type': 'text/event-stream'}, text='data: '+json.dumps(result)+'\n\n')
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            data = await NseMcp(client).call('get_market_mood', {'date': '2026-11-03'})
        self.assertEqual(data['date'], '2026-11-03')
        self.assertEqual((initializations, calls), (2, 2))

    async def test_bounded_404_and_error_and_response_size(self):
        for response in [httpx.Response(404), httpx.Response(200, content=b'x'*600001),
                         httpx.Response(200, json={'id': 99, 'result': {}})]:
            count = 0
            def handler(request):
                nonlocal count
                count += 1
                return response
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                with self.assertRaises(Exception):
                    await NseMcp(client).call('get_market_mood', {})
            self.assertLessEqual(count, 2)

    async def test_projection_drops_mismatched_dates_and_unverified_periods(self):
        provider = NseMcp(None)
        async def call(tool, args):
            if tool == 'get_market_mood':
                return {'date': '2026-11-03', 'stock_breadth': {'up': 0, 'down': 5}, 'india_vix': {'level': float('nan')}}
            if tool == 'get_index_movers':
                return {'date': '2026-11-02', 'gainers': [{'index': 'Wrong date', 'return_pct': 9}]}
            return {'index': args['indexName'] if args['indexName']=='Nifty 50' else 'Wrong index', 'date': '2026-11-03', 'close': 10, 'returns': {'1D': {'return_pct': 0}, '1W': {'return_pct': 5}}}
        provider.call = call
        data = await provider.fetch('2026-11-04', NOW)
        self.assertEqual(data['stock_breadth']['up'], 0)
        self.assertIsNone(data['stock_breadth']['unchanged'])
        self.assertIsNone(data['vix']['level'])
        self.assertEqual(data['movers']['gainers'], [])
        self.assertIn('movers', data['missing'])
        self.assertIn('bank', data['missing'])
        self.assertEqual(len(data['indices']), 1)
        self.assertEqual(data['indices'][0]['returns'], {'1D': {'percent': 0, 'base_date': None}})

    async def test_partial_provider_error_and_future_date_fail_closed(self):
        provider = NseMcp(None)
        async def call(tool, args):
            if tool == 'get_market_mood':
                return {'date': '2026-11-05', 'stock_breadth': {'up': 1}}
            raise ValueError('no data')
        provider.call = call
        with self.assertRaises(ValueError):
            await provider.fetch('2026-11-04', NOW)
