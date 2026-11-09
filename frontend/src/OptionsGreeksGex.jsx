import React, {useEffect, useState} from 'react';
import {API} from './useDashboard.js';
import {
  greeksUrl, gexUrl, gexReading, parseMultiplier, formatCell, formatRupees, reasonText, summaryLine,
} from './optionsGreeksPresentation.mjs';

// Read-only greeks and GEX for the selected index and expiry. Uses the two backend routes.
// Nothing is placed or saved. Missing values show as a dash, never as zero.
function OptionsGreeksGex({symbol, expiry}) {
  const [multiplierText, setMultiplierText] = useState('');
  const [signModel, setSignModel] = useState('writers_short_both');
  const [greeks, setGreeks] = useState(null);
  const [gex, setGex] = useState(null);
  const [error, setError] = useState(null);
  const multiplier = parseMultiplier(multiplierText);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    Promise.all([
      fetch(greeksUrl(API, symbol, expiry), {signal: controller.signal}).then(r => {
        if (!r.ok) throw new Error(`greeks ${r.status}`);
        return r.json();
      }),
      fetch(gexUrl(API, symbol, expiry, multiplier, signModel), {signal: controller.signal}).then(r => {
        if (!r.ok) throw new Error(`gex ${r.status}`);
        return r.json();
      }),
    ]).then(([g, x]) => {
      setGreeks(g);
      setGex(x);
    }).catch(err => {
      if (err.name !== 'AbortError') setError('Could not load greeks right now. Try again shortly.');
    });
    return () => controller.abort();
  }, [symbol, expiry, multiplier, signModel]);

  const rows = (greeks?.rows || []);
  const reading = gexReading(gex);
  const gexByStrike = new Map((gex?.rows || []).map(r => [r.strike, r]));

  return (
    <section className="card" id="options-greeks" aria-labelledby="options-greeks-title">
      <div className="tableHeader">
        <div>
          <h3 id="options-greeks-title">Greeks and gamma exposure</h3>
          <span className="muted">Black-76 on mid prices. Read-only, not a trading signal.</span>
        </div>
      </div>
      <p className="explainStrip">
        <b>Start here.</b> IV is implied volatility in percent. Delta is how much the option moves per 1 point
        of index. GEX needs the open-interest multiplier (shares per OI unit), which the data does not provide,
        so you must enter it.
      </p>
      <div className="controlRow">
        <label>OI multiplier (shares per OI unit)
          <input inputMode="decimal" value={multiplierText} onChange={e => setMultiplierText(e.target.value)}
            placeholder="e.g. 75" aria-describedby="multiplier-help" />
        </label>
        <span id="multiplier-help" className="muted">{multiplier === null ? reasonText('NO_MULTIPLIER') : 'Used for GEX below.'}</span>
        <label>Sign convention
          <select value={signModel} onChange={e => setSignModel(e.target.value)}>
            <option value="writers_short_both">India default: sellers short calls and puts</option>
            <option value="calls_positive">US style: calls positive, puts negative</option>
            <option value="calls_negative">Reverse: calls negative, puts positive</option>
          </select>
        </label>
      </div>
      {error && <p role="alert" className="muted">{error}</p>}
      {!greeks && !error && <p className="muted">Loading greeks…</p>}
      {greeks && <p><b>{summaryLine(greeks)}</b></p>}
      {gex && gex.status !== 'READY' && gex.status !== 'PARTIAL' && <p className="muted">{reasonText(gex.reason)}</p>}
      {gex && (gex.status === 'READY' || gex.status === 'PARTIAL') && (
        <p>
          Total GEX {formatRupees(gex.total_gex)} per 1% move.
          {gex.zero_gamma_flip !== null && gex.zero_gamma_flip !== undefined
            ? <> Zero-gamma flip near <b>{formatCell(gex.zero_gamma_flip, 0)}</b>.</>
            : gex.sign_model === 'writers_short_both'
              ? <> No zero-gamma flip with this convention: every leg counts as negative, so total GEX never crosses zero. Switch convention to look for a flip.</>
              : <> No zero-gamma flip inside ±8% of spot.</>}
          {gex.status === 'PARTIAL' && <> {gex.legs_missing} option legs lack gamma or OI and are excluded.</>}
        </p>
      )}
      {reading && (
        <p className="muted">
          <b>What this means:</b> {reading.line}
          {reading.topStrike !== null && <> Biggest hedging pressure near strike <b>{formatCell(reading.topStrike, 0)}</b> ({formatRupees(reading.topGex)} per 1% move).</>}
        </p>
      )}
      {rows.length > 0 && (
        <div className="tableWrap" role="region" aria-label="Greeks by strike" tabIndex="0">
          <table>
            <caption>Per strike. A dash means unavailable. Calls and puts shown separately.</caption>
            <thead>
              <tr><th>Strike</th><th>CE IV %</th><th>CE delta</th><th>CE gamma</th><th>PE IV %</th><th>PE delta</th><th>PE gamma</th><th>Net GEX</th></tr>
            </thead>
            <tbody>
              {rows.map(r => {
                const x = gexByStrike.get(r.strike);
                return (
                  <tr key={r.strike}>
                    <th scope="row">{formatCell(r.strike, 0)}</th>
                    <td>{formatCell(r.ce.iv_pct, 2)}</td>
                    <td>{formatCell(r.ce.delta, 3)}</td>
                    <td>{formatCell(r.ce.gamma, 6)}</td>
                    <td>{formatCell(r.pe.iv_pct, 2)}</td>
                    <td>{formatCell(r.pe.delta, 3)}</td>
                    <td>{formatCell(r.pe.gamma, 6)}</td>
                    <td>{x ? formatRupees(x.net_gex) : '–'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <h4>Understand GEX in the Indian market</h4>
      <div className="glossary">
        <details>
          <summary>What is GEX?</summary>
          <p>Gamma exposure. Each option's gamma says how fast its delta changes when the index moves. GEX adds gamma
            times open interest across all strikes and shows it in rupees per 1% index move. It estimates how much
            buying or selling option sellers may need to do to stay hedged.</p>
        </details>
        <details>
          <summary>Why does it matter?</summary>
          <p>Hedging can push the index. If sellers must buy as the index rises and sell as it falls, moves can get
            bigger. If they must do the opposite, moves can be calmer. GEX gives a rough sense of which way that
            pressure points and how strong it is.</p>
        </details>
        <details>
          <summary>Why are calls and puts both negative here?</summary>
          <p>Exchange data shows how many contracts are open, not who bought and who sold. In India most retail traders
            buy options, and large traders such as proprietary desks and foreign institutions mostly sell them. So this
            page assumes the sellers are short both calls and puts. That is an assumption, not a confirmed fact.</p>
        </details>
        <details>
          <summary>Why is there no zero-gamma flip?</summary>
          <p>The flip is the index level where total GEX changes from positive to negative. With calls and puts both
            negative, the total is negative at every level, so there is no flip. Pick the US style in Sign convention
            if you want to compare, but it assumes a market where customers mostly sell calls and buy puts.</p>
        </details>
        <details>
          <summary>How do I read the numbers?</summary>
          <p>A bigger negative total means more hedging pressure that can speed moves up. In the table, Net GEX per
            strike shows where that pressure sits. Strikes with the largest values often act as levels where price
            sticks or speeds up near expiry. A dash means data is missing, not zero.</p>
        </details>
        <details>
          <summary>What should I enter as OI multiplier?</summary>
          <p>NSE shows open interest in contracts, so enter the current lot size for the index (check NSE's lot size
            list, it changes). Without it GEX is not shown, because a guessed size would give wrong rupee values.</p>
        </details>
        <details>
          <summary>Can I trade on this?</summary>
          <p>No, not on its own. Many Indian option sellers do not hedge at all, and the seller assumption may be wrong.
            Use GEX as background context next to price, trend and risk checks. This page is read-only and places no orders.</p>
        </details>
      </div>
    </section>
  );
}

export default React.memo(OptionsGreeksGex);
