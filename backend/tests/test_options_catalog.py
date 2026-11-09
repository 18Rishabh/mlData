import asyncio
import csv
from datetime import datetime, timedelta
import io
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx

from app.services.market_data import IST
from app.services.options_catalog import CatalogParser, OptionsCatalog, FIELDS
from app.services.options_evidence import OptionsEvidence

NOW = datetime(2026, 11, 9, 10, tzinfo=IST)


def row(**changes):
    return dict(EXCH_ID='NSE', SEGMENT='D', SECURITY_ID='35008', INSTRUMENT='OPTIDX',
        UNDERLYING_SYMBOL='NIFTY', UNDERLYING_SECURITY_ID='26000', LOT_SIZE='65.0',
        SM_EXPIRY_DATE='2026-11-17', STRIKE_PRICE='25000.0000', OPTION_TYPE='CE', TICK_SIZE='5.0000', **changes)


def changed(**changes):
    result = row()
    result.update(changes)
    return result


def encoded(rows):
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=sorted(FIELDS))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def parse(rows):
    parser = CatalogParser()
    data = encoded(rows)
    for i in range(0, len(data), 17):
        parser.feed(data[i:i+17])
    return parser.finish()


def catalog(rows=None):
    result = OptionsCatalog(enabled=True)
    result.records, result.file_hash = parse(rows or [row()])
    result.observed_at = NOW
    return result


