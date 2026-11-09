from datetime import timedelta
import asyncio
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.services.dhan_provider import DhanProvider
from app.services.market_data import ProviderError
from app.services.options_evidence import OptionsEvidence
from app.services.options_quotes import ExactQuoteSampler, project_quote, session_open
from test_options_catalog import NOW, changed, catalog


def inputs(spot=25000, offset=0, symbol='NIFTY'):
    base = 80000 if symbol == 'BANKNIFTY' else 100
    rows = [NS(strike=24900+i*50, ce_security_id=str(base+i*2), pe_security_id=str(base+i*2+1)) for i in range(6)]
    return NS(simulated=False, quote=NS(spot=spot, source_at=NOW+timedelta(seconds=offset)),
        chain=NS(symbol=symbol, expiry='2026-11-17', received_at=NOW+timedelta(seconds=offset), rows=rows))


def seed(spot=25000, symbol='NIFTY'):
    source = inputs(spot, symbol=symbol)
    return dict(expiry=source.chain.expiry, spot=spot, symbol=symbol,
        rows=[dict(strike=r.strike, CE=r.ce_security_id, PE=r.pe_security_id) for r in source.chain.rows])


def metadata():
    rows = [changed(SECURITY_ID=str(100+i*2+j), STRIKE_PRICE=str(24900+i*50), OPTION_TYPE=side)
            for i in range(6) for j, side in enumerate(('CE', 'PE'))]
    rows.append(changed(SECURITY_ID='61471', INSTRUMENT='FUTIDX', SM_EXPIRY_DATE='2026-11-23',
        STRIKE_PRICE='-0.01000', OPTION_TYPE='XX', TICK_SIZE='10.0000'))
    return catalog(rows)


def multi_metadata():
    rows = []
    for symbol, exchange, underlying, base, future_id in (
            ('NIFTY', 'NSE', '26000', 100, '61471'),
            ('BANKNIFTY', 'NSE', '26009', 80000, '61472'),
            ('SENSEX', 'BSE', '51', 100, '61471')):
        for i in range(6):
            for j, side in enumerate(('CE', 'PE')):
                rows.append(changed(EXCH_ID=exchange, UNDERLYING_SYMBOL=symbol,
                    UNDERLYING_SECURITY_ID=underlying, SECURITY_ID=str(base+i*2+j),
                    STRIKE_PRICE=str(24900+i*50), OPTION_TYPE=side))
        rows.append(changed(EXCH_ID=exchange, UNDERLYING_SYMBOL=symbol,
            UNDERLYING_SECURITY_ID=underlying, SECURITY_ID=future_id,
            INSTRUMENT='FUTIDX', SM_EXPIRY_DATE='2026-11-23',
            STRIKE_PRICE='-0.01000', OPTION_TYPE='XX', TICK_SIZE='10.0000'))
    return catalog(rows)


