import logging
import asyncio
from datetime import date, timedelta
from typing import Literal
from fastapi import Query
from fastapi import APIRouter, HTTPException, Request
from app.models.schemas import DashboardResponse, HistoryResponse
from app.services.market_data import ProviderError
from pydantic import BaseModel, ConfigDict
from urllib.parse import urlsplit

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


async def practice_call(request, operation, *args):
    from fastapi.responses import JSONResponse
    from app.services.options_ledger import RevisionConflict
    service = getattr(request.app.state, 'options_practice', None)
    if service is None:
        raise HTTPException(status_code=503, detail='Synthetic practice storage is not configured.')
    try:
        result = await asyncio.to_thread(getattr(service, operation), *args)
        return JSONResponse(result, headers={'Cache-Control': 'no-store'})
    except RevisionConflict:
        raise HTTPException(status_code=409, detail='Practice account changed. Reload before the next step.') from None
    except (ValueError, KeyError, TypeError):
        raise HTTPException(status_code=422, detail='Invalid practice step, account or assumptions.') from None
    except Exception:
        raise HTTPException(status_code=503, detail='Practice storage unavailable. Reload before retrying.') from None


async def practice_body(request):
    import json
    from app.services.options_ledger_cli import unique_keys
    paper_control_origin(request)
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data) > 8192:
            raise HTTPException(status_code=413, detail='Practice request too large.')
    try:
        body = json.loads(data, object_pairs_hook=unique_keys)
        if not isinstance(body, dict) or body.get('assumptions_accepted') is not True:
            raise ValueError()
        return body
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(status_code=422, detail='Accept synthetic practice assumptions and use a valid request.') from None


@router.get('/options-practice')
async def options_practice_status(request: Request):
    return await practice_call(request, 'status')


@router.post('/options-practice/create')
async def options_practice_create(request: Request):
    body = await practice_body(request)
    if set(body) != {'config', 'assumptions_accepted'}:
        raise HTTPException(status_code=422, detail='Provide explicit practice assumptions.')
    return await practice_call(request, 'create', body['config'])


@router.post('/options-practice/step')
async def options_practice_step(request: Request):
    body = await practice_body(request)
    keys = ('request_id', 'revision', 'action', 'symbol', 'side', 'stop', 'target')
    if set(body) != set(keys)|{'assumptions_accepted'}:
        raise HTTPException(status_code=422, detail='Provide a complete practice step.')
    return await practice_call(request, 'command', *(body[key] for key in keys))


@router.get('/options-practice/export')
async def options_practice_export(request: Request):
    return await practice_call(request, 'export')


@router.get('/options-lab')
async def options_lab_status(request: Request):
    from fastapi.responses import JSONResponse
    from app.services.options_simulation import DEFAULTS, SCENARIOS, VERSION
    from app.services.options_decision import market_options_readiness
    recorder = getattr(request.app.state, 'options_evidence', None)
    return JSONResponse({'schema': VERSION, 'scenarios': SCENARIOS, 'defaults': DEFAULTS,
        'capture': recorder.status() if recorder else None, 'market_paper_available': False,
        'probability_available': False, 'live_order_execution': False,
        'market_readiness': market_options_readiness()}, headers={'Cache-Control': 'no-store'})


@router.get('/options-lab/evidence')
async def options_lab_evidence(request: Request, after: int = Query(default=0, ge=0), limit: int = Query(default=5, ge=1, le=5)):
    from fastapi.responses import JSONResponse
    recorder = getattr(request.app.state, 'options_evidence', None)
    try:
        rows = await asyncio.to_thread(recorder.read, after, limit) if recorder else []
        return JSONResponse({'events': rows, 'next_after': rows[-1]['sequence'] if rows else after,
            'note': 'Normalized observations only. No verified exchange book time, trade prints or complete coverage.'}, headers={'Cache-Control': 'no-store'})
    except Exception:
        raise HTTPException(status_code=503, detail='Options evidence storage unavailable.') from None


