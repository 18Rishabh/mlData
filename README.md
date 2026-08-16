# F&O Desk — Phase 1

Personal NIFTY F&O decision-support dashboard. **No order placement.**

## Included now
- FastAPI backend
- React/Vite responsive dashboard
- Mock mode (works without broker credentials)
- Upstox option-chain live adapter
- Upstox Market Data Feed V3 integration for live NIFTY market snapshot
- Market snapshot + VWAP/EMA20/RSI14 in mock mode and live-mode intraday analytics
- Option-chain OI / change-OI / PCR view
- Docker Compose with PostgreSQL + Redis ready for persistence/cache work
- 5-second dashboard refresh

## Run with Docker
```bash
cp .env.example .env
docker compose up --build
```
Open:
- Dashboard: http://localhost:5173
- API docs: http://localhost:8000/docs

## Run without Docker
Backend:
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Frontend:
```bash
cd frontend
npm install
npm run dev
```

## Use live Upstox option-chain data
Edit `.env`:
```env
DATA_MODE=upstox
UPSTOX_ACCESS_TOKEN=YOUR_ACCESS_TOKEN
UPSTOX_NIFTY_INSTRUMENT_KEY=NSE_INDEX|Nifty 50
UPSTOX_NIFTY_EXPIRY=YYYY-MM-DD
UPSTOX_MARKET_FEED_MODE=full
```
Restart backend.

### Live-mode notes
- `UPSTOX_ACCESS_TOKEN` can be your standard OAuth access token or an Upstox Analytics Token.
- Market snapshot now uses Upstox Market Data Feed V3 protobuf streaming for live NIFTY spot/market-state inputs.
- Support and resistance are still derived from the live option chain.
- Live VWAP/EMA20/RSI14 are computed from Upstox intraday 1-minute candles, with the latest streamed spot merged into the newest bar.

## Phase 1 next commits
1. Instrument/expiry discovery instead of manually setting expiry.
2. PostgreSQL candle + option-chain snapshot persistence.
3. Redis latest-state cache.
4. 1m → 5m/15m aggregation and richer live indicator state.
5. OI-writing/unwinding classification.
6. Browser/WebSocket push from backend instead of polling.
7. Support/resistance scoring and market-state engine.

## Safety
This application is decision-support software, not a guarantee of profit. Keep order placement disabled while validating data quality and paper-trading logic.