class QuoteProjectionTests(unittest.TestCase):
    def test_missing_zero_and_private_fields(self):
        result = project_quote({'oi': 0, 'volume': None, 'last_price': 0, 'secret': 'PRIVATE',
            'last_trade_time': '01/01/1980 00:00:00',
            'depth': {'buy': [{'price': 0, 'quantity': 0, 'orders': 0}]}}, '104', NOW)
        self.assertEqual(result['oi'], 0)
        self.assertIsNone(result['volume'])
        self.assertIsNone(result['last_price'])
        self.assertIsNone(result['displayed_depth']['buy'][0]['price'])
        self.assertEqual(result['displayed_depth']['buy'][0]['quantity'], 0)
        self.assertIsNone(result['last_trade_at'])
        self.assertIn('TWO_SIDED_BOOK_UNAVAILABLE', result['issues'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_trade_clock_never_becomes_book_clock_and_depth_bounded(self):
        raw = dict(last_trade_time=NOW.isoformat(), volume=123, oi=456,
            depth={'buy':[dict(price=99-i, quantity=10, orders=1) for i in range(8)],
                   'sell':[dict(price=100+i, quantity=20, orders=1) for i in range(8)]})
        result = project_quote(raw, '104', NOW)
        self.assertEqual(len(result['displayed_depth']['buy']), 5)
        self.assertEqual(result['issues'], [])
        self.assertIsNone(result['book_source_at'])
        self.assertFalse(result['trade_print'] or result['executable_book_verified'])
        raw['last_trade_time'] = (NOW+timedelta(seconds=1)).isoformat()
        self.assertIn('TRADE_TIME_STALE_OR_FUTURE', project_quote(raw, '104', NOW)['issues'])

    def test_bad_numbers_crossed_and_unsorted_depth(self):
        raw = dict(volume=True, oi=float('nan'), last_quantity=-1,
            depth={'buy':[dict(price=102),dict(price=103)], 'sell':[dict(price=101)]})
        result = project_quote(raw, '104', NOW)
        self.assertIsNone(result['volume'])
        self.assertIsNone(result['oi'])
        self.assertIsNone(result['last_quantity'])
        self.assertIn('LOCKED_OR_CROSSED_BOOK', result['issues'])
        self.assertIn('DEPTH_ORDER_INVALID', result['issues'])
        self.assertIn('QUOTE_MISSING', project_quote(None, '104', NOW)['issues'])

    def test_regular_annual_calendar_only(self):
        self.assertTrue(session_open(NOW))
        for now in (NOW.replace(hour=15, minute=30), NOW.replace(hour=9, minute=14),
                    NOW-timedelta(days=2), NOW.replace(year=2027), NOW.replace(month=1, day=26)):
            self.assertFalse(session_open(now))


class ExactSamplerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.e = OptionsEvidence(Path(self.temp.name)/'capture.sqlite', enabled=True)
        await self.e.start()
        self.c = metadata()
        self.p = NS(evidence_quotes=AsyncMock(return_value=[dict(security_id='104', book_source_at=None)]))
        self.s = ExactQuoteSampler(self.e, self.c, self.p, enabled=True)
        self.clock = patch('app.services.options_quotes.utcnow', return_value=NOW)
        self.clock.start()

    async def asyncTearDown(self):
        await self.s.close()
        await self.e.close()
        self.clock.stop()
        self.temp.cleanup()

    async def test_cohort_durable_before_quote_and_stable_across_atm_and_restart(self):
        async def request(ids):
            self.assertIsNotNone(self.e.latest('QUOTE_COHORT'))
            return [dict(security_id=i) for i in ids]
        self.p.evidence_quotes.side_effect = request
        await self.s.sample(seed(), NOW)
        first = self.p.evidence_quotes.call_args.args[0]
        self.assertEqual(len(first), 7)
        cohort = self.e.latest('QUOTE_COHORT')['payload']
        restarted = ExactQuoteSampler(self.e, self.c, self.p, enabled=True)
        await restarted.sample(seed(25100), NOW)
        second = self.p.evidence_quotes.call_args.args[0]
        self.assertTrue(set(first) <= set(second))
        self.assertGreater(len(second), len(first))
        self.assertEqual(restarted.cohort, cohort)
        self.assertEqual(self.e.latest('EXACT_QUOTES')['payload']['source_kind'], 'SAMPLED_REST')
        self.assertFalse(self.e.latest('EXACT_QUOTES')['payload']['market_paper_qualified'])

    async def test_no_quote_if_cohort_write_fails(self):
        with patch.object(self.e, 'write', side_effect=OSError('PRIVATE')):
            await self.s.sample(seed(), NOW)
        self.p.evidence_quotes.assert_not_awaited()
        self.assertIsNone(self.s.cohort)
        self.assertNotIn('PRIVATE', self.s.error)

    async def test_identity_change_is_blocked_instead_of_replacing_held_contract(self):
        await self.s.sample(seed(), NOW)
        self.p.evidence_quotes.reset_mock()
        self.c.records['104']['lot_size'] = 75
        await self.s.sample(seed(25100), NOW)
        self.p.evidence_quotes.assert_not_awaited()
        self.assertEqual(self.s.cohort['contracts'][2]['lot_size'], 65)
        self.assertIsNotNone(self.s.error)

    async def test_chain_identity_or_missing_metadata_cannot_select_another_id(self):
        data = seed()
        data['rows'][2]['CE'] = '99999'
        await self.s.sample(data, NOW)
        self.p.evidence_quotes.assert_not_awaited()
        self.assertIsNone(self.e.latest('QUOTE_COHORT'))

    async def test_disabled_stale_mock_and_cadence_no_requests(self):
        self.s.enabled = False
        self.assertFalse(self.s.offer(inputs(), NOW))
        await self.s.sample(seed(), NOW)
        self.s.enabled = True
        self.assertFalse(self.s.offer(inputs(offset=-16), NOW))
        simulated = inputs()
        simulated.simulated = True
        self.assertFalse(self.s.offer(simulated, NOW))
        self.p.evidence_quotes.assert_not_awaited()
        self.assertTrue(self.s.offer(inputs(), NOW))
        await self.s.task
        self.assertFalse(self.s.offer(inputs(), NOW))
        self.assertEqual(self.p.evidence_quotes.await_count, 1)

    async def test_late_response_and_source_failure_do_not_create_quote_event(self):
        async def late(ids):
            self.clock.stop()
            self.clock = patch('app.services.options_quotes.utcnow', return_value=NOW+timedelta(seconds=16))
            self.clock.start()
            return []
        self.p.evidence_quotes.side_effect = late
        await self.s.sample(seed(), NOW)
        self.assertIsNone(self.e.latest('EXACT_QUOTES'))
        self.assertIsNotNone(self.e.latest('QUOTE_COHORT'))
        self.assertEqual(self.e.dropped, 1)

    async def test_future_dated_retained_state_is_blocked(self):
        await self.s.save('QUOTE_COHORT', dict(session_date='2026-11-10', contracts=[]), NOW)
        await self.s.sample(seed(), NOW)
        self.p.evidence_quotes.assert_not_awaited()

    async def test_each_index_uses_a_separate_durable_exchange_cohort(self):
        self.c = multi_metadata()
        self.s.catalog = self.c
        for symbol, kind, segment in (
                ('BANKNIFTY', 'QUOTE_COHORT_BANKNIFTY', 'NSE_FNO'),
                ('SENSEX', 'QUOTE_COHORT_SENSEX', 'BSE_FNO')):
            with self.subTest(symbol=symbol):
                await self.s.sample(seed(symbol=symbol), NOW)
                cohort = self.e.latest(kind)['payload']
                self.assertEqual(cohort['symbol'], symbol)
                self.assertEqual({row['symbol'] for row in cohort['contracts']}, {symbol})
                self.assertEqual({row['segment'] for row in cohort['contracts']}, {segment})
                call = self.p.evidence_quotes.await_args
                if segment == 'BSE_FNO':
                    self.assertEqual(call.kwargs, {'segment': segment})
                else:
                    self.assertEqual(call.kwargs, {})
                quote_event = self.e.latest('EXACT_QUOTES')['payload']
                self.assertEqual(quote_event['symbol'], symbol)
                self.assertEqual(quote_event['segment'], segment)
        self.assertIsNone(self.e.latest('QUOTE_COHORT'))

    async def test_legacy_nifty_cohort_without_symbol_is_restored(self):
        contracts = self.s.select(seed(), NOW)
        legacy = dict(session_date=NOW.date().isoformat(), contracts=contracts)
        await self.s.save('QUOTE_COHORT', legacy, NOW)
        await self.s.sample(seed(25100), NOW)
        self.assertEqual(self.s.cohort, legacy)
        self.assertEqual(self.p.evidence_quotes.await_count, 1)

    async def test_conflicting_index_cohort_is_blocked(self):
        await self.s.save('QUOTE_COHORT_BANKNIFTY',
            dict(session_date=NOW.date().isoformat(), symbol='SENSEX', contracts=[]), NOW)
        self.c = multi_metadata()
        await self.s.sample(seed(symbol='BANKNIFTY'), NOW)
        self.p.evidence_quotes.assert_not_awaited()
        self.assertIsNotNone(self.s.error)

    async def test_refreshes_offer_exact_sampling_for_all_indexes_but_full_chain_stays_nifty(self):
        self.e.quote_sampler = NS(offer=Mock(return_value=True))
        for symbol in ('BANKNIFTY', 'SENSEX'):
            self.assertFalse(self.e.observe(inputs(symbol=symbol), 'dhan', NOW))
        self.assertEqual(self.e.quote_sampler.offer.call_count, 2)
        self.e.quote_sampler.offer.assert_any_call(inputs(symbol='BANKNIFTY'), NOW)
        self.e.quote_sampler.offer.assert_any_call(inputs(symbol='SENSEX'), NOW)
        await self.e.queue.join()
        self.assertFalse(any(row['kind'] == 'CHAIN_SNAPSHOT' for row in self.e.read()))


class ProviderEvidenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_exchange_isolation_for_colliding_security_ids(self):
        provider = DhanProvider.__new__(DhanProvider)
        provider._post = AsyncMock(return_value={'data': {
            'NSE_FNO': {'104': {'oi': 10}}, 'BSE_FNO': {'104': {'oi': 20}}}})
        result = await provider.evidence_quotes(['104'], segment='BSE_FNO')
        provider._post.assert_awaited_once_with('marketfeed/quote', {'BSE_FNO': [104]})
        self.assertEqual(result[0]['oi'], 20)
        provider._post.return_value = {'data': {'NSE_FNO': {'104': {'oi': 10}}}}
        with self.assertRaises(ProviderError):
            await provider.evidence_quotes(['104'], segment='BSE_FNO')

    async def test_invalid_batches_never_reach_provider(self):
        provider = DhanProvider.__new__(DhanProvider)
        provider._post = AsyncMock()
        for ids in (None, '104', {'104': 1}, [['104']], ['9'*5000], ['2147483648']):
            with self.subTest(ids_type=type(ids).__name__):
                with self.assertRaises(ProviderError):
                    await provider.evidence_quotes(ids)
        for segment in ('IDX_I', 'NSE_EQ', '', None, {}):
            with self.assertRaises(ProviderError):
                await provider.evidence_quotes(['104'], segment=segment)
        provider._post.assert_not_awaited()

    async def test_helper_uses_shared_post_pacer_path_and_requested_ids_only(self):
        provider = DhanProvider.__new__(DhanProvider)
        provider._post = AsyncMock(return_value={'data': {'NSE_FNO': {'104': {'oi': 0}, '999': {'secret': 'PRIVATE'}}}})
        result = await provider.evidence_quotes(['104', '105'])
        provider._post.assert_awaited_once_with('marketfeed/quote', {'NSE_FNO': [104, 105]})
        self.assertEqual([q['security_id'] for q in result], ['104', '105'])
        self.assertIn('QUOTE_MISSING', result[1]['issues'])
        self.assertNotIn('PRIVATE', json.dumps(result))
        provider._post.reset_mock()
        for ids in ([], ['104','104'], ['1']*15, ['001'], ['IDX_I'], [True]):
            with self.assertRaises(ProviderError):
                await provider.evidence_quotes(ids)
        provider._post.assert_not_awaited()