class CatalogTests(unittest.TestCase):
    def test_all_indices_exact_matches_and_cross_exchange_id_isolation(self):
        c=catalog([row(), changed(SECURITY_ID='35009',UNDERLYING_SYMBOL='BANKNIFTY',UNDERLYING_SECURITY_ID='26009'),
                   changed(EXCH_ID='BSE',UNDERLYING_SYMBOL='SENSEX',UNDERLYING_SECURITY_ID='51')])
        for symbol,key,exchange in [('NIFTY','35008','NSE'),('BANKNIFTY','35009','NSE'),('SENSEX','35008','BSE')]:
            result=c.match(key,'2026-11-17',25000,'CE',NOW,symbol=symbol)
            self.assertEqual(result['symbol'],symbol)
            self.assertEqual(result['exchange'],exchange)
            self.assertIsNone(result['tick_size_inr'])
        self.assertIsNone(c.match('35009','2026-11-17',25000,'CE',NOW))
        self.assertIsNone(c.match('35008','2026-11-17',25000,'CE',NOW,symbol='BANKNIFTY'))
        self.assertIn('35008',c.records)
        self.assertIn('BSE_FNO:35008',c.records)
        status=c.status(NOW)
        self.assertEqual(status['contracts'],1)  # compatible NIFTY count
        self.assertEqual(status['total_contracts'],3)
        self.assertEqual([r['contracts'] for r in status['indexes']],[1,1,1])
        self.assertEqual([r['exact_quote_sampling_supported'] for r in status['indexes']],[True,True,True])

    def test_bse_conflicts_do_not_poison_nse_and_wrong_exchange_is_rejected(self):
        sensex=changed(EXCH_ID='BSE',UNDERLYING_SYMBOL='SENSEX')
        c=catalog([row(),sensex,dict(sensex,LOT_SIZE='999')])
        self.assertIsNotNone(c.match('35008','2026-11-17',25000,'CE',NOW))
        self.assertIsNone(c.match('35008','2026-11-17',25000,'CE',NOW,symbol='SENSEX'))
        for exchange,symbol in [('NSE','SENSEX'),('BSE','NIFTY'),('BSE','BANKNIFTY')]:
            with self.assertRaises(ValueError):parse([changed(EXCH_ID=exchange,UNDERLYING_SYMBOL=symbol)])

    def test_nearest_future_is_independent_per_index_and_empty_index_is_not_fresh(self):
        future=changed(INSTRUMENT='FUTIDX',OPTION_TYPE='XX',STRIKE_PRICE='-0.01',SECURITY_ID='700')
        c=catalog([future,dict(future,UNDERLYING_SYMBOL='BANKNIFTY',SECURITY_ID='701'),
                   dict(future,EXCH_ID='BSE',UNDERLYING_SYMBOL='SENSEX',SECURITY_ID='700')])
        self.assertEqual(c.near_future(NOW)['symbol'],'NIFTY')
        self.assertEqual(c.near_future(NOW,symbol='BANKNIFTY')['security_id'],'701')
        self.assertEqual(c.near_future(NOW,symbol='SENSEX')['exchange'],'BSE')
        c=catalog()
        self.assertFalse(c.status(NOW)['indexes'][1]['fresh'])
        self.assertIsNone(c.near_future(NOW,symbol='UNKNOWN'))

    def test_exact_identity_raw_tick_and_observed_not_historical(self):
        c = catalog()
        match = c.match('35008', '2026-11-17', 25000, 'ce', NOW)
        self.assertEqual(match['lot_size'], 65)
        self.assertEqual(match['underlying_security_id'], '26000')
        self.assertEqual(match['tick_size_raw'], '5.0000')
        self.assertIsNone(match['tick_size_inr'])
        self.assertEqual(len(match['source_sha256']), 64)
        self.assertFalse(c.status(NOW)['historical_validity_verified'])
        for args in [('13', '2026-11-17', 25000, 'CE'), ('35008', '2026-11-23', 25000, 'CE'),
                     ('35008', '2026-11-17', 25050, 'CE'), ('35008', '2026-11-17', 25000, 'PE')]:
            self.assertIsNone(c.match(*args, NOW))

    def test_stale_future_dated_failed_and_previous_day_metadata_block(self):
        c = catalog()
        for now in (NOW-timedelta(seconds=1), NOW+timedelta(hours=1), NOW+timedelta(days=1)):
            self.assertIsNone(c.match('35008', '2026-11-17', 25000, 'CE', now))
        c.observed_at = NOW.replace(hour=23, minute=55)
        self.assertFalse(c.fresh(c.observed_at+timedelta(minutes=10)))
        c.observed_at, c.error = NOW, 'failure'
        self.assertFalse(c.fresh(NOW))
        c.error, c.enabled = None, False
        self.assertFalse(c.fresh(NOW))

    def test_conflicting_malformed_cross_underlying_duplicates_never_last_win(self):
        good_other = changed(SECURITY_ID='35009', OPTION_TYPE='PE')
        for bad in [changed(LOT_SIZE='75'), changed(LOT_SIZE='nan'),
                    changed(UNDERLYING_SYMBOL='BANKNIFTY'), changed(STRIKE_PRICE='25050')]:
            for rows in ([row(), bad, row(), good_other], [bad, row(), good_other]):
                records, _ = parse(rows)
                self.assertNotIn('35008', records)
                self.assertIn('35009', records)
        records, _ = parse([row(), row()])
        self.assertEqual(len(records), 1)

    def test_invalid_lots_dates_tick_and_side_rejected(self):
        for change in [dict(LOT_SIZE='65.5'), dict(LOT_SIZE='0'), dict(SM_EXPIRY_DATE='Tuesday'),
                       dict(TICK_SIZE='Infinity'), dict(OPTION_TYPE='XX'), dict(UNDERLYING_SECURITY_ID='13x')]:
            with self.assertRaises(ValueError):
                parse([changed(**change)])

    def test_future_selection_actual_expiry_and_ambiguous_expiry_block(self):
        future = changed(SECURITY_ID='61471', INSTRUMENT='FUTIDX', SM_EXPIRY_DATE='2026-11-23',
                         STRIKE_PRICE='-0.01000', OPTION_TYPE='XX', TICK_SIZE='10.0000')
        c = catalog([row(), future, dict(future, SECURITY_ID='58875', SM_EXPIRY_DATE='2026-12-29')])
        self.assertEqual(c.near_future(NOW)['security_id'], '61471')
        self.assertEqual(c.near_future(NOW)['tick_size_raw'], '10.0000')
        self.assertEqual(c.status(NOW)['nearest_future']['expiry'], '2026-11-23')
        c = catalog([future, dict(future, SECURITY_ID='999')])
        self.assertIsNone(c.near_future(NOW))

    def test_parser_bounds_schema_and_complete_file_hash(self):
        from hashlib import sha256
        data = encoded([row()])
        _, digest = parse([row()])
        self.assertEqual(digest, sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            CatalogParser().feed(b'x'*16385)
        with self.assertRaises(ValueError):
            CatalogParser().feed(b'not,a,catalog\n')
        p = CatalogParser()
        p.size = 128*1024*1024
        with self.assertRaises(ValueError):
            p.feed(b'x')
        with self.assertRaises(ValueError):
            p = CatalogParser()
            p.feed(encoded([row()])+b'broken,row\n')


class CatalogLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_creates_no_client_task_or_fetch(self):
        with patch('app.services.options_catalog.httpx.AsyncClient') as client:
            c = OptionsCatalog()
            c.start()
            self.assertFalse(await c.refresh())
            self.assertIsNone(c.task)
            await c.close()
            client.assert_not_called()

    async def test_success_then_failure_withholds_old_records_sanitizes_error(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, content=encoded([row()])) if len(calls) == 1 else httpx.Response(500, text='PRIVATE')
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        sink = Mock()
        c = OptionsCatalog(enabled=True, client=client, sink=sink)
        with patch('app.services.options_catalog.utcnow', return_value=NOW):
            self.assertTrue(await c.refresh())
            self.assertTrue(c.fresh(NOW))
            sink.offer.assert_called_once()
            self.assertFalse(await c.refresh())
            self.assertFalse(c.fresh(NOW))
            self.assertEqual(sink.offer.call_args.args[0], 'CATALOG_UNAVAILABLE')
        self.assertNotIn('PRIVATE', str(c.status(NOW)))
        self.assertEqual(len(c.records), 1)
        self.assertEqual(calls[0].method, 'GET')
        self.assertNotIn('Authorization', calls[0].headers)
        await c.close()

    async def test_worker_cancellation_closes_client(self):
        client = SimpleNamespace(aclose=AsyncMock())
        c = OptionsCatalog(enabled=True, client=client)
        c.refresh = AsyncMock()
        c.start()
        await asyncio.sleep(0)
        await c.close()
        c.refresh.assert_awaited_once()
        client.aclose.assert_awaited_once()
        self.assertIsNone(c.task)

    async def test_snapshot_embeds_observed_metadata_without_changing_chain(self):
        chain = SimpleNamespace(symbol='NIFTY', expiry='2026-11-17',
            rows=[SimpleNamespace(ce_security_id='35008', pe_security_id='missing', strike=25000)],
            model_dump=Mock(return_value={'symbol': 'NIFTY'}))
        inputs = SimpleNamespace(simulated=False, chain=chain,
            quote=SimpleNamespace(model_dump=Mock(return_value={'source_at': None})))
        e = OptionsEvidence('unused.sqlite', enabled=True)
        e.task = Mock()
        e.catalog = catalog()
        e.offer = Mock(return_value=True)
        self.assertTrue(e.observe(inputs, 'dhan', NOW))
        payload = e.offer.call_args.args[1]
        self.assertEqual(payload['observed_contract_metadata'][0]['security_id'], '35008')
        self.assertEqual(payload['unmatched_contracts'], 1)
        self.assertFalse(payload['lot_metadata_verified'])
        self.assertFalse(payload['metadata_historical_validity_verified'])
        self.assertEqual(chain.model_dump.return_value, {'symbol': 'NIFTY'})
