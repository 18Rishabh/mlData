import copy
import unittest
from datetime import datetime, timedelta
from strategy_replay import replay


def fixture():
    opening=datetime.fromisoformat('2026-09-22T03:45:00+00:00')
    experiment=dict(mode='PAPER',data_kind='SYNTHETIC',symbol='NIFTY',lots=1,capital='10000',max_entry_spend='2000',daily_loss_limit='100',
        sessions={'2026-09-22':[opening.isoformat(),'2026-09-22T10:00:00+00:00']},
        fill_assumptions=dict(latency_ms=0,max_age_ms=5000,adverse_slippage='0.05',fee_per_unit='0.1'))
    contracts=[dict(security_id='123',symbol='NIFTY',expiry='2026-09-29',option_side='CE',lot_size=10,tick_size='0.05',
        strike='101',valid_from='2026-09-22T03:00:00+00:00',valid_until='2026-09-23T00:00:00+00:00')]
    records=[]
    for i in range(18):
        close=100 if i<15 else 102 if i<17 else 100
        start=opening+timedelta(minutes=i);end=start+timedelta(minutes=1)
        records.append(dict(kind='BAR',symbol='NIFTY',start_at=start.isoformat(),end_at=end.isoformat(),received_at=(end+timedelta(milliseconds=100)).isoformat(),open='100',high=str(max(101,close)),low='99',close=str(close)))
    def q(at,bid,ask):
        return dict(kind='QUOTE',received_at=at,source_time_kind='BOOK',quote=dict(security_id='123',symbol='NIFTY',expiry='2026-09-29',option_side='CE',source_at=at,bid=bid,ask=ask,bid_quantity=10,ask_quantity=10))
    records += [q('2026-09-22T04:01:59+00:00','99','100'),q('2026-09-22T04:02:01+00:00','99','100'),
                q('2026-09-22T04:02:59+00:00','110','111'),q('2026-09-22T04:03:01+00:00','110','111')]
    records.sort(key=lambda r:datetime.fromisoformat(r['received_at']))
    return dict(experiment=experiment,contracts=contracts,records=records)


class StrategyTests(unittest.TestCase):
    def test_deterministic_roundtrip_costs_and_slippage(self):
        doc=fixture();r=replay(doc)
        self.assertEqual(r,replay(copy.deepcopy(doc)))
        self.assertEqual(r['closed_trades'],1)
        self.assertEqual(r['net_pnl'],'97.00')
        self.assertIsNone(r['replay']['open_position'])

    def test_missing_later_book_leaves_position_open(self):
        doc=fixture();doc['records']=doc['records'][:-1]
        r=replay(doc)
        self.assertEqual(r['closed_trades'],0)
        self.assertIsNotNone(r['replay']['open_position'])

    def test_missing_bar_and_trade_timestamp_rejected(self):
        doc=fixture();del doc['records'][3]
        with self.assertRaises(ValueError):replay(doc)
        doc=fixture();next(x for x in doc['records'] if x['kind']=='QUOTE')['source_time_kind']='LAST_TRADE_ONLY'
        with self.assertRaises(ValueError):replay(doc)

    def test_recorded_bars_require_documented_availability(self):
        doc=fixture();doc['experiment']['data_kind']='RECORDED'
        with self.assertRaises(ValueError):replay(doc)
        for record in doc['records']:
            if record['kind']=='BAR':
                record['available_at']=record['received_at']
        with self.assertRaises(ValueError):replay(doc)
        doc['contracts'][0]['metadata']={'sha256':'a'*64,'tick_unit_verified':True,'tick_divisor':'100'}
        result=replay(doc)
        self.assertEqual(result['closed_trades'],1)
        delayed=fixture();delayed['experiment']['data_kind']='RECORDED'
        for record in delayed['records']:
            if record['kind']=='BAR':
                record['available_at']=record['received_at']
                if record['end_at']=='2026-09-22T04:00:00+00:00':
                    record['available_at']='2026-09-22T03:59:59+00:00'
        with self.assertRaises(ValueError):replay(delayed)

    def test_future_metadata_and_missing_pre_signal_book_skip(self):
        doc=fixture();doc['contracts'][0]['valid_from']='2026-09-22T05:00:00+00:00'
        with self.assertRaises(ValueError):replay(doc)
        doc=fixture();doc['records']=[r for r in doc['records'] if r['received_at']!='2026-09-22T04:01:59+00:00']
        r=replay(doc);self.assertEqual(r['closed_trades'],0)
        self.assertIn('NO_FRESH_PRE_SIGNAL_BOOK',[s['reason'] for s in r['strategy_audit']['skipped']])

    def test_no_future_price_used_for_limit(self):
        doc=fixture()
        q=next(r for r in doc['records'] if r['received_at']=='2026-09-22T04:02:01+00:00')
        q['quote']['ask']='105'
        r=replay(doc)
        self.assertEqual(r['replay']['results'][0]['reason'],'LIMIT_NOT_MARKETABLE')
        self.assertEqual(r['closed_trades'],0)

    def test_expiry_selection_lower_strike_tie_and_bearish_path(self):
        doc=fixture();base=doc['contracts'][0]
        doc['contracts'] += [dict(base,security_id='124',strike='103'),
                             dict(base,security_id='125',expiry='2026-09-22',strike='102'),
                             dict(base,security_id='126',expiry='2026-10-06',strike='102')]
        self.assertEqual(replay(doc)['closed_trades'],1)
        doc=fixture();doc['contracts'][0]['option_side']='PE'
        for r in doc['records']:
            if r['kind']=='QUOTE':r['quote']['option_side']='PE'
            elif r['close']=='102':r.update(close='98',low='98')
        self.assertEqual(replay(doc)['closed_trades'],1)
