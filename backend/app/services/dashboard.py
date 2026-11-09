import asyncio
import time
import uuid
from datetime import timedelta, time as day_time
from app.models.schemas import DashboardResponse
from app.services.analysis_engine import analyze, build_alerts
from app.services.cache import AsyncTTLCache
from app.services.market_data import ProviderError, utcnow
from app.services.provider import MarketDataProvider
from app.models.schemas import HistoryInputs
from app.services.history_engine import build_history
from app.services.structure_engine import build_research
from app.services.market_data import IST


class DashboardService:
    def __init__(self, provider: MarketDataProvider, provider_name: str, store=None):
        self.provider = provider
        self.provider_name = provider_name
        self.cache = AsyncTTLCache(max_keys=3)
        self.history_cache = AsyncTTLCache(max_keys=3)
        self.store = store
        from app.services.watch_log import WatchLog
        path = getattr(store, 'path', None)
        self.watch_log = WatchLog(path.with_name('watch-history.sqlite3')) if path is not None and provider_name != 'mock' else None
        self.recorder_task = None
        self.recording_error = None
        self.recorded_minutes = {}
        self.refresh_count = 0
        self.last_refresh_ms: float | None = None
        self.last_success_at = None
        self.news_bars = {}
        self.options_evidence = None

    async def _refresh(self, symbol):
        started = time.perf_counter()
        try:
            async with asyncio.timeout(25):
                inputs = await self.provider.fetch(symbol)
        except TimeoutError:
            if self.options_evidence and symbol == 'NIFTY':
                self.options_evidence.failure()
            raise ProviderError("Dashboard refresh exceeded its time budget", status_code=504) from None
        except Exception:
            if self.options_evidence and symbol == 'NIFTY':
                self.options_evidence.failure()
            raise
        self.refresh_count += 1
        self.last_refresh_ms = round((time.perf_counter() - started) * 1000, 2)
        self.last_success_at = utcnow()
        if self.options_evidence:
            # Optional bounded, non-blocking sink. It never initiates a source request.
            try:
                self.options_evidence.observe(inputs, self.provider_name, self.last_success_at)
            except Exception:
                self.options_evidence.failure()
        if not inputs.simulated and self.provider_name != 'mock':
            today = self.last_success_at.astimezone(IST).date()
            self.news_bars[symbol] = [bar for bar in inputs.candles if bar.time.astimezone(IST).date() == today]
        research = build_research(inputs, self.last_success_at)
        if self.store and not inputs.simulated:
            local = self.last_success_at.astimezone(IST)
            stamp = inputs.quote.source_at
            fresh = stamp and -5 <= (self.last_success_at-stamp).total_seconds() <= 15
            minute = inputs.chain.received_at.replace(second=0,microsecond=0)
            key = (symbol, inputs.chain.expiry)
            if (fresh and day_time(9,15) <= local.time().replace(tzinfo=None) <= day_time(15,30)
                    and self.recorded_minutes.get(key) != minute):
                try:
                    await self.store.record(self.provider_name, inputs.chain)
                    self.recorded_minutes[key] = minute
                    self.recording_error = None
                except Exception:
                    self.recording_error = "Chain snapshot could not be saved; history has a recording gap."
        return inputs, uuid.uuid4().hex, self.last_success_at, research

    async def get(self, symbol):
        inputs, revision, created_at, research = await self.cache.get(symbol, 3.1, lambda: self._refresh(symbol), error_ttl=3.1)
        # Re-evaluate age on cache reads, so an old success cannot bypass freshness.
        market, quality = analyze(inputs, utcnow())
        research = research.model_copy(deep=True)
        research.live_usable = quality.usable_for_analysis
        if not quality.usable_for_analysis or self.provider_name == 'mock':
            for watch in research.level_watch.values():
                watch.update(status='UNAVAILABLE', events=[], reason='Live interpretation paused: fresh, complete live inputs required.')
        from app.services.candle_patterns import developing_candle
        if quality.usable_for_analysis and self.provider_name != 'mock':
            research.developing_candles = {str(m): p for m in (5,15)
                if (p := developing_candle(inputs.candles,m,utcnow())) is not None}
        else:
            research.developing_candles = {}
        from app.services.market_view import assess_market
        research.market_view = assess_market(inputs, research, quality, utcnow())
        from app.services.option_watch import option_watch
        research.market_view["option_watch"] = option_watch(inputs.chain, research.market_view, quality.usable_for_analysis, utcnow())
        from app.services.option_observations import observe
        baseline = earlier = None
        observation_usable = quality.usable_for_analysis and self.provider_name != "mock"
        if self.store and observation_usable:
            try:
                baseline = await self.store.observation_baseline(self.provider_name, inputs.chain)
                if baseline:
                    from app.services.market_data import timestamp
                    earlier = await self.store.observation_baseline(self.provider_name,
                        inputs.chain.model_copy(update={'received_at':timestamp(baseline['received_at'])}))
            except Exception:
                pass  # Optional observation failure must not interrupt market alerts.
        research.market_view["option_watch"]["observations"] = observe(inputs.chain, baseline, utcnow(), observation_usable, earlier)
        from app.services.buying_watch import assess
        lots = getattr(getattr(self.provider, 'futures_recorder', None), 'option_lots', None)
        research.buying_watch = assess(research, inputs.chain, observation_usable, utcnow(), lots)
        if self.watch_log:
            # Setup history: log new CE/PE watches and fill 15/30-minute outcomes; failures never block alerts.
            if observation_usable:
                await self.watch_log.observe(symbol, research.buying_watch, inputs.chain, utcnow())
            research.buying_watch['history'] = await self.watch_log.summary(symbol, utcnow())
        # Every live UI surface uses the same final combination, not the looser
        # contract comparison's direction while another card says WAIT.
        screen=research.market_view['option_watch']
        screen['comparison_signal']=screen['signal']
        screen.update(signal=research.buying_watch['signal'],
                      side={'CE WATCH':'CE','PE WATCH':'PE'}.get(research.buying_watch['signal']),
                      reasons=research.buying_watch['reasons'])
        if not quality.usable_for_analysis or self.provider_name == "mock":
            research.setups = []
        if not quality.usable_for_analysis:
            research.scenarios = []
        if self.recording_error:
            research.notes.append(self.recording_error)
        from app.services.decision_workspace import build_decision
        research.options_decision = build_decision(
            symbol=symbol, source_symbol=inputs.chain.symbol, provider=self.provider_name, snapshot_id=revision,
            quality=quality, view=research.market_view, watch=research.buying_watch, now=utcnow())
        return DashboardResponse(
            snapshot_id=revision, provider=self.provider_name, generated_at=created_at,
            market=market, options=inputs.chain, quality=quality,
            alerts=build_alerts(market, inputs.chain, quality),
            research=research,
        )

    async def history(self, symbol):
        async def load():
            if hasattr(self.provider, "history"):
                return await self.provider.history(symbol)
            return HistoryInputs(daily=[], issues=["This provider does not supply the seven-day history adapter."])
        inputs = await self.history_cache.get(symbol, 60, load, error_ttl=30)
        now = utcnow()
        today = now.astimezone(IST).date()
        archives = []
        issues = list(inputs.issues)
        if self.store:
            try:
                archives = await self.store.daily(self.provider_name, symbol, (today-timedelta(days=30)).isoformat(), today.isoformat())
            except Exception:
                issues.append("Recorded chain history could not be read.")
        if self.recording_error:
            issues.append(self.recording_error)
        return build_history(symbol,self.provider_name,inputs.model_copy(update={"issues":issues}),now,archives)

    def start_recorder(self):
        if self.store:
            self.recorder_task = asyncio.create_task(self._record_loop())

    async def _record_loop(self):
        while True:
            local = utcnow().astimezone(IST)
            if local.weekday()<5 and day_time(9,15)<=local.time().replace(tzinfo=None)<=day_time(15,30):
                for symbol in self.provider.supported_symbols():
                    try:
                        await self.get(symbol)
                    except Exception:
                        self.recording_error = "A scheduled snapshot was unavailable; history coverage may have gaps."
            await asyncio.sleep(60)

    def stats(self):
        return {"provider": self.provider_name, "refresh_count": self.refresh_count,
                "last_refresh_ms": self.last_refresh_ms, "last_success_at": self.last_success_at,
                "cache": self.cache.stats(), "recording_enabled": self.store is not None,
                "ingestion": self.provider.diagnostics() if hasattr(self.provider,'diagnostics') else None,
                "recording_error": self.recording_error}

    async def close(self):
        if self.recorder_task:
            self.recorder_task.cancel()
            await asyncio.gather(self.recorder_task, return_exceptions=True)
        await self.history_cache.close()
        await self.cache.close()
        await self.provider.close()
