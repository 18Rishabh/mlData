# Setup Watch: first delivery

Implemented for NIFTY, BANKNIFTY and SENSEX using the existing Dhan data path.
No new broker account, paid indicator service or cloud resource is required.

The index selector summarizes confirmed setups and candidates. The overview
shows cards for previous-day high/low and the opening range once available.
Cards contain direction, buffered trigger, invalidation, next tracked level,
closed-bar timestamp, evidence and concerns. No success percentage is shown.

States: WATCHING, CANDIDATE (one buffered close), CONFIRMED (two consecutive
buffered closes), INVALIDATED (a subsequent close inside the raw level).
The candidate buffer is 0.15 x ATR14 available at the first candidate close
and remains fixed for that attempt. A new attempt uses a new buffer.
An intervening close in the buffer cancels a candidate's consecutive count;
a confirmed breakout persists until an inside close or missing-bar reset.
Missing bars reset continuity. Opening-range formation bars are excluded.
State is reconstructed from available closed candles within the session,
using prior history for ATR warm-up. Session change resets the watch.

Freshness gates hide setups on unusable or simulated data. Alerts baseline on
startup/recovery, then record confirmation and invalidation transitions with
the existing persistent cooldown and optional Telegram delivery. Candidate
changes do not trigger push notifications. No real Telegram test was sent.
Existing breakout notifications are replaced by setup notifications when setup
cards are present, preventing two alerts for the same transition.

Confirmation measures price behavior, not strategy profitability. Next levels
are price references, not targets. Volume/order-flow confirmation is unavailable.
Higher-timeframe conflict is explicit; it is not silently counted as alignment.

Not yet delivered: trend-pullback/compression detectors, futures VWAP,
Supertrend, same-contract intraday OI timelines, strategy replay validation,
and calibrated performance statistics. These should be developed separately.

Verification: 56 backend tests, 4 frontend helper tests and 7 server-render
checks. Frontend production build passed. Browser/mobile visual acceptance
and a market-hours observation session are still required.

Restart the local backend via run.ps1 and reload the browser to load the new
API fields. These changes have not been deployed to the cloud server.


## Recorded analysis update

History now includes a durable setup journal (30-day retention, latest 100
entries per index), independent of Telegram cooldowns. It records observed
state changes, labels first/resumed observations, and does not claim replay
coverage or profitable trades. Recording depends on fresh scheduled monitoring;
missed intermediate states cannot be reconstructed by this journal.

Options now includes 5-/15-minute comparisons from the full-chain archive.
The baseline must be at or up to two minutes before the requested timestamp,
in the same session and for exactly the same expiry. Rows match strike and
side; missing OI/premium/IV remains unavailable. Actual snapshot timestamps are
shown, including outside market hours. This does not yet add a seven-session
same-contract timeline or a historical replay engine.

Setup Telegram alerts now include evidence, concerns and the configured HTTPS
dashboard link. No extra test message was sent during this update.

Validation: 59 backend tests and frontend build/render checks passed.
