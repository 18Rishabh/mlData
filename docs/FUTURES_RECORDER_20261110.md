# Futures minute recorder (roadmap 1.3, Phase A)

Added 2026-11-10. Research data only; no alerts, screens or orders use it yet.

- What: NIFTY and BANKNIFTY index futures, nearest two monthly expiries (rank 0 = near, 1 = next), one row
  per contract per minute during 09:15-15:30 IST weekdays. SENSEX futures are left out (thin BSE volume).
- Source: the existing Dhan WebSocket stream (full packets). No REST calls. Contracts come from Dhan's
  public instrument master, downloaded once per IST day (retry every 10 minutes on failure); independent of
  the options-capture pilot, which ends 16 Nov.
- Stored in backend/data/futures-minutes.sqlite3, table futures_minutes: OHLC from observed last-trade
  prices; volume from changes in the stream's cumulative day volume; buy/sell volume ESTIMATED with the tick
  rule (no exchange aggressor side); last OI; best bid/ask and top-5 quantities at the minute's last packet.
- Missing is not zero: the first minute after start, a reconnect gap or a volume reset has no baseline, so
  volume fields are NULL with volume_complete=0. Invalid or missing depth is NULL. Only completed minutes are
  stored; the in-progress minute at a restart is lost.
- Size: about 300 KB per day. No retention limit.
- Status: GET /api/v1/futures/status?day=YYYY-MM-DD (contracts, minutes per contract, complete-volume minutes).
- Next (Phase B, after about 2 weeks): futures VWAP and volume profile; Phase C: approximate CVD, only if it
  beats the simple baseline.
