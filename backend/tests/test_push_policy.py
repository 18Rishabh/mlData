import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from app.services.notifications import NotificationMonitor
from app.services import alert_audit

class PushPolicyTests(unittest.TestCase):
    def test_observations_cooldown_restart_and_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'audit.db'
            monitor=NotificationMonitor(None,SimpleNamespace(notification_db_path=str(path)))
            # Keep this intraday policy fixture away from the IST date boundary.
            now=datetime(2026, 11, 9, 5, 0, tzinfo=timezone.utc)
            event=dict(id='a',symbol='NIFTY',kind='SETUP CONFIRMED',key='level-a',created_at=now.isoformat(),setup={'trigger':100,'invalidation':90})
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE notifications(id TEXT,created REAL,payload TEXT)')
                alert_audit.initialize(db,'v',{},now)
                alert_audit.archive(db,event,now.timestamp(),'accepted','v')
            self.assertEqual(monitor.push_reason({**event,'kind':'INDICATOR UP'}),'dashboard_only_observation')
            self.assertIsNone(monitor.push_reason(event))
            alert_audit.delivery_start(path,'a',{},now)
            restarted=NotificationMonitor(None,SimpleNamespace(notification_db_path=str(path)))
            later={**event,'id':'b','key':'level-b','created_at':(now+timedelta(minutes=5)).isoformat()}
            self.assertEqual(restarted.push_reason(later),'index_planning_cooldown')
            self.assertEqual(restarted.push_reason({**later,'created_at':(now+timedelta(minutes=14,seconds=59)).isoformat()}),'index_planning_cooldown')
            self.assertEqual(restarted.push_reason({**later,'created_at':(now+timedelta(minutes=15)).isoformat()}),'index_planning_cooldown')
            self.assertIsNone(restarted.push_reason({**later,'created_at':(now+timedelta(minutes=30)).isoformat()}))
            self.assertIsNone(restarted.push_reason({**later,'key':'level-a','kind':'SETUP INVALIDATED'}))
            self.assertEqual(restarted.push_reason({**later,'kind':'SETUP INVALIDATED'}),'no_active_pushed_setup')
            self.assertEqual(restarted.push_reason({**later,'setup':{}}),'planning_levels_unavailable')
            watch={**later,'kind':'LEVEL WATCH','observed_at':now.isoformat(),
                   'level_watch':{'status':'READY','as_of':now.isoformat(),'events':[{'price':100}]}}
            self.assertEqual(restarted.push_reason(watch),'index_planning_cooldown')
            major={**watch,'level_watch':{**watch['level_watch'],'events':[{'price':100,'name':'Opening-range low','state':'CLOSED BELOW','reference_kind':'support'}]}}
            self.assertIsNone(restarted.push_reason(major))
            rapid={**watch,'level_watch':{**watch['level_watch'],'iv_events':[{'side':'PE','state':'RAPID IV FALL'}]}}
            self.assertIsNone(restarted.push_reason(rapid))
            qualified={**watch,'buying_watch':{'signal':'PE WATCH'}}
            self.assertIsNone(restarted.push_reason(qualified))
            self.assertEqual(restarted.push_reason({**qualified,'created_at':(now+timedelta(seconds=30)).isoformat()}),'index_planning_cooldown')
            self.assertIsNone(restarted.push_reason({**watch,'created_at':(now+timedelta(minutes=30)).isoformat()}))
            self.assertEqual(restarted.push_reason({**watch,'level_watch':{}}),'level_observation_unavailable')
            # A delivered level watch also limits a subsequent new setup after restart.
            level={**watch,'id':'level','created_at':(now+timedelta(minutes=30)).isoformat()}
            with closing(sqlite3.connect(path)) as db, db:alert_audit.archive(db,level,now.timestamp()+1800,'accepted','v')
            alert_audit.delivery_start(path,'level',{},now+timedelta(minutes=30))
            self.assertEqual(restarted.push_reason({**later,'created_at':(now+timedelta(minutes=35)).isoformat()}),'index_planning_cooldown')
            # A combination sent inside a LEVEL WATCH can also be cancelled immediately.
            plan={**level,'id':'plan','buying_watch':{'signal':'CE WATCH','setup':{'id':'tracked'}}}
            with closing(sqlite3.connect(path)) as db, db:alert_audit.archive(db,plan,now.timestamp()+1800,'accepted','v')
            alert_audit.delivery_start(path,'plan',{},now+timedelta(minutes=30))
            self.assertIsNone(restarted.push_reason({**later,'kind':'SETUP INVALIDATED','key':'tracked','created_at':(now+timedelta(minutes=31)).isoformat()}))
            withdrawal={**watch,'created_at':(now+timedelta(minutes=35)).isoformat(),'buying_watch':{'signal':'WAIT'},
                        'level_watch':{**watch['level_watch'],'events':[],'combination_changed':True}}
            self.assertIsNone(restarted.push_reason(withdrawal))