@router.get('/options-lab/quality')
async def options_lab_quality(request: Request, day: date | None = None):
    from fastapi.responses import JSONResponse
    from app.services.market_data import utcnow, IST
    now = utcnow()
    today = now.astimezone(IST).date()
    day = day or today
    if not today-timedelta(days=30) <= day <= today:
        raise HTTPException(status_code=422, detail='Choose today or a date within the previous 30 days.')
    recorder = getattr(request.app.state, 'options_evidence', None)
    if recorder is None:
        raise HTTPException(status_code=503, detail='Options recorder unavailable.')
    try:
        report = await recorder.quality_report(day, now)
        return JSONResponse(report, headers={'Cache-Control': 'no-store'})
    except Exception:
        raise HTTPException(status_code=503, detail='Options quality report unavailable.') from None


class OptionsSimulationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    side: Literal['CE', 'PE']
    scenario: Literal['target', 'stop_gap', 'iv_crush', 'wide_spread', 'stale', 'missing_bid', 'risk_cap', 'restart_gap', 'expiry_day', 'cooldown']
    assumptions_accepted: bool
    config: dict


@router.post('/options-lab/simulate')
async def options_lab_simulate(request: Request, body: OptionsSimulationRequest):
    from fastapi.responses import JSONResponse
    from app.services.options_simulation import simulate
    paper_control_origin(request)
    if body.assumptions_accepted is not True:
        raise HTTPException(status_code=422, detail='Accept the fabricated data and illustrative fill/cost assumptions.')
    try:
        result = simulate(body.side, body.scenario, body.config)
        return JSONResponse(result, headers={'Cache-Control': 'no-store'})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get('/paper-bot')
async def paper_bot_status(request: Request):
    return await asyncio.to_thread(request.app.state.paper_telegram.status)


@router.get('/paper-bot/series')
async def paper_bot_series(request: Request):
    from fastapi.responses import JSONResponse
    status=await asyncio.to_thread(equity_paper_service(request).status)
    account=status.get('account')
    try:
        points=await asyncio.to_thread(request.app.state.paper_telegram.series,account['account_id'] if account else None)
        return JSONResponse({'account_id':account['account_id'] if account else None,'points':points,'kind':'RECORDED_PAPER_MARKS','note':'Bot-observed snapshots only; gaps stay missing. This is not a stock-price or exchange-equity series.'},headers={'Cache-Control':'no-store'})
    except Exception:raise HTTPException(status_code=503,detail='Recorded paper chart unavailable.') from None


@router.get('/chart-bot')
async def chart_bot_status(request: Request):
    return await asyncio.to_thread(request.app.state.chart_telegram.status)


@router.get('/chart-bot/preview/{symbol}.png')
async def chart_bot_preview(request: Request, symbol: str, minutes: int = 5):
    from fastapi.responses import Response
    from app.services.chart_image import chart_data, render_chart
    from app.services.market_data import utcnow
    if symbol not in ('NIFTY','BANKNIFTY','SENSEX') or minutes not in (5,15):
        raise HTTPException(status_code=422, detail='Choose NIFTY, BANKNIFTY or SENSEX and 5m/15m.')
    if getattr(request.app.state,'chart_preview_busy',False):
        raise HTTPException(status_code=409, detail='A chart preview is already rendering.')
    request.app.state.chart_preview_busy=True
    render_task=None
    try:
        snapshot=await request.app.state.dashboard.get(symbol)
        payload=chart_data(snapshot,minutes,utcnow())
        render_task=asyncio.create_task(asyncio.to_thread(render_chart,payload))
        def release(task):
            request.app.state.chart_preview_busy=False
            if not task.cancelled():task.exception()
        render_task.add_done_callback(release)
        content=await asyncio.shield(render_task)
        return Response(content,media_type='image/png',headers={'Cache-Control':'no-store'})
    except Exception:
        raise HTTPException(status_code=503, detail='Fresh complete chart evidence or rendering unavailable. No fallback image.') from None
    finally:
        if render_task is None:request.app.state.chart_preview_busy=False


