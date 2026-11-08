"""Offline regressions for master-fetch amplification and paper admission."""
import asyncio
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

import httpx

from app.services.equity_data import EquityData
from app.services.market_data import IST


NOW = datetime(2026, 11, 5, 10, tzinfo=IST)
HEADER = 'EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,SERIES,ISIN,SYMBOL_NAME\n'
MASTER = HEADER + 'NSE,E,11536,EQUITY,EQ,INE467B01029,TCS\nNSE,E,1594,EQUITY,EQ,INE009A01021,INFY\n'


class RefreshSecurityTests(unittest.IsolatedAsyncioTestCase):
    def source(self, transport):
        provider = type('Provider', (), {'_post': None})()
        return EquityData(provider, 'dhan', httpx.AsyncClient(transport=httpx.MockTransport(transport)))

    async def test_distinct_watchlists_share_master_even_after_cache_churn(self):
        calls = []
        async def transport(request):
            calls.append(request.url.path)
            await asyncio.sleep(0)
            return httpx.Response(200, text=MASTER)
        source = self.source(transport)
        try:
            with patch('app.services.equity_data.utcnow', return_value=NOW):
                tcs, infy, missing = await asyncio.gather(
                    source.identities(['TCS']), source.identities(['INFY']), source.identities(['ABSENT']))
                self.assertEqual(tcs['TCS']['security_id'], '11536')
                self.assertEqual(infy['INFY']['security_id'], '1594')
                self.assertEqual(missing, {})
                self.assertEqual(tcs['TCS']['master_sha256'], infy['INFY']['master_sha256'])
                # Mutating a selected copy cannot poison the shared master.
                tcs['TCS']['security_id'] = '999'
                for index in range(100):
                    self.assertTrue((await source.snapshot([f'ABSENT{index}']))['available'])
                self.assertEqual((await source.identities(['TCS']))['TCS']['security_id'], '11536')
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(source.master_cache.entries), 1)
        finally:
            await source.close()

    async def test_failure_cooldown_is_global_and_expiry_retries(self):
        calls = []
        def transport(request):
            calls.append(request.url.path)
            return httpx.Response(503 if len(calls) == 1 else 200, text=MASTER)
        source = self.source(transport)
        try:
            with patch('app.services.equity_data.utcnow', return_value=NOW):
                for symbols in (['TCS'], ['INFY'], ['ABSENT']):
                    with self.assertRaises(httpx.HTTPStatusError):
                        await source.identities(symbols)
                self.assertEqual(len(calls), 1)
                next(iter(source.master_cache.entries.values())).expires = 0
                self.assertIn('TCS', await source.identities(['TCS']))
                self.assertEqual(len(calls), 2)
        finally:
            await source.close()

    async def test_conflicts_stay_unavailable_and_day_change_refreshes(self):
        calls = []
        def transport(request):
            calls.append(request.url.path)
            return httpx.Response(200, text=MASTER + 'NSE,E,999,EQUITY,EQ,INE467B01029,TCS\n')
        source = self.source(transport)
        try:
            with patch('app.services.equity_data.utcnow', return_value=NOW):
                result = await source.identities(['TCS', 'INFY'])
                self.assertNotIn('TCS', result)
                self.assertIn('INFY', result)
            with patch('app.services.equity_data.utcnow', return_value=NOW + timedelta(days=1)):
                self.assertEqual((await source.identities(['INFY']))['INFY']['verified_date'], '2026-11-06')
                self.assertEqual(len(calls), 2)
        finally:
            await source.close()

    async def test_browser_work_cannot_queue_ahead_of_scheduled_observation(self):
        def reject(request):
            raise AssertionError('No network transport expected')
        source = self.source(reject)
        first_entered, release_first = asyncio.Event(), asyncio.Event()
        paper_entered, release_paper = asyncio.Event(), asyncio.Event()
        order = []
        async def identities(symbols):
            order.append(symbols[0])
            if symbols == ['FIRST']:
                first_entered.set()
                await release_first.wait()
            if symbols == ['PAPER']:
                paper_entered.set()
                await release_paper.wait()
            return {}
        source.identities = identities
        first = asyncio.create_task(source.snapshot(['FIRST']))
        try:
            await asyncio.wait_for(first_entered.wait(), 2)
            flood = await asyncio.gather(*(source.snapshot([f'FLOOD{i}']) for i in range(60)))
            self.assertTrue(all(not row['available'] for row in flood))
            paper = asyncio.create_task(source.snapshot(['PAPER'], scheduled=True))
            await asyncio.sleep(0)
            # Cancelling the browser does not release admission while its shielded work runs.
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            self.assertFalse((await source.snapshot(['LATE']))['available'])
            release_first.set()
            await asyncio.wait_for(paper_entered.wait(), 2)
            self.assertFalse((await source.snapshot(['LATER']))['available'])
            release_paper.set()
            self.assertTrue((await asyncio.wait_for(paper, 2))['available'])
            self.assertEqual(order, ['FIRST', 'PAPER'])
            self.assertTrue((await source.snapshot(['AFTER']))['available'])
        finally:
            release_first.set()
            release_paper.set()
            await source.close()
        self.assertFalse(source.research_busy)
        self.assertEqual(source.scheduled_refreshes, 0)
        self.assertFalse(source.master_cache.tasks)
        self.assertFalse(source.scheduled_cache.tasks)


if __name__ == '__main__':
    unittest.main()
