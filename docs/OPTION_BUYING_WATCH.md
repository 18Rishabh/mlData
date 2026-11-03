# Option-chain buying watch - deployed, 25 September 2026

The user requested OI/Greeks/premium context for CE/PE alerts. This implementation
adds a nearest-ATM comparison for both sides of the currently monitored expiry to
the existing broader market assessment. Recorded alert assessments retain it,
and existing Telegram events include a bounded summary for the relevant side.
It does not introduce independent OI/Greek event triggers, orders or subscriptions.

A CE/PE WATCH requires SUPPORTED broader direction, matching non-caution quality,
a current assessment/chain receipt, and passing contract checks. Otherwise WAIT.
Checks are experimental (not optimized or performance-validated): exact security
ID; absolute delta 0.40-0.70; valid bid/ask with positive quantities; quoted spread
at most 3% of midpoint; plausible complete Greeks; positive IV; previous-day
premium/OI baselines. Expiry-day contracts are withheld. Only nearest ATM is
compared; this is not a search for the best strike or expiry. Both sides are shown
for education, but only the broader-direction side can become a watch.

Missing data stays unknown. OI comparison is explicitly previous-day and does not
identify buyers/writers or add independent directional score points. No IV rank
history exists, so no cheap/expensive premium claim is made. Chain receipt is not
an exchange book/trade timestamp; a watch remains indicative, not executable.
No 5/10/15-minute Greek-based price forecast is produced. Theta is shown raw
because Dhan's option-chain field documentation does not specify its time unit.
All premiums are per unit, with no invented lot cost, stop or profit target.

Sources checked:
- https://dhanhq.co/docs/v2/option-chain/ (OI baseline, Greeks and quote fields)
- https://www.optionseducation.org/advancedconcepts/putting-it-all-together

Validation: 147 backend tests, 50 SSR renders, production build and Chrome
1366/390/320 checks pass. Browser checks exercise current/recorded option context
and stale/future suppression using synthetic data; no broker orders or Telegram
messages. No predictive-performance claim. Deployed 25 September; market-hours health and all three API responses verified. Specific option-alert delivery and predictive accuracy remain unverified.