@router.get('/chart-bot/data/{symbol}')
async def chart_bot_data(request: Request, symbol: str, minutes: int = 5, review: bool = False):
    from app.services.chart_message import chart_payload
    from app.services.market_data import utcnow
    if symbol not in ('NIFTY','BANKNIFTY','SENSEX') or minutes not in (5,15):
        raise HTTPException(status_code=422, detail='Choose a supported index and 5m/15m.')
    try:
        snapshot=await request.app.state.dashboard.get(symbol)
        return chart_payload(snapshot,minutes,utcnow(),allow_review=review)
    except Exception:
        raise HTTPException(status_code=503, detail='Complete chart evidence is unavailable. No simulated fallback.') from None


class EquityPaperRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    config: dict


def equity_paper_service(request):
    current = getattr(request.app.state, 'equity_paper', None)
    if current is None:
        raise HTTPException(status_code=503, detail='Persistent paper storage is unavailable.')
    return current


def paper_control_origin(request):
    try:
        origin = urlsplit(request.headers.get('origin', ''))
    except ValueError:
        raise HTTPException(status_code=403, detail='Invalid paper control origin.') from None
    if (request.headers.get('x-desk-paper') != '1' or origin.scheme not in ('http', 'https')
            or origin.netloc != request.headers.get('host') or origin.username or origin.password or origin.path not in ('', '/') or origin.query or origin.fragment):
        raise HTTPException(status_code=403, detail='Paper controls require a same-origin dashboard request.')


@router.get('/equities/research')
async def equities_research(request: Request, symbols: str = 'HDFCBANK,ICICIBANK,INFY,RELIANCE,TCS'):
    from app.services.equity_research import watchlist
    try:
        chosen = watchlist(symbols)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return await request.app.state.equities.snapshot(chosen)


@router.get('/equities/paper')
async def equities_paper(request: Request):
    return await asyncio.to_thread(equity_paper_service(request).status)


@router.get('/equities/paper/qualification')
async def equities_paper_qualification(request: Request):
    return await asyncio.to_thread(equity_paper_service(request).qualification)


@router.post('/equities/history')
async def equities_history(request: Request):
    paper_control_origin(request)
    try:
        body = await bounded_study_body(request)
        if set(body) != {'symbol','start','end'}:
            raise ValueError('Choose symbol, start and exclusive end date.')
        return await request.app.state.equities.historical(body['symbol'],body['start'],body['end'])
    except (ValueError, TypeError, KeyError):
        raise HTTPException(status_code=422, detail='Historical data request unavailable or invalid. Choose one NSE cash symbol and 1–45 completed calendar days; retry after active data work.') from None
    except Exception:
        raise HTTPException(status_code=502, detail='Historical source unavailable. No substitute or private diagnostics returned.') from None


async def bounded_study_body(request):
    import json
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data)>4*1024*1024:
            raise HTTPException(status_code=413,detail='Study input exceeds 4 MiB.')
    def reject(value):
        raise ValueError('Nonfinite JSON is unsupported.')
    body=json.loads(data,parse_constant=reject)
    if not isinstance(body,dict):
        raise ValueError('Expected a study object.')
    return body


@router.post('/equities/audit')
async def equities_audit(request: Request):
    from app.services.equity_audit import audit_dataset
    from app.services.market_data import utcnow
    paper_control_origin(request)
    if getattr(request.app.state, 'equity_study_busy', False):
        raise HTTPException(status_code=409, detail='Another data audit or study is running. Please wait.')
    request.app.state.equity_study_busy = True
    try:
        body = await bounded_study_body(request)
        return await asyncio.to_thread(audit_dataset, body['dataset'], utcnow())
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        raise HTTPException(status_code=422, detail='Dataset audit unavailable. Use ordered completed NSE EQ bars and declared weekday dates.') from None
    finally:
        request.app.state.equity_study_busy = False


@router.post('/equities/backtest')
async def equities_backtest(request: Request):
    from app.services.equity_backtest import backtest
    from app.services.market_data import utcnow
    paper_control_origin(request)
    if getattr(request.app.state,'equity_study_busy',False):
        raise HTTPException(status_code=409,detail='Another historical study is running. Please wait.')
    request.app.state.equity_study_busy=True
    try:
        body=await bounded_study_body(request)
        return await asyncio.to_thread(backtest,body['dataset'],body['config'],utcnow())
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError,OverflowError):
        raise HTTPException(status_code=422,detail='Invalid study data or assumptions. Use an explicit NSE EQ dataset with ordered completed bars, declared sessions and a smaller holdout.') from None
    finally:
        request.app.state.equity_study_busy=False


