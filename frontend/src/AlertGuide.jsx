import React from 'react';

export default function AlertGuide(){
 return <section className="card" id="telegram-alert-guide" aria-label="Telegram alert guide">
  <h3>📘 Understand your Telegram index alert</h3>
  <p>Read the status, its reason and the next check first. Open Details &amp; explanations in Telegram when you want the numbers. The alert is a historical snapshot; the dashboard shows a separately refreshed view.</p>
  <div className="glossary">
   <details><summary>🟡 WAIT — what does it mean?</summary><p>The configured checks do not all agree, or required data is missing. Neither a call nor a put qualifies for review. An upward 15-minute trend can still have a WAIT entry status.</p><p>Wait for a clear direction, a retest that holds and complete option checks. WAIT is not a decision to hold an existing position.</p></details>
   <details><summary>🟢 CE watch / 🔴 PE watch — should I buy?</summary><p>CE is a call with an upward view; PE is a put with a downward view. A watch says the configured setup checks agree. It is not a BUY NOW instruction and does not establish that the option price is attractive.</p><p>Review the option price, spread, expiry, cancellation condition and your own risk plan.</p></details>
   <details><summary>⚪ Cancelled setup — should I exit?</summary><p>The earlier setup no longer holds. That does not confirm the opposite trade. The system does not know your position, entry or stop, so it cannot assess HOLD or EXIT.</p></details>
   <details><summary>📍 Support, resistance and a held retest</summary><p>Support is a reference below the closed index price; resistance is a reference above it. They are possible reaction areas, not barriers. Missing resistance means unknown room, not unlimited upside.</p><p>A held retest means price tested a reference and closed back on the expected side. One such observation does not guarantee the next candle will continue.</p></details>
   <details><summary>📈 DEMA, ADX, RSI and ATR</summary><p>DEMA lines smooth price: 10 reacts faster, 20 follows the short trend and 50 shows slower context. Mixed lines mean alignment is unclear. They are related measures, not independent confirmations.</p><p>ADX measures strength, not direction. RSI measures momentum. ATR estimates recent movement in points, not a price target.</p></details>
   <details><summary>🛡 IV and Greeks — why can an option lose?</summary><p>Implied volatility (IV) affects option premiums. Falling IV and time decay can hurt an option buyer even when index direction looks favourable.</p><p>Delta measures premium sensitivity per index point; gamma measures delta change. Vega measures sensitivity per IV percentage point. Theta measures time sensitivity; the provider time unit is unverified. These are local sensitivities, not forecasts or guaranteed profit/loss.</p></details>
   <details><summary>📦 OI and volume — what do they tell me?</summary><p>Open interest (OI) counts outstanding positions in the returned chain. Volume describes trading activity. Neither alone proves buying, writing or the next price direction.</p><p>High OI does not guarantee support/resistance. Read the expiry, strike, comparison window and update-time limitations.</p></details>
  </div>
 </section>;
}
