from datetime import timedelta
import unittest
from unittest.mock import AsyncMock,patch
from types import SimpleNamespace as NS
from urllib.parse import urlsplit,parse_qs
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.chart_message import chart_explanation,chart_message,chart_payload
from tests.test_chart_telegram import fixture,NOW


class ChartMessageTests(unittest.TestCase):
    def test_explanation_and_safe_button_destinations(self):
        payload=chart_payload(fixture(),5,NOW)
        message=chart_message(payload,'https://desk.example.test')
        self.assertLessEqual(len(message['caption'].encode('utf-16-le'))//2,1024)
        self.assertIn('What it says:',message['caption']);self.assertIn('does not establish clean trend alignment',message['caption'])
        buttons=[b for row in message['reply_markup']['inline_keyboard'] for b in row]
        self.assertEqual(len(buttons),3)
        layouts=[]
        for button in buttons:
            self.assertNotIn('url',button)
            url=urlsplit(button['web_app']['url']);self.assertEqual(url.netloc,'desk.example.test')
            query=parse_qs(url.query);self.assertEqual(query['telegram'],['1']);self.assertEqual(query['view'],['charts']);self.assertEqual(query['symbol'],['NIFTY']);layouts+=query['layout']
        self.assertIn('clean',layouts);self.assertIn('levels',layouts)
        for origin in ('http://desk.test','https://token:secret@desk.test','https://desk.test/?token=secret','javascript:bad'):
            with self.assertRaises(ValueError):chart_message(payload,origin)
        group=chart_message(payload,'https://desk.test',private_chat=False)
        self.assertTrue(all('url' in b and 'web_app' not in b for row in group['reply_markup']['inline_keyboard'] for b in row))

    def test_review_is_explicit_and_mixed_or_missing_dema_remains_unavailable(self):
        data=fixture();data['quality']['usable_for_analysis']=False
        with self.assertRaises(ValueError):chart_payload(data,5,NOW.replace(hour=22))
        payload=chart_payload(data,5,NOW.replace(hour=22),allow_review=True)
        self.assertTrue(payload['historical']);self.assertIn('not a live entry',payload['explanation']['timing'])
        self.assertIn('SESSION REVIEW - NOT LIVE',chart_message(payload,'https://desk.test')['caption'])
        payload['lines']['DEMA50'][-1]=None
        self.assertIn('unavailable',chart_explanation(payload)['trend'])

    def test_data_route_returns_sanitized_read_only_evidence(self):
        app=FastAPI();app.include_router(router);app.state.dashboard=NS(get=AsyncMock(return_value=fixture()))
        with TestClient(app) as client,patch('app.services.market_data.utcnow',return_value=NOW):
            self.assertEqual(client.get('/api/v1/chart-bot/data/NIFTY').status_code,200)
            self.assertEqual(client.get('/api/v1/chart-bot/data/OTHER').status_code,422)
            app.state.dashboard.get.side_effect=RuntimeError('private token-bearing diagnostics')
            r=client.get('/api/v1/chart-bot/data/NIFTY?review=true');self.assertEqual(r.status_code,503);self.assertNotIn('private token',r.text)