@router.post('/equities/paper/start')
async def equities_paper_start(body: EquityPaperRequest, request: Request):
    paper_control_origin(request)
    current = equity_paper_service(request)
    if not request.app.state.equities.available:
        raise HTTPException(status_code=409, detail='Dhan cash data is required. No mock fallback or real orders.')
    try:
        return await asyncio.to_thread(current.configure, body.config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get('/equities/paper/recording')
async def equities_paper_recording(request: Request):
    try:
        return await asyncio.to_thread(equity_paper_service(request).export_recording)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.post('/equities/paper/replay')
async def equities_paper_replay(request: Request):
    paper_control_origin(request)
    try:
        return await asyncio.to_thread(equity_paper_service(request).replay_report)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.post('/equities/paper/pause')
async def equities_paper_pause(request: Request):
    paper_control_origin(request)
    return await asyncio.to_thread(equity_paper_service(request).pause)


@router.post('/equities/paper/exit')
async def equities_paper_exit(request: Request):
    paper_control_origin(request)
    return await asyncio.to_thread(equity_paper_service(request).pause, True)


def service(request: Request):
    return request.app.state.dashboard


def normalize_symbol(symbol: str, request: Request):
    normalized = symbol.upper()
    if normalized not in service(request).provider.supported_symbols():
        raise HTTPException(status_code=404, detail="Unsupported or unconfigured index")
    return normalized


async def read_dashboard(symbol, request):
    normalized = normalize_symbol(symbol, request)
    try:
        return await service(request).get(normalized)
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc),
                            headers={"Retry-After": str(int(exc.retry_after))}) from None
    except Exception as exc:
        # Type only: third-party exception strings may contain secrets or URLs.
        logger.error("Dashboard failure: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Market-data response could not be processed") from None


@router.get("/health")
async def health():
    return {"status": "ok", "scope": "process_liveness"}


@router.get('/paper-plans')
async def paper_plan_review(request: Request, day: date | None = None):
    from app.services import paper_plans
    from app.services.market_data import utcnow, IST
    monitor=request.app.state.notifications
    if monitor is None:return {'enabled':False,'items':[],'note':'Market monitor is disabled; paper plans are not recorded.'}
    now=utcnow()
    try:
        result=await asyncio.to_thread(paper_plans.report,monitor.path,str(day or now.astimezone(IST).date()),now)
    except Exception:
        raise HTTPException(status_code=503,detail='Paper-plan journal unavailable') from None
    return dict(result,enabled=True,error=monitor.paper_error)


@router.get("/reference-levels")
async def reference_levels(request: Request):
    return await request.app.state.reference_levels.get()


@router.get("/news")
async def news(request: Request):
    result = await request.app.state.news.get()
    return {k: v for k, v in result.items() if k != "monitor_items"}


@router.get("/auth/status")
async def auth_status(request: Request):
    auth = getattr(service(request).provider, "auth", None)
    return auth.status() if auth else {"auto_renew_enabled":False,"error":None,"provider":service(request).provider_name}


@router.get("/notifications")
async def notifications(request: Request):
    monitor = request.app.state.notifications
    if monitor:
        return await monitor.status()
    return {"enabled":False,"items":[],"errors":{},"last_checked":{},"telegram_enabled":False,
            "delivery_error":None,"schedule":"Notifications disabled or provider is simulated."}


@router.get("/context")
async def context(request: Request):
    current = service(request)
    return {"provider": current.provider_name, "symbols": current.provider.supported_symbols(),
            "refresh_seconds": 5, "order_execution": False}


