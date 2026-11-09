import copy
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import unittest
from itertools import product


def cases(*values):
    def decorate(fn):
        def run(self):
            for args in product(*values):
                with self.subTest(args=args):
                    fn(*args)
        return run
    return decorate

from app.services.decision_workspace import build_decision


def arguments():
    now = datetime(2026, 11, 9, 5, 0, 2, tzinfo=timezone.utc)
    return dict(symbol='NIFTY', source_symbol='NIFTY', provider='dhan', snapshot_id='fixture', now=now,
                quality=SimpleNamespace(usable_for_analysis=True, quote_source_at=now,
                                        chain_received_at=now),
                view=dict(status='READY', version='market-evidence-v1', as_of=now-timedelta(seconds=2),
                          bullish_score=70, bearish_score=0, coverage=85),
                watch=dict(signal='CE WATCH', as_of=now.isoformat()))


class DecisionWorkspaceTests(unittest.TestCase):
    @cases(['NIFTY', 'BANKNIFTY', 'SENSEX'])
    def test_research_does_not_authorize_entry_or_position_actions(symbol):
        args = arguments(); args['symbol'] = args['source_symbol'] = symbol
        before = copy.deepcopy(args)
        decision = build_decision(**args)
        assert args == before
        assert decision['data_state'] == 'AVAILABLE'
        assert decision['technical']['watch'] == 'CE WATCH'
        assert decision['state'] == 'DATA_BLOCKED' and decision['action'] == 'WAIT'
        assert decision['eligible'] is False and decision['live_order_execution'] is False
        assert all(decision[key] is None for key in ('contract', 'entry', 'stop_loss', 'targets', 'risk_plan', 'probability'))
        assert not decision['position']['hold_available'] and not decision['position']['exit_available']
        assert decision['news']['score'] is None
        json.dumps(decision, allow_nan=False)
    
    
    @cases(['quote_source_at', 'chain_received_at'], [-16, 6])
    def test_stale_or_future_timestamps_remove_evidence(field, offset):
        args = arguments(); setattr(args['quality'], field, args['now']+timedelta(seconds=offset))
        d = build_decision(**args)
        assert d['data_state'] == 'UNAVAILABLE' and d['valid_until'] is None
        assert d['technical']['bullish_score'] is None and d['technical']['watch'] == 'WAIT'
    
    
    @cases([None, 'broken', '2026-11-09T05:00:02'])
    def test_missing_or_naive_clock_blocks(value):
        args = arguments(); args['quality'].quote_source_at = value
        assert build_decision(**args)['data_state'] == 'UNAVAILABLE'
    
    
    @cases([True, float('nan'), float('inf'), -1, 101, '70'])
    def test_invalid_scores_are_missing_not_zero(value):
        args = arguments(); args['view']['bullish_score'] = value
        assert build_decision(**args)['technical']['bullish_score'] is None
    
    
    def test_identity_tracks_evidence_not_delivery_clock(self):
        args = arguments(); first = build_decision(**args)
        args['now'] += timedelta(seconds=1)
        assert first['decision_id'] == build_decision(**args)['decision_id']
        args['view']['bullish_score'] = 60
        assert first['decision_id'] != build_decision(**args)['decision_id']
        args['now'] += timedelta(seconds=16)
        assert build_decision(**args)['data_state'] == 'UNAVAILABLE'
    
    
    def test_mock_and_unknown_indices_block_and_watch_expires(self):
        for change in ({'provider':'mock'}, {'symbol':'OTHER'}, {'source_symbol':'SENSEX'}):
            args = arguments(); args.update(change)
            assert build_decision(**args)['data_state'] == 'UNAVAILABLE'
        args = arguments(); args['watch']['as_of'] = (args['now']-timedelta(seconds=16)).isoformat()
        assert build_decision(**args)['technical']['watch'] == 'WAIT'
        args = arguments(); args['view']['as_of'] = args['now']+timedelta(seconds=1)
        assert build_decision(**args)['data_state'] == 'UNAVAILABLE'


class DashboardDecisionTests(unittest.IsolatedAsyncioTestCase):
    async def test_snapshot_serializes_matching_decision_for_every_index(self):
        from app.services.dashboard import DashboardService
        from app.services.mock_provider import MockMarketProvider
        service = DashboardService(MockMarketProvider(), 'mock')
        try:
            for symbol in ('NIFTY', 'BANKNIFTY', 'SENSEX'):
                snapshot = await service.get(symbol)
                d = snapshot.model_dump(mode='json')['research']['options_decision']
                self.assertEqual(d['symbol'], symbol)
                self.assertEqual(d['snapshot_id'], snapshot.snapshot_id)
                self.assertEqual(d['data_state'], 'UNAVAILABLE')
                self.assertEqual(d['technical']['watch'], 'WAIT')
        finally:
            await service.close()
