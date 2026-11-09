import React, {useEffect, useState} from 'react';
import {API} from './useDashboard.js';
import {
  greeksUrl, gexUrl, parseMultiplier, formatCell, formatRupees, reasonText, summaryLine,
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
            <option value="writers_short_both">Calls and puts both negative (writers short both; default)</option>
            <option value="calls_positive">Calls positive, puts negative (US convention)</option>
            <option value="calls_negative">Calls negative, puts positive</option>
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
    </section>
  );
}

export default React.memo(OptionsGreeksGex);