@router.get("/alert-performance")
async def alert_performance(request: Request, end: date | None = None,
                            days: int = Query(default=7,ge=1,le=31), group: Literal['day','week']='day'):
    from app.services.alert_performance import report
    from app.services.market_data import utcnow,IST
    monitor=request.app.state.notifications
    if not monitor:return {'enabled':False,'items':[],'note':'Monitoring disabled.'}
    now=utcnow();end=end or now.astimezone(IST).date()
    result=await asyncio.to_thread(report,monitor.path,end-timedelta(days=days-1),end,group,now)
    return {'enabled':True,**result}


@router.get("/dashboard/{symbol}", response_model=DashboardResponse)
async def dashboard(symbol: str, request: Request):
    return await read_dashboard(symbol, request)


@router.get("/overview")
async def overview(request: Request):
    async def one(symbol):
        try:
            result = await service(request).get(symbol)
            return {"symbol":symbol,"spot":result.market.spot,"change":result.market.change,"change_pct":result.market.change_pct,
                    "status":result.quality.status,"source_at":result.quality.quote_source_at,
                    "setups":result.research.setups if result.research else []}
        except Exception:
            return {"symbol":symbol,"spot":None,"change":None,"change_pct":None,"status":"unavailable","source_at":None}
    return await asyncio.gather(*(one(s) for s in service(request).provider.supported_symbols()))


@router.get("/market/{symbol}")
async def market(symbol: str, request: Request):
    return (await read_dashboard(symbol, request)).market


@router.get("/history/{symbol}", response_model=HistoryResponse)
async def history(symbol: str, request: Request):
    normalized = normalize_symbol(symbol, request)
    try:
        return await service(request).history(normalized)
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=502, detail="Historical market data could not be processed") from None


@router.get("/options/{symbol}")
async def options(symbol: str, request: Request):
    return (await read_dashboard(symbol, request)).options


@router.get("/option-expiries/{symbol}")
async def option_expiries(symbol: str, request: Request):
    symbol = normalize_symbol(symbol, request)
    provider = service(request).provider
    if not callable(getattr(provider, "explorer_expiries", None)):
        raise HTTPException(status_code=400, detail="Expiry explorer is available for Dhan only")
    try:
        return {"symbol": symbol, "expiries": await provider.explorer_expiries(symbol)}
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=502, detail="Expiry list unavailable") from None


@router.get("/option-explorer/{symbol}")
async def option_explorer(symbol: str, request: Request, expiry: str):
    symbol = normalize_symbol(symbol, request)
    provider = service(request).provider
    if not callable(getattr(provider, "explorer_expiries", None)):
        raise HTTPException(status_code=400, detail="Expiry explorer is available for Dhan only")
    try:
        if expiry not in await provider.explorer_expiries(symbol):
            raise ProviderError("Select an expiry listed in the explorer", status_code=400)
        chain = await provider.option_chain(symbol, expiry=expiry)
        return await request.app.state.contract_metadata.enrich(chain)
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=502, detail="Option explorer unavailable") from None


@router.get("/option-chart/{symbol}")
async def option_chart(symbol: str, request: Request, expiry: str, strike: float, side: str):
    from app.services.market_data import utcnow
    from app.services.option_chart import option_research
    symbol=normalize_symbol(symbol,request)
    provider=service(request).provider
    if side not in ("ce","pe") or not callable(getattr(provider,"option_candles",None)):
        raise HTTPException(status_code=400,detail="Choose a Dhan CE or PE contract")
    try:
        if expiry not in await provider.explorer_expiries(symbol):
            raise ProviderError("Expiry no longer listed",status_code=400)
        chain=await provider.option_chain(symbol,expiry=expiry)
        enriched=await request.app.state.contract_metadata.enrich(chain)
        row=next((r for r in enriched['options'].rows if r.strike==strike),None)
        if not row or not getattr(row,side+'_lot_size') or not getattr(row,side+'_security_id'):
            raise ProviderError("Exact contract metadata unavailable; no nearby substitution",status_code=400)
        sid=getattr(row,side+'_security_id')
        candles=await provider.option_candles(symbol,sid)
        now=utcnow()
        research=await asyncio.to_thread(option_research,candles,now)
        frame=next(f for f in research.frames if f.minutes==5)
        usable=bool(frame.as_of and frame.history_complete and frame.direction not in ('STALE','WARMING UP','INCOMPLETE HISTORY') and 0<=(now-frame.as_of).total_seconds()<=420)
        return {'symbol':symbol,'expiry':expiry,'strike':strike,'side':side,'security_id':sid,
                'research':research,'usable':usable,'received_at':now,'telegram_monitored':False}
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code,detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=502,detail="Exact option chart unavailable") from None


