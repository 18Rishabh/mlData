from copy import deepcopy
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.equity_paper import EquityPaper
from app.services.equity_replay import replay, MAX_BYTES
from app.services.equity_research import digest
from tests.test_equity_research import NOW, config, item, packet


def recorded_run(engine):
    earlier = NOW-timedelta(seconds=15)
    engine.configure(config(), earlier)
    account_id = engine.status()['account']['account_id']
    engine.apply(account_id, packet(item(earlier, False)), earlier)
    engine.apply(account_id, packet(item()), NOW)
    engine.apply(account_id, packet(item(NOW+timedelta(seconds=15))), NOW+timedelta(seconds=15))
    row = item(NOW+timedelta(seconds=30))
    row['quote'].update(bid=120, ask=120.1)
    engine.apply(account_id, packet(row), NOW+timedelta(seconds=30))
    with patch('app.services.equity_paper.utcnow', return_value=NOW+timedelta(seconds=45)):
        engine.pause()
    return engine.export_recording()


def rehash(packet):
    previous = None
    for row in packet['records']:
        row['previous'] = previous
        row['hash'] = digest({k:v for k,v in row.items() if k != 'hash'})
        previous = row['hash']


class EquityReplayTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)/'paper.sqlite3'
        self.engine = EquityPaper(self.path, None)

    def test_saved_transition_audit_and_double_cost_are_deterministic(self):
        recording = recorded_run(self.engine)
        report = replay(recording)
        self.assertEqual(report, replay(recording))
        self.assertEqual(report['integrity'], 'ALL_RECORDED_TRANSITIONS_REPRODUCED')
        self.assertEqual(report['baseline']['closed_count'], 1)
        self.assertFalse(report['baseline']['unresolved'])
        self.assertEqual(report['baseline']['mode'], 'PAUSED')
        self.assertLess(report['double_cost']['realized_pnl'], report['baseline']['realized_pnl'])
        self.assertEqual(report['double_cost']['fee_bps'], config()['fee_bps']*2)
        self.assertFalse(report['live_execution_qualified'])
        self.assertEqual(report['coverage']['observations'], 4)
        self.assertEqual(EquityPaper(self.path, None).replay_report(), report)

    def test_deleted_changed_reordered_and_unknown_version_records_fail_closed(self):
        original = recorded_run(self.engine)
        variants = []
        p=deepcopy(original); p['records'].pop(2); variants.append(p)
        p=deepcopy(original); p['records'][1]['input']['snapshot']['items'][0]['quote']['ask']=.01; variants.append(p)
        p=deepcopy(original); p['records'][1:3]=list(reversed(p['records'][1:3])); variants.append(p)
        p=deepcopy(original); p['model']='other-model'; variants.append(p)
        p=deepcopy(original); p['head_state_hash']='0'*64; variants.append(p)
        for p in variants:
            with self.assertRaises(ValueError): replay(p)

    def test_rehashed_fake_state_or_future_observation_still_fails(self):
        original=recorded_run(self.engine)
        for change in ('after','time','input'):
            p=deepcopy(original)
            if change=='after': p['records'][2]['after']='0'*64
            elif change=='time': p['records'][2]['at']=(NOW-timedelta(minutes=10)).isoformat()
            else: p['records'][2]['input']['snapshot']['items'][0]['quote']['received_at']=(NOW+timedelta(days=1)).isoformat()
            rehash(p)
            with self.assertRaises(ValueError): replay(p)

    def test_controls_and_recovery_reproduce_without_changing_current_account(self):
        self.engine.configure(config(), NOW-timedelta(seconds=15)); aid=self.engine.status()['account']['account_id']
        self.engine.apply(aid, packet(item(NOW-timedelta(seconds=15),False)), NOW-timedelta(seconds=15))
        self.engine.apply(aid, packet(item()), NOW)
        self.engine.apply(aid, packet(item(NOW+timedelta(seconds=15))), NOW+timedelta(seconds=15), recovery=True)
        self.engine.apply(aid, {'available':False,'items':[]}, NOW+timedelta(seconds=120))
        with patch('app.services.equity_paper.utcnow',return_value=NOW+timedelta(seconds=125)): self.engine.pause(True)
        before=self.engine.status()['account']
        report=self.engine.replay_report()
        self.assertEqual(report['coverage']['recoveries'], 2)
        self.assertEqual(report['coverage']['unavailable_observations'],1)
        self.assertEqual(report['coverage']['gaps_over_45_seconds'],1)
        self.assertEqual(self.engine.status()['account'],before)

    def test_missing_position_mark_and_unresolved_are_not_flat_profit(self):
        recording=recorded_run(self.engine)
        # Use a fresh run with a position left open rather than the target-close path.
        self.engine.configure(config(), NOW+timedelta(minutes=1)); aid=self.engine.status()['account']['account_id']
        earlier=NOW+timedelta(seconds=60)
        self.engine.apply(aid,packet(item(earlier,False)),earlier)
        self.engine.apply(aid,packet(item(earlier+timedelta(seconds=15))),earlier+timedelta(seconds=15))
        self.engine.apply(aid,packet(item(earlier+timedelta(seconds=30))),earlier+timedelta(seconds=30))
        self.engine.apply(aid,{'available':False,'items':[]},earlier+timedelta(seconds=45))
        report=self.engine.replay_report()
        self.assertEqual(report['baseline']['open_count'],1)
        self.assertIsNone(report['baseline']['net_marked_pnl'])
        self.assertIsNone(report['baseline']['marked_equity'])
        self.assertTrue(report['baseline']['unresolved'])
        self.assertGreater(report['baseline']['unavailable_marks'],0)
        self.assertIsNone(report['baseline']['win_rate_pct'])

    def test_pruned_or_legacy_start_is_explicitly_incomplete(self):
        recorded_run(self.engine)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM equity_decisions WHERE seq=1")
        self.assertFalse(self.engine.export_recording()['complete'])
        with self.assertRaises(ValueError): self.engine.replay_report()

    def test_retention_prunes_to_bound_without_claiming_complete_history(self):
        with patch('app.services.equity_replay.MAX_RECORDS',2):
            recorded_run(self.engine)
        packet=self.engine.export_recording()
        self.assertEqual(len(packet['records']),2)
        self.assertFalse(packet['complete'])
        with self.assertRaises(ValueError): replay(packet)

    def test_manual_exit_and_missing_book_time_are_recorded_without_broker_calls(self):
        earlier=NOW-timedelta(seconds=15)
        self.engine.configure(config(),earlier); aid=self.engine.status()['account']['account_id']
        self.engine.apply(aid,packet(item(earlier,False)),earlier)
        self.engine.apply(aid,packet(item()),NOW)
        entered=NOW+timedelta(seconds=15)
        self.engine.apply(aid,packet(item(entered)),entered)
        with patch('app.services.equity_paper.utcnow',return_value=entered): self.engine.pause(True)
        self.engine.apply(aid,packet(item(entered)),entered)
        self.assertEqual(len(self.engine.status()['account']['positions']),1)
        self.engine.apply(aid,packet(item(entered+timedelta(seconds=15))),entered+timedelta(seconds=15))
        self.assertEqual(self.engine.status()['account']['positions'],[])
        report=self.engine.replay_report()
        self.assertEqual(report['baseline']['closed_count'],1)
        self.assertEqual(report['coverage']['rows_without_independent_book_time'],5)
        self.assertEqual(report['coverage']['research_rows'],5)

    def test_recording_failure_rolls_back_account_and_observation_together(self):
        self.engine.configure(config(),NOW)
        before=self.engine.status()['account']
        with patch('app.services.equity_replay.record',side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError): self.engine.apply(before['account_id'],packet(item()),NOW)
        self.assertEqual(self.engine.status()['account'],before)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM observations').fetchone()[0],0)

    def test_export_bound_and_replay_concurrency_guard(self):
        recorded_run(self.engine)
        with patch('app.services.equity_replay.MAX_BYTES',1):
            with self.assertRaises(ValueError): self.engine.export_recording()
        self.engine.replay_lock.acquire()
        try:
            with self.assertRaises(ValueError): self.engine.replay_report()
        finally: self.engine.replay_lock.release()
        self.assertEqual(MAX_BYTES,64*1024*1024)

    def test_endpoints_are_read_only_for_engine_and_replay_requires_origin(self):
        recorded_run(self.engine)
        app=FastAPI(); app.include_router(router); app.state.equity_paper=self.engine
        before=self.engine.status()['account']
        with TestClient(app) as client:
            self.assertTrue(client.get('/api/v1/equities/paper/recording').json()['complete'])
            url='/api/v1/equities/paper/replay'
            self.assertEqual(client.post(url).status_code,403)
            result=client.post(url,headers={'Origin':'http://testserver','X-Desk-Paper':'1'})
            self.assertEqual(result.status_code,200)
            self.assertFalse(result.json()['live_execution_qualified'])
        self.assertEqual(self.engine.status()['account'],before)

    def test_empty_run_has_no_invented_performance_or_recommendation(self):
        self.engine.configure(config(),NOW)
        report=self.engine.replay_report()
        self.assertEqual(report['coverage']['observations'],0)
        self.assertEqual(report['baseline']['closed_count'],0)
        self.assertIsNone(report['baseline']['win_rate_pct'])
        self.assertIsNone(report['baseline']['profit_factor'])
        self.assertEqual(report['classification'],'RESEARCH_ONLY')

    def test_offline_cli_preserves_input_and_existing_output(self):
        recording=recorded_run(self.engine)
        source=Path(self.folder.name)/'recording.json'; out=Path(self.folder.name)/'report.json'
        source.write_text(json.dumps(recording),encoding='utf-8')
        command=[sys.executable,'-B',str(Path(__file__).resolve().parents[2]/'research/paper/equity_replay.py'),str(source),str(out)]
        first=subprocess.run(command,capture_output=True,text=True,timeout=15)
        self.assertEqual(first.returncode,0,first.stderr)
        original=out.read_bytes(); again=subprocess.run(command,capture_output=True,text=True,timeout=15)
        self.assertNotEqual(again.returncode,0); self.assertEqual(original,out.read_bytes())
        self.assertEqual(json.loads(source.read_text()),recording)


if __name__=='__main__': unittest.main()
