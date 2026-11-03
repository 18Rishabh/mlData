# Run on PC and mobile; meaningful-change alerts

Updated 2026-09-19.

## One-command local start

From PowerShell:

```powershell
cd D:\mlData\mlData
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

The script builds the frontend and serves both the dashboard and API on port 8000.
It uses the existing backend virtual environment and Node installation (with the
installed Codex Node runtime as a fallback). Initial dependency setup is in README.

PC: http://localhost:8000
Phone: use the printed Mobile URL for the PC's Wi-Fi adapter, on the same Wi-Fi.
Verified LAN address in this session: http://192.168.31.186:8000 (DHCP may change it).
Keep the PC awake and the terminal running. Ctrl+C stops the app.
Allow Private-network access if Windows asks. This is local-network access,
not public internet hosting; authentication/remote deployment is not implemented.

If port 8000 is occupied, stop the old app or use:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -Port 8001
```

Docker alternative:
```powershell
docker compose up --build
```
Use http://PC-WIFI-IP:5173. The frontend proxy forwards /api to backend:8000;
a phone no longer tries to connect to its own localhost. Docker Desktop must run.

## Seven trading sessions

The history table uses the latest seven returned daily index bars strictly before
today. Today is excluded, even after close; it joins history the following day.
Thirty calendar days are requested to find seven sessions and a preceding baseline.
Weekends/holidays without bars do not consume rows. Provider gaps cannot be
distinguished from closures without an exchange calendar, so the basis is explicit.
If fewer than seven bars return, coverage is shown as incomplete rather than invented.
Historical index return uses the last session close, never today's live quote.
Rolling ATM sample/expiry limitations and recorded full-chain coverage still apply.

## Alert rules

All three indices are monitored every 30 seconds on weekdays 09:15-15:35 IST,
while the backend runs, independently of which index is open in the browser.

- Follow-through: transition to two completed 5m closes beyond a tracked level,
  using the existing 0.15 ATR buffer.
- Failed breakout: transition to a close back inside after a buffered breach.
- Strong trend change: 5m EMA alignment changes to uptrend/downtrend with ADX >=25.
- Large candle: completed 5m body >=1.5 x ATR14.

Rules are experimental observations, not calibrated entry instructions or a promise
of a subsequent price move. No orders are placed. Startup/recovery establishes a
baseline. Stale, simulated, incomplete and future-bar data do not generate alerts.
Per-symbol/condition/level cooldown: ten minutes. Persistent event IDs and cooldowns
survive restart. Events retained for seven days; dashboard shows recent items.
Normal-session schedule does not handle special weekend trading sessions.

Dashboard sound: press Enable sound. Requires an active browser page; background
mobile tabs can suspend audio or polling. Ordinary HTTP LAN access is not a reliable
OS push channel; [browser notifications require secure contexts](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API).

## Optional Telegram phone delivery

Integration is implemented but off by default and has not been tested against a
real personal bot. It can deliver independently of the dashboard being open, provided
the backend PC runs and has internet. Use your own private bot and personal chat.

1. Create a bot with [Telegram BotFather](https://core.telegram.org/bots/tutorial#obtain-your-bot-token).
2. Start a conversation with that bot from your own account.
3. Obtain your personal chat ID using your bot's getUpdates response.
4. Put these values only in root .env (never frontend code or screenshots):

```env
NOTIFICATIONS_ENABLED=true
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=your_private_bot_token
TELEGRAM_CHAT_ID=your_personal_chat_id
```

Restart the app. [Telegram sendMessage](https://core.telegram.org/bots/api#sendmessage)
delivers the observation and its timestamp. Failures appear in the dashboard; events
remain available there and are not automatically retried. No test message is sent
by enabling the configuration. Set TELEGRAM_ENABLED=false to stop push delivery.
NOTIFICATIONS_ENABLED=false disables the background change monitor.

## Verification on 2026-09-19

43 backend tests pass, including history session selection, suppression/dedup,
trend/large-candle events and simulated Telegram failure without credential exposure.
Frontend production build passes. Root page, notifications endpoint and LAN health
returned HTTP 200. The current Dhan account check returned HTTP 401: refresh
DHAN_ACCESS_TOKEN in .env and restart before live history/alerts can be verified.
Physical-phone interaction and actual Telegram delivery remain unverified.