@router.get("/alerts/{symbol}")
async def alerts(symbol: str, request: Request):
    return (await read_dashboard(symbol, request)).alerts


@router.get("/ready/{symbol}")
async def ready(symbol: str, request: Request):
    result = await read_dashboard(symbol, request)
    if not result.quality.usable_for_analysis:
        raise HTTPException(status_code=503, detail={"status": result.quality.status, "issues": result.quality.issues})
    return {"status": result.quality.status, "simulated": result.provider == "mock", "snapshot_id": result.snapshot_id}


@router.get("/diagnostics")
async def diagnostics(request: Request):
    return service(request).stats()


@router.get('/stream-quality')
async def stream_quality(request: Request, day: date | None = None):
    from app.services.market_data import utcnow,IST
    recorder=getattr(service(request).provider,'stream_quality',None)
    if recorder is None:
        return {'available':False,'reason':'Dhan shadow stream is not configured.'}
    try:return await recorder.report(day or utcnow().astimezone(IST).date())
    except Exception:raise HTTPException(status_code=503,detail='Stream quality archive unavailable') from None


@router.get('/watch-history')
async def watch_history(request: Request, symbol: str | None = None):
    log=getattr(service(request),'watch_log',None)
    if log is None:
        return {'available':False,'reason':'Setup history needs a live provider with a snapshot store.'}
    normalized=normalize_symbol(symbol, request) if symbol else None
    try:return dict(available=True,summary=await asyncio.to_thread(log.summarize,normalized),recent=await log.recent(normalized,20))
    except Exception:raise HTTPException(status_code=503,detail='Setup history unavailable') from None


@router.get('/futures/status')
async def futures_status(request: Request, day: date | None = None):
    recorder=getattr(service(request).provider,'futures_recorder',None)
    if recorder is None:
        return {'available':False,'reason':'Futures recorder needs the Dhan stream.'}
    try:return dict(await recorder.status(day.isoformat() if day else None),available=True)
    except Exception:raise HTTPException(status_code=503,detail='Futures archive unavailable') from None


@router.get("/debug/dhan/{symbol}")
async def debug_dhan(symbol: str, request: Request):
    normalized = normalize_symbol(symbol, request)
    current = service(request)
    if current.provider_name != "dhan":
        raise HTTPException(status_code=400, detail="Dhan diagnostics require the Dhan provider")
    try:
        return await current.provider.debug_option_chain(normalized)
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from None


@router.get("/journal/{symbol}")
async def journal(symbol: str, request: Request):
    symbol=normalize_symbol(symbol,request)
    monitor=request.app.state.notifications
    return await monitor.journal(symbol) if monitor else {"symbol":symbol,"items":[],"note":"Monitoring disabled."}

@router.get("/contract-timeline/{symbol}")
async def contract_timeline(symbol: str, request: Request):
    symbol=normalize_symbol(symbol,request)
    current=service(request)
    if not current.store:return {"symbol":symbol,"status":"recording_disabled","comparisons":[]}
    return await current.store.timeline(current.provider_name,symbol)


@router.get("/recorder/health")
async def recorder_status(request: Request):
    from app.services.market_data import utcnow
    from app.services.recorder_health import recorder_health
    current=service(request)
    if not current.store:return {"status":"recording_disabled","symbols":[]}
    result=await asyncio.to_thread(recorder_health,current.store.path,utcnow())
    return JSONResponse(result,headers={'Cache-Control':'no-store'})


@router.get("/news-notifications")
async def news_notifications(request: Request):
    return request.app.state.news_notifications.status()


@router.get('/market-context')
async def market_context(request: Request):
    # Reads the shared cache only; page reloads never cause NSE requests/sends.
    return request.app.state.market_context.status()
