from contextlib import asynccontextmanager
from app.api.mcp_routes import router as mcp_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import ROOT_DIR
from app.api.routes import router
from app.api.risk_routes import router as risk_router
from app.api.chain_greek_routes import router as chain_greek_router
from app.core.config import Settings, settings
from app.services.dashboard import DashboardService
from app.services.provider import get_provider, get_provider_name
from app.services.history_store import SnapshotStore
from app.services.notifications import NotificationMonitor
from app.services.reference_levels import ReferenceLevels
from app.services.news import NewsService
from app.services.news_notifications import NewsMonitor
from app.services.contract_metadata import ContractMetadata
from app.services.market_context import MarketContext
from app.services.equity_data import EquityData
from app.services.equity_paper import EquityPaper
from app.services.chart_telegram import ChartTelegram
from app.services.paper_telegram import PaperTelegram
from app.services.options_evidence import OptionsEvidence
from app.services.options_catalog import OptionsCatalog
from app.services.options_quotes import ExactQuoteSampler
from pathlib import Path


def create_app(config: Settings = settings, provider=None):
    @asynccontextmanager
    async def lifespan(app):
        name = get_provider_name(config)
        store = SnapshotStore(config.snapshot_db_path, retention_days=config.snapshot_retention_days) if name != "mock" and config.snapshot_db_path else None
        if store:
            await store.open()
        app.state.dashboard = DashboardService(provider or get_provider(config), name, store)
        from app.services.options_practice import OptionsPractice
        app.state.options_practice = OptionsPractice(Path(config.snapshot_db_path).with_name('synthetic-options-practice.sqlite3')) if config.snapshot_db_path else None
        app.state.options_evidence = OptionsEvidence(config.options_capture_db_path,
            enabled=config.options_capture_enabled and name != 'mock', max_mb=config.options_capture_max_mb, pilot_until=config.options_capture_until)
        await app.state.options_evidence.start()
        app.state.options_catalog = OptionsCatalog(
            enabled=name == 'dhan' and app.state.options_evidence.task is not None,
            sink=app.state.options_evidence)
        app.state.options_evidence.catalog = app.state.options_catalog
        app.state.options_catalog.start()
        app.state.options_evidence.quote_sampler = ExactQuoteSampler(app.state.options_evidence,
            app.state.options_catalog, app.state.dashboard.provider,
            enabled=config.options_quote_capture_enabled and app.state.options_catalog.enabled)
        app.state.dashboard.options_evidence = app.state.options_evidence if app.state.options_evidence.enabled else None
        app.state.chart_telegram = ChartTelegram(app.state.dashboard, config)
        await app.state.chart_telegram.start()
        app.state.reference_levels = ReferenceLevels(app.state.dashboard.provider, config)
        app.state.news = NewsService(config=config)
        app.state.news_notifications = NewsMonitor(app.state.news, config, bars=lambda: app.state.dashboard.news_bars)
        await app.state.news_notifications.start()
        app.state.market_context = MarketContext(config)
        await app.state.market_context.start()
        app.state.contract_metadata = ContractMetadata()
        app.state.equities = EquityData(app.state.dashboard.provider, name)
        app.state.equity_paper = EquityPaper(Path(config.snapshot_db_path).with_name('equity-paper.sqlite3'), app.state.equities) if config.snapshot_db_path else None
        if app.state.equity_paper:
            app.state.equity_paper.start()
        app.state.paper_telegram = PaperTelegram(app.state.equity_paper, config)
        await app.state.paper_telegram.start()
        app.state.dashboard.start_recorder()
        monitor = NotificationMonitor(app.state.dashboard, config) if config.notifications_enabled and name != "mock" else None
        app.state.notifications = monitor
        if monitor:
            await monitor.start()
        auth = getattr(app.state.dashboard.provider, "auth", None)
        if auth:
            await auth.start(monitor.report_auth_problem if monitor else None)
        if hasattr(app.state.dashboard.provider,'start_stream'):
            app.state.dashboard.provider.start_stream()
        try:
            yield
        finally:
            app.state.dashboard.options_evidence = None
            await app.state.options_evidence.quote_sampler.close()
            await app.state.options_catalog.close()
            await app.state.options_evidence.close()
            await app.state.paper_telegram.close()
            await app.state.chart_telegram.close()
            if app.state.equity_paper:
                await app.state.equity_paper.close()
            await app.state.equities.close()
            if auth:
                await auth.close()
            if monitor:
                await monitor.close()
            await app.state.reference_levels.close()
            await app.state.market_context.close()
            await app.state.news_notifications.close()
            await app.state.news.close()
            await app.state.contract_metadata.close()
            await app.state.dashboard.close()

    app = FastAPI(title="F&O Desk API", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=[config.frontend_origin],
        allow_credentials=False, allow_methods=["GET"], allow_headers=["*"],
    )
    app.state.config = config
    app.include_router(mcp_router)
    app.include_router(router)
    app.include_router(risk_router)
    app.include_router(chain_greek_router)

    frontend = ROOT_DIR / "frontend" / "dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="dashboard")
    else:
        @app.get("/")
        async def root():
            return {"name": "F&O Desk API", "docs": "/docs", "provider": get_provider_name(config), "order_execution": False}

    return app


app = create_app()
