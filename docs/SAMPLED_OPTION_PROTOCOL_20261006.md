# Sampled option endpoint protocol - frozen before first run, 6 October 2026

Population: archived Telegram-sent SETUP CONFIRMED records for NIFTY/SENSEX with
UP/DOWN setup direction. Includes old rule versions, not a replay of today's planner.
Clock: event creation timestamp (explicit proxy, not user receipt).
Contract selection: first chain receipt at/after event within90s; closest strike to
that snapshot spot, lower strike tie break; CE for UP,PE for DOWN. No search for a
better-performing or more liquid alternate. Exclude same-day/expired contracts.
Entry reference: positive ask with positive two-sided quote/quantity and contract ID.
End reference: first receipt >=entry-receipt+5/15/30minutes within90s, same expiry,
strike and side security ID. Same IST session; no borrowing next-day prices. Report
missing/crossed/zero books separately. Endpoint observations only, no intrabar claims.
Primary horizon15m; secondary5/30m. Cost sensitivity: additional0/1/2/5rupees per unit,
arbitrary scenarios not broker fee estimates; spread already in ask-to-bid difference.
No position size, account P&L, stop/target success or overnight performance.
Report all events and sensitivity with earliest event per symbol per30minutes,
selecting episodes before checking outcome coverage. No optimization/holdout claim.
Unknown book-source timing and historical metadata remain explicit limitations.
