import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timedelta
from unittest.mock import patch
from app.models.schemas import Candle
from app.services.candle_archive import CandleArchive
from app.services.market_data import IST,ProviderError


class ArchiveTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_opening_range_survives_current_day_cache_refresh(self):
        from types import SimpleNamespace as NS
        from app.services.structure_engine import reference_levels
        from app.services.dhan_provider import DhanProvider
        from app.core.config import Settings
        from unittest.mock import AsyncMock
        opening=self.now.replace(hour=9,minute=15)
        current=[self.current.model_copy(update={'time':opening+timedelta(minutes=i)}) for i in range(15)]
        provider=DhanProvider(Settings(_env_file=None,snapshot_db_path=str(self.path),
                                      dhan_token_store_path=str(self.path.parent/'token.json')))
        async def broker(endpoint,body):
            # An exclusive end date omits the entire current session if it is today.
            selected=([self.past] if body['fromDate']<self.today.isoformat() else [])
            if body['toDate']>self.today.isoformat():selected+=current
            return {k:[b.time.timestamp() if k=='timestamp' else getattr(b,k) for b in selected]
                    for k in ('timestamp','open','high','low','close','volume')}
        provider._post=AsyncMock(side_effect=broker)
        try:
            with patch('app.services.dhan_provider.utcnow',return_value=self.now),patch('app.services.candle_archive.utcnow',return_value=self.now):
                for _ in range(2):
                    candles=await provider._candles(provider._symbol_config('NIFTY'))
                    levels=reference_levels(NS(candles=candles,daily_candles=[]),self.now)
                    self.assertEqual({l.name for l in levels},{'Opening-range high','Opening-range low'})
                    provider.cache.entries.clear()
        finally:await provider.close()

    async def asyncSetUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.path=Path(self.folder.name)/'candles.sqlite3'
        self.now=datetime(2026,10,12,11,0,tzinfo=IST)
        self.today=self.now.date()
        self.past=Candle(time=self.now-timedelta(days=3),open=100,high=103,low=99,close=102)
        self.current=Candle(time=self.now-timedelta(minutes=1),open=102,high=104,low=101,close=103)
        self.calls=[]

    async def asyncTearDown(self):self.folder.cleanup()

    async def load(self,start):
        self.calls.append(start)
        return [self.past,self.current] if start<self.today else [self.current]

    async def test_persists_history_across_restart_and_current_is_authoritative(self):
        with patch('app.services.candle_archive.utcnow',return_value=self.now):
            a=CandleArchive(self.path)
            self.assertEqual(len(await a.fetch('index',self.today,self.load)),2)
            a=CandleArchive(self.path)
            self.current.close=101.5
            bars=await a.fetch('index',self.today,self.load)
            self.assertEqual(bars[-1].close,101.5)
            self.assertEqual(self.calls,[self.today-timedelta(days=10),self.today])
            async def empty(start):return []
            self.assertEqual(await a.fetch('index',self.today,empty),[self.past])
            async def fail(start):raise ProviderError('test failure')
            with self.assertRaises(ProviderError):await a.fetch('index',self.today,fail)

    async def test_hourly_reconcile_and_instrument_day_isolation(self):
        a=CandleArchive(self.path)
        with patch('app.services.candle_archive.utcnow',return_value=self.now):
            await a.fetch('index',self.today,self.load)
            await a.fetch('option',self.today,self.load)
        with patch('app.services.candle_archive.utcnow',return_value=self.now+timedelta(hours=1)):
            await a.fetch('index',self.today,self.load)
        self.assertEqual(self.calls,[self.today-timedelta(days=10)]*3)
        with patch('app.services.candle_archive.utcnow',return_value=self.now+timedelta(days=1)):
            await a.fetch('index',self.today+timedelta(days=1),self.load)
        self.assertEqual(self.calls[-1],self.today-timedelta(days=9))

    async def test_corrupt_disk_falls_back_to_broker_without_stale_success(self):
        self.path.write_bytes(b'corrupt')
        with patch('app.services.candle_archive.utcnow',return_value=self.now):
            a=CandleArchive(self.path)
            self.assertEqual(len(await a.fetch('index',self.today,self.load)),2)
            self.assertGreater(a.stats()['storage_errors'],0)

    async def test_no_history_is_not_cached_as_complete(self):
        async def just_today(start):
            self.calls.append(start);return [self.current]
        with patch('app.services.candle_archive.utcnow',return_value=self.now):
            a=CandleArchive(self.path)
            await a.fetch('index',self.today,just_today)
            await a.fetch('index',self.today,just_today)
        self.assertEqual(self.calls,[self.today-timedelta(days=10)]*2)

    async def test_provider_requests_current_day_after_warmup(self):
        from app.services.dhan_provider import DhanProvider
        from app.core.config import Settings
        from unittest.mock import AsyncMock
        config=Settings(_env_file=None,snapshot_db_path=str(self.path),dhan_token_store_path=str(self.path.parent/'token.json'))
        provider=DhanProvider(config)
        payload={k:[] for k in ('timestamp','open','high','low','close','volume')}
        for b in (self.past,self.current):
            payload['timestamp'].append(b.time.timestamp())
            for k in ('open','high','low','close','volume'):payload[k].append(getattr(b,k))
        provider._post=AsyncMock(return_value=payload)
        try:
            with patch('app.services.dhan_provider.utcnow',return_value=self.now),patch('app.services.candle_archive.utcnow',return_value=self.now):
                a=await provider._candles(provider._symbol_config('NIFTY'))
                provider.cache.entries.clear()
                b=await provider._candles(provider._symbol_config('NIFTY'))
                self.assertEqual(a,b)
                calls=provider._post.call_args_list
                self.assertEqual(calls[0].args[1]['fromDate'],'2026-10-02')
                self.assertEqual(calls[1].args[1]['fromDate'],'2026-10-12')
                self.assertEqual(calls[1].args[1]['toDate'],'2026-10-13')
                self.assertEqual(provider.diagnostics()['candles']['hits'],1)
        finally:await provider.close()
