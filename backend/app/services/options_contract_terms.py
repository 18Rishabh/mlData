"""Dated Indian index-option contract terms for backtests.

Every value is looked up by the date it applies to. A date outside the recorded range returns
None. Nothing is guessed from today's values, because terms changed repeatedly in 2024-2026 and
hard-coding the latest value would corrupt history.

Sources are the ones cited in docs/Indian options trading app build.md. These are taken from that
report and are NOT yet checked against the exchange circulars. Each entry carries its source
label so that a verification pass can mark it as confirmed.
"""
from datetime import date

REPORT_SOURCE = "build report (secondary sources cited there); verify against NSE/BSE circular"

# Lot size by underlying: list of (effective_from, lot_size), ascending by date.
# Only dates the report states are recorded. Earlier lot sizes are unknown and return None.
LOT_SIZES = {
    "NIFTY": [
        (date(2024, 11, 20), 75, REPORT_SOURCE),
        (date(2026, 1, 6), 65, REPORT_SOURCE),
    ],
    "BANKNIFTY": [
        (date(2024, 11, 20), 30, REPORT_SOURCE),
        (date(2025, 4, 25), 35, REPORT_SOURCE),
        (date(2025, 12, 30), 30, REPORT_SOURCE),
    ],
    "SENSEX": [
        (date(2024, 11, 20), 20, REPORT_SOURCE),
    ],
}

# Weekly expiry weekday (Mon=0 .. Sun=6) by exchange, effective from the given date.
# Only the regime the report dates is recorded; earlier weekdays return None.
# Holiday shifts are not modelled here and must be applied from the exchange holiday calendar.
EXPIRY_WEEKDAY = {
    "NSE": [(date(2025, 9, 1), 1, REPORT_SOURCE)],   # Tuesday from 1 Sep 2025 (Thursday before; not dated here)
    "BSE": [(date(2025, 9, 1), 3, REPORT_SOURCE)],   # Thursday from 1 Sep 2025 (Tuesday before; not dated here)
}

# Weekly availability: BANKNIFTY has no weekly contract from this date (monthly only).
BANKNIFTY_MONTHLY_ONLY_FROM = date(2024, 11, 20)


def _as_of(table, when: date):
    if type(when) is not date:
        return None
    value = None
    for entry in table:
        if entry[0] <= when:
            value = entry
        else:
            break
    return value


def lot_size(underlying: str, when: date):
    """Lot size in force on `when`, or None if the underlying is unknown."""
    entry = _as_of(LOT_SIZES.get(underlying, []), when)
    return None if entry is None else {"lot_size": entry[1], "effective_from": entry[0].isoformat(),
                                       "source": entry[2]}


def expiry_weekday(exchange: str, when: date):
    """Weekly expiry weekday (0=Mon) for the exchange on `when`, or None if unknown."""
    entry = _as_of(EXPIRY_WEEKDAY.get(exchange, []), when)
    return None if entry is None else {"weekday": entry[1], "effective_from": entry[0].isoformat(),
                                       "source": entry[2]}


def banknifty_has_weekly(when: date):
    """False from 20 Nov 2024 onward (BANKNIFTY is monthly-only). None for invalid dates."""
    if type(when) is not date:
        return None
    return when < BANKNIFTY_MONTHLY_ONLY_FROM
