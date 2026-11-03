import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from datetime import datetime,timedelta
from copy import deepcopy
import unittest
from unittest.mock import patch
import httpx
from app.core.config import Settings
from app.services.market_data import IST
from app.services.notifications import ChangeDetector,NotificationMonitor

NOW=datetime(2026,9,18,10,30,tzinfo=IST)
def snapshot(state="BREAKOUT CANDIDATE"):
    frame=NS(minutes=5,as_of=NOW,history_complete=True,direction="UPTREND",adx14=30,atr14=10)
    event=NS(level="Previous-day high",state=state,direction="UP",price=100,explanation="Two closed candles.")
    return NS(provider="dhan",market=NS(symbol="NIFTY"),quality=NS(usable_for_analysis=True),
        research=NS(frames=[frame],breakouts=[event],chart_bars={"5":[NS(open=100,close=102)]}))

class DetectorTests(unittest.TestCase):
    def test_startup_dedup_transition_and_failure(self):
        engine=ChangeDetector();first=snapshot()
        self.assertEqual(engine.evaluate(first,NOW),[])
        next=deepcopy(first);next.research.frames[0].as_of=NOW+timedelta(minutes=5)
        next.research.breakouts[0].state="FOLLOW-THROUGH"
        events=engine.evaluate(next,NOW+timedelta(minutes=5))
        self.assertEqual([e["kind"] for e in events],["FOLLOW-THROUGH"])
        self.assertEqual(engine.evaluate(next,NOW+timedelta(minutes=5)),[])
        next.research.frames[0].as_of+=timedelta(minutes=5)
        self.assertEqual(engine.evaluate(next,NOW+timedelta(minutes=10)),[])
        next.research.frames[0].as_of+=timedelta(minutes=5)
        next.research.breakouts[0].state="FAILED BREAKOUT"
        self.assertEqual(engine.evaluate(next,NOW+timedelta(minutes=15))[0]["kind"],"FAILED BREAKOUT")

    def test_stale_mock_and_recovery_do_not_alert(self):
        for mode in ("stale","mock","future"):
            engine=ChangeDetector();first=snapshot()
            engine.evaluate(first,NOW)
            next=deepcopy(first);next.research.breakouts[0].state="FOLLOW-THROUGH"
            next.research.frames[0].as_of=NOW+timedelta(minutes=5)
            if mode=="stale":next.quality.usable_for_analysis=False
            if mode=="mock":next.provider="mock"
            checked=NOW if mode=="future" else NOW+timedelta(minutes=5)
            self.assertEqual(engine.evaluate(next,checked),[])
            next.quality.usable_for_analysis=True;next.provider="dhan"
            self.assertEqual(engine.evaluate(next,NOW+timedelta(minutes=5)),[])

    def test_large_body_and_strong_trend_change(self):
        engine=ChangeDetector();first=snapshot();engine.evaluate(first,NOW)
        next=deepcopy(first);next.research.frames[0].as_of=NOW+timedelta(minutes=5)
        next.research.frames[0].direction="DOWNTREND"
        next.research.chart_bars["5"][0].close=80
        kinds={e["kind"] for e in engine.evaluate(next,NOW+timedelta(minutes=5))}
        self.assertEqual(kinds,{"STRONG TREND CHANGE","LARGE CLOSED CANDLE"})

    def test_long_outage_rebaselines(self):
        engine=ChangeDetector();first=snapshot();engine.evaluate(first,NOW)
        first.research.frames[0].as_of=NOW+timedelta(minutes=20)
        first.research.breakouts[0].state="FOLLOW-THROUGH"
        self.assertEqual(engine.evaluate(first,NOW+timedelta(minutes=20)),[])

    def test_repeated_and_older_close_cannot_rewrite_baseline(self):
        engine=ChangeDetector();first=snapshot();engine.evaluate(first,NOW)
        changed=deepcopy(first);changed.research.breakouts[0].state='FOLLOW-THROUGH'
        self.assertEqual(engine.evaluate(changed,NOW),[])
        self.assertEqual(engine.previous['NIFTY']['states']['Previous-day high'],'BREAKOUT CANDIDATE')
        older=deepcopy(changed);older.research.frames[0].as_of-=timedelta(minutes=5)
        self.assertEqual(engine.evaluate(older,NOW),[])
        self.assertEqual(engine.previous['NIFTY']['time'],NOW)
        changed.research.frames[0].as_of+=timedelta(minutes=5)
        self.assertEqual(engine.evaluate(changed,NOW+timedelta(minutes=5))[0]['kind'],'FOLLOW-THROUGH')

    def test_one_missed_candle_rebaselines_without_restart(self):
        engine=ChangeDetector();engine.evaluate(snapshot(),NOW)
        later=snapshot('FOLLOW-THROUGH');later.research.frames[0].as_of+=timedelta(minutes=10)
        self.assertEqual(engine.evaluate(later,NOW+timedelta(minutes=10)),[])
        self.assertIn('gap',engine.reasons['NIFTY'])

