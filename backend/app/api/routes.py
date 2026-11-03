import logging
import asyncio
from datetime import date, timedelta
from typing import Literal
from fastapi import Query
from fastapi import APIRouter, HTTPException, Request
from app.models.schemas import DashboardResponse, HistoryResponse
from app.services.market_data import ProviderError

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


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


@router.get("/news-notifications")
async def news_notifications(request: Request):
    return request.app.state.news_notifications.status()


@router.get('/market-context')
async def market_context(request: Request):
    # Reads the shared cache only; page reloads never cause NSE requests/sends.
    return request.app.state.market_context.status()
