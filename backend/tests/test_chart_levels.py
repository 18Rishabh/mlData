from copy import deepcopy
from datetime import timedelta
import unittest
from app.services.chart_image import chart_data
from app.services.chart_levels import level_map
from tests.test_chart_telegram import fixture,NOW


class ChartLevelTests(unittest.TestCase):
    def data(self):
        data=fixture();close=data['research']['chart_bars']['5'][-1]['close']
        data['research']['zones']=[z for z in data['research']['zones'] if z['kind']=='DEMAND CANDIDATE']
        data['research']['levels']=[{'name':'Previous-day high','price':close-50,'available_at':NOW.replace(hour=9,minute=15).isoformat()},
                                     {'name':'Previous-day low','price':close-200,'available_at':NOW.replace(hour=9,minute=15).isoformat()}]
        data['research']['daily_pivots']={'method':'Classic','source_date':'2026-11-05','levels':[{'name':'R3','price':close+8},{'name':'R2','price':close-20}]}
        return data

    def test_next_above_is_price_ordered_not_claimed_as_confirmed_resistance(self):
        ladder=chart_data(self.data(),5,NOW)['level_map']
        self.assertEqual(ladder['above'][0]['label'],'Pivot R3')
        self.assertEqual(ladder['above'][0]['classification'],'calculated_pivot')
        self.assertEqual(ladder['above'][1]['classification'],'round_reference')
        self.assertEqual([r['price'] for r in ladder['above']],sorted(r['price'] for r in ladder['above']))
        self.assertFalse(ladder['observed_ceiling_available'])
        self.assertEqual({r['classification'] for r in ladder['major']},{'daily_reference'})

    def test_below_direction_descending_and_demand_range_preserved(self):
        ladder=chart_data(self.data(),5,NOW)['level_map'];close=ladder['close']
        self.assertTrue(all(r['price']<close for r in ladder['below']))
        self.assertEqual([r['price'] for r in ladder['below']],sorted([r['price'] for r in ladder['below']],reverse=True))
        zones=[r for r in ladder['below'] if r['classification']=='price_zone']
        for row in zones:self.assertLessEqual(row['low'],row['price']);self.assertEqual(row['price'],row['high'])

    def test_future_pivot_date_and_price_reference_are_excluded(self):
        data=self.data();data['research']['daily_pivots']['source_date']='2026-11-06'
        data['research']['levels'][0]['available_at']=(NOW+timedelta(minutes=5)).isoformat()
        ladder=chart_data(data,5,NOW)['level_map']
        self.assertFalse(any(r['classification']=='calculated_pivot' for r in ladder['above']+ladder['below']))
        self.assertEqual(len(ladder['major']),1)

    def test_observed_ceiling_and_sensex_round_step(self):
        data=self.data();close=data['research']['chart_bars']['5'][-1]['close']
        data['research']['levels'][0]['price']=close+5
        ladder=chart_data(data,5,NOW)['level_map'];self.assertTrue(ladder['observed_ceiling_available'])
        self.assertEqual(ladder['above'][0]['classification'],'daily_reference')
        data['market']['symbol']='SENSEX';data['options']['symbol']='SENSEX'
        ladder=chart_data(data,5,NOW)['level_map']
        for row in ladder['above']:
            if row['classification']=='round_reference':self.assertEqual(row['price']%500,0)

    def test_missing_levels_not_replaced_with_fake_major_support(self):
        data=fixture();data['research']['zones']=[]
        ladder=chart_data(data,5,NOW)['level_map']
        self.assertEqual(ladder['major'],[]);self.assertEqual(ladder['below'],[])
        self.assertTrue(all(r['classification']=='round_reference' for r in ladder['above']))

    def test_ladder_does_not_mutate_data_and_duplicate_prices_are_not_repeated(self):
        data=self.data();before=deepcopy(data)
        close=data['research']['chart_bars']['5'][-1]['close']
        data['research']['daily_pivots']['levels'].append({'name':'duplicate','price':close+8})
        ladder=chart_data(data,5,NOW)['level_map']
        self.assertEqual(len({r['price'] for r in ladder['above']}),len(ladder['above']))
        self.assertEqual(data['research']['levels'],before['research']['levels'])