class MonitorTests(unittest.IsolatedAsyncioTestCase):
    async def test_persistent_dedup_and_safe_delivery_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=Settings(_env_file=None,notification_db_path=str(Path(folder)/"alerts.db"),
                telegram_enabled=True,telegram_bot_token="test-secret",telegram_chat_id="test")
            service=NS(provider=NS(supported_symbols=lambda:[]))
            monitor=NotificationMonitor(service,cfg)
            await monitor.start()
            try:
                await monitor.http.aclose()
                monitor.http=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(401,json={"ok":False})))
                event={"id":"1","symbol":"NIFTY","kind":"SETUP CONFIRMED","key":"High","setup":{"trigger":100,"invalidation":90},
                    "created_at":NOW.isoformat(),"observed_at":NOW.isoformat(),"message":"Example","delivery":"dashboard"}
                self.assertTrue(await monitor.save(event))
                self.assertFalse(await monitor.save(event))
                await monitor.deliver(event)
                state=await monitor.status()
                self.assertIn("delivery failed",state["delivery_error"])
                self.assertNotIn("test-secret",str(state))
                self.assertEqual(len(state["items"]),1)
            finally:
                await monitor.close()
            restarted=NotificationMonitor(service,cfg)
            await restarted.start()
            try:
                self.assertFalse(await restarted.save({**event,"id":"2"}))
                self.assertEqual(len((await restarted.status())["items"]),1)
            finally:
                await restarted.close()


class CheckpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_restart_adjacent_transition_and_expired_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=Settings(_env_file=None,notification_db_path=str(Path(folder)/"alerts.db"),telegram_enabled=False)
            service=NS(provider_name="dhan",provider=NS(supported_symbols=lambda:[]))
            first=NotificationMonitor(service,cfg)
            with patch("app.services.notifications.utcnow",return_value=NOW):
                await first.start()
                first.detector.evaluate(snapshot(),NOW)
                await first.checkpoint("NIFTY",NOW,"dhan")
                await first.close()
            restored=NotificationMonitor(service,cfg)
            with patch("app.services.notifications.utcnow",return_value=NOW+timedelta(seconds=60)):
                await restored.start()
                try:
                    self.assertIn("NIFTY",restored.detector.resumed)
                    next=snapshot("FOLLOW-THROUGH")
                    next.research.frames[0].as_of=NOW+timedelta(minutes=5)
                    events=restored.detector.evaluate(next,NOW+timedelta(minutes=5))
                    self.assertEqual([e["kind"] for e in events],["FOLLOW-THROUGH"])
                    self.assertEqual(restored.detector.evaluate(next,NOW+timedelta(minutes=5)),[])
                finally:await restored.close()
            expired=NotificationMonitor(service,cfg)
            with patch("app.services.notifications.utcnow",return_value=NOW+timedelta(minutes=3)):
                await expired.start()
                self.assertNotIn("NIFTY",expired.detector.previous)
                await expired.close()

    async def test_restored_gap_and_stale_recovery_do_not_replay(self):
        for gap in (10,20):
            engine=ChangeDetector();engine.evaluate(snapshot(),NOW);engine.resumed.add("NIFTY")
            next=snapshot("FOLLOW-THROUGH");next.research.frames[0].as_of=NOW+timedelta(minutes=gap)
            self.assertEqual(engine.evaluate(next,NOW+timedelta(minutes=gap)),[])
            self.assertIn("gap",engine.reasons["NIFTY"])
        engine=ChangeDetector();engine.evaluate(snapshot(),NOW);engine.resumed.add("NIFTY")
        bad=snapshot();bad.quality.usable_for_analysis=False
        self.assertEqual(engine.evaluate(bad,NOW),[])
        self.assertNotIn("NIFTY",engine.previous)
        self.assertEqual(engine.evaluate(snapshot("FOLLOW-THROUGH"),NOW),[])
        self.assertIn("Baseline",engine.reasons["NIFTY"])


    async def test_stale_checkpoint_deleted_and_provider_change_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=Settings(_env_file=None,notification_db_path=str(Path(folder)/"alerts.db"),telegram_enabled=False)
            service=NS(provider_name="dhan",provider=NS(supported_symbols=lambda:[]))
            with patch("app.services.notifications.utcnow",return_value=NOW):
                monitor=NotificationMonitor(service,cfg);await monitor.start()
                monitor.detector.evaluate(snapshot(),NOW)
                await monitor.checkpoint("NIFTY",NOW,"dhan")
                other=NotificationMonitor(NS(provider_name="upstox",provider=service.provider),cfg)
                await other.start()
                self.assertEqual(other.detector.previous,{})
                await other.close()
                bad=snapshot();bad.quality.usable_for_analysis=False
                monitor.detector.evaluate(bad,NOW)
                await monitor.checkpoint("NIFTY",NOW,"dhan")
                await monitor.close()
                restarted=NotificationMonitor(service,cfg);await restarted.start()
                self.assertEqual(restarted.detector.previous,{})
                await restarted.close()
