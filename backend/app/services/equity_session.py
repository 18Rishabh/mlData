"""Conservative cash pilot prefix, not a complete exchange/calendar classifier.

Current NSE CAS-eligible cash continuous trading ends at 15:15. This pilot ends
before that boundary for every symbol, including non-CAS names. No auction fills.
"""
from datetime import time
from app.services.market_data import IST

POLICY = 'cash-continuous-prefix-v1'
OPEN = time(9, 15)
END = time(15, 15)
ENTRY_CUTOFF = time(15, 0)
EXIT_AFTER = time(15, 5)
BARS = 72


def in_cash_window(now):
    local=now.astimezone(IST)
    return local.weekday()<5 and OPEN<=local.time().replace(tzinfo=None)<END
