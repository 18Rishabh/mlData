import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timedelta
from app.services.market_data import IST
from app.services.stream_quality import StreamQuality


class QualityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder=tempfile.TemporaryDirectory();self.path=Path(self.folder.name)/'q.sqlite3'
        self.now=datetime(2026,10,12,9,15,tzinfo=IST)
        self.state=dict(connected=True,subscriptions=9,fresh_instruments=9,received_instruments=9,
            connections=1,messages=100,invalid_packets=0,unsupported_formats={},rest_comparisons={})
        self.q=StreamQuality(self.path,lambda:self.state)
    async def asyncTearDown(self):self.folder.cleanup()

    async def test_missing_slots_are_not_uptime_and_restart_preserves_samples(self):
        await self.q.record(self.now)
        self.state.update(connected=False,fresh_instruments=0,connections=3,invalid_packets=2)
        await self.q.record(self.now+timedelta(seconds=60))
        second=StreamQuality(self.path,lambda:self.state)
        r=second.read(self.now.date(),self.now+timedelta(seconds=90))
        self.assertEqual(r['recorded_samples'],2)
        self.assertEqual(r['expected_slots'],4)
        self.assertEqual(r['missing_slots'],2)
        self.assertEqual(r['connected_sample_pct'],50)
        self.assertEqual(r['all_subscribed_fresh_sample_pct'],50)
        self.assertEqual(r['reconnects_in_observed_runs'],2)
        self.assertEqual(r['invalid_packets_in_observed_runs'],2)
        self.assertEqual(r['promotion'],'NOT ASSESSED')

    async def test_stale_comparisons_and_secrets_excluded(self):
        self.state['token']='never persist'
        self.state['rest_comparisons']={'fresh':dict(as_of=self.now.isoformat(),absolute_price_difference=2),
            'old':dict(as_of=(self.now-timedelta(seconds=16)).isoformat(),absolute_price_difference=999)}
        await self.q.record(self.now)
        r=self.q.read(self.now.date(),self.now)
        self.assertEqual(r['comparison_observations'],1)
        self.assertEqual(r['max_absolute_price_difference'],2)
        self.assertNotIn('token',str(r))
        self.assertNotIn(b'never persist',self.path.read_bytes())

    async def test_outside_session_no_samples_and_zero_is_not_missing(self):
        await self.q.record(self.now-timedelta(minutes=1))
        r=self.q.read(self.now.date(),self.now-timedelta(minutes=1))
        self.assertEqual(r['recorded_samples'],0)
        self.assertIsNone(r['coverage_pct'])
        self.assertIsNone(r['connected_sample_pct'])
        await self.q.record(self.now)
        await self.q.record(self.now+timedelta(seconds=1))
        self.assertEqual(self.q.read(self.now.date(),self.now)['recorded_samples'],1)

    async def test_storage_failure_does_not_stop_stream_or_raise(self):
        self.path.write_bytes(b'broken')
        await self.q.record(self.now)
        self.assertIsNotNone(self.q.error)

    async def test_new_process_counts_not_subtracted_across_reset(self):
        await self.q.record(self.now)
        other=StreamQuality(self.path,lambda:self.state)
        await other.record(self.now+timedelta(seconds=30))
        r=other.read(self.now.date(),self.now+timedelta(seconds=30))
        self.assertEqual(r['observed_process_runs'],2)
        self.assertEqual(r['reconnects_in_observed_runs'],0)
