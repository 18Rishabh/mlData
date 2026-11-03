import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as N
import unittest
from app.core.config import Settings
from app.services.market_data import utcnow
from app.services.history_store import SnapshotStore
from app.services.notifications import NotificationMonitor
from app.services.contract_timeline import compare_contracts

class RecordedTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeline_same_expiry_and_gap(self):
        with TemporaryDirectory() as folder:
            store=SnapshotStore(Path(folder)/"history.db");await store.open()
            now=utcnow().replace(hour=6,minute=0,second=0,microsecond=0)
            async def put(minutes,expiry,oi):
                stamp=now-timedelta(minutes=minutes)
                data={"symbol":"NIFTY","expiry":expiry,"received_at":stamp.isoformat(),"spot":100,"rows":[{"strike":100,"ce_oi":oi,"pe_oi":None,"ce_ltp":2,"ce_iv":12}]}
                chain=N(symbol="NIFTY",expiry=expiry,received_at=stamp,model_dump_json=lambda:json.dumps(data))
                await store.record("dhan",chain)
            await put(15,"later",800)
            await put(5,"near",100)
            await put(0,"near",140)
            result=await store.timeline("dhan","NIFTY")
            self.assertEqual(result["comparisons"][0]["rows"][0]["oi_change"],40)
            self.assertIsNone(result["comparisons"][0]["rows"][1]["oi_change"])
            self.assertEqual(result["comparisons"][1]["status"],"missing_baseline")
    def test_contract_identity_and_missing_strikes(self):
        a={"symbol":"NIFTY","expiry":"A","rows":[{"strike":100,"ce_oi":2}]}
        b={"symbol":"NIFTY","expiry":"B","rows":[{"strike":100,"ce_oi":1}]}
        self.assertEqual(compare_contracts(a,b),[])
        b["expiry"]="A";b["rows"][0]["strike"]=200
        self.assertEqual(compare_contracts(a,b),[])
    async def test_journal_persists_deduplicates_and_ignores_stale(self):
        with TemporaryDirectory() as folder:
            cfg=Settings(_env_file=None,notification_db_path=str(Path(folder)/"alerts.db"),telegram_enabled=False)
            service=N(provider=N(supported_symbols=lambda:[]))
            monitor=NotificationMonitor(service,cfg);await monitor.start()
            now=utcnow()
            setup={"id":"High","state":"CANDIDATE","observed_at":now}
            snap=N(provider="dhan",market=N(symbol="NIFTY"),quality=N(usable_for_analysis=True),research=N(setups=[setup]))
            try:
                await monitor.record_setups(snap)
                await monitor.record_setups(snap)
                setup["observed_at"]=now+timedelta(minutes=5);setup["state"]="CONFIRMED"
                await monitor.record_setups(snap)
                snap.quality.usable_for_analysis=False
                setup["observed_at"]=now+timedelta(minutes=10);setup["state"]="INVALIDATED"
                await monitor.record_setups(snap)
                self.assertEqual(len((await monitor.journal("NIFTY"))["items"]),2)
            finally:await monitor.close()
            restarted=NotificationMonitor(service,cfg);await restarted.start()
            try:self.assertEqual(len((await restarted.journal("NIFTY"))["items"]),2)
            finally:await restarted.close()
