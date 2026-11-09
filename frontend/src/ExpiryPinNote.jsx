import React from 'react';
import {expiryPin} from './expiryPin.mjs';
import {formatNumber as fmt} from './presentation.mjs';

// Shown only on expiry day. Plain-language caution for option buyers; not a trading signal.
export default function ExpiryPinNote({options, now}) {
  const pin = expiryPin(options, now);
  if (!pin) return null;
  return (
    <section className="card" id="options-expiry-pin" aria-labelledby="expiry-pin-title">
      <h3 id="expiry-pin-title">⚠️ Expiry day: extra care for option buyers</h3>
      {pin.strike === null
        ? <p className="muted">Open interest is unavailable, so the largest-OI strike cannot be shown.</p>
        : <p>
            Largest total open interest (calls + puts) is at strike <b>{fmt(pin.strike, 0)}</b>.
            {pin.distance === null
              ? <> Index price is unavailable, so the distance cannot be shown.</>
              : <> The index is <b>{fmt(Math.abs(pin.distance), 0)} points {pin.distance >= 0 ? 'above' : 'below'}</b> it
                  {pin.steps !== null && <> ({fmt(pin.steps, 1)} strike gaps)</>}.
                  {pin.near && <> That is close: price may keep hovering here.</>}</>}
          </p>}
      <p className="muted">
        Today option premiums lose time value very fast. Studies in other markets found prices on expiry day
        tend to settle near strikes with large open interest, which can trap bought CE and PE in a slow,
        sideways market. Our own data has too few expiry days to confirm this for this index yet.
        A bought option needs a quick, clear move to make money today. This is context, not a buy or sell signal.
      </p>
    </section>
  );
}
