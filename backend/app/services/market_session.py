"""Is the NSE cash/F&O market open now? Uses the reviewed 2026 annual holiday list; plain labels for the UI.

The annual schedule can be amended by exchange circulars that are not tracked here, and years other than the
calendar year are UNVERIFIED rather than assumed regular.
"""
from datetime import time

from app.services.equity_audit import CALENDAR, calendar_day
from app.services.market_data import IST

OPEN, CLOSE, PRE_OPEN = time(9, 15), time(15, 30), time(9, 0)


def market_session(now):
    local = now.astimezone(IST)
    kind, name = calendar_day(local.date())
    clock = local.time().replace(tzinfo=None)
    base = dict(date=local.date().isoformat(), calendar=CALENDAR["id"], holiday=None)
    if kind == "SCHEDULED_HOLIDAY":
        return dict(base, state="HOLIDAY", holiday=name, open=False,
                    label=f"Market closed today: {name} (exchange holiday). New data is not expected until the next session.")
    if kind == "WEEKEND":
        return dict(base, state="WEEKEND", open=False, label="Market closed: weekend. New data resumes on the next trading day.")
    if kind == "SPECIAL_SESSION_UNSUPPORTED":
        return dict(base, state="SPECIAL", open=False, label=f"Special session ({name}); this app does not analyse it.")
    unverified = kind == "UNVERIFIED_YEAR"
    if clock < PRE_OPEN:
        state, is_open, label = "BEFORE_OPEN", False, "Market not open yet. Regular session starts at 09:15 IST."
    elif clock < OPEN:
        state, is_open, label = "PRE_OPEN", False, "Pre-open (09:00-09:15 IST). Analysis starts after 09:15."
    elif clock < CLOSE:
        state, is_open, label = "OPEN", True, "Market open (09:15-15:30 IST)."
    else:
        state, is_open, label = "AFTER_CLOSE", False, "Market closed for the day (after 15:30 IST)."
    if unverified:
        label += " Holiday calendar not reviewed for this year."
    return dict(base, state=state, open=is_open, label=label, calendar_verified=not unverified)
