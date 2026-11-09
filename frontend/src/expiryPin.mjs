// Expiry-day pin context for option buyers. Pure helpers, no network or DOM.
// Research (Ni, Pearson, Poteshman 2005; Pearson, Poteshman, White 2021) found prices tend to cluster near
// strikes with large open interest on expiry days. Not yet confirmed on our NIFTY/BANKNIFTY/SENSEX data.
// Missing OI or price never counts as zero: rows without both OI values are skipped.

const IST_OFFSET_MINUTES = 330;

export function istDate(now = new Date()) {
  return new Date(now.getTime() + IST_OFFSET_MINUTES * 60000).toISOString().slice(0, 10);
}

function finite(value) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function expiryPin(options, now = new Date()) {
  if (!options || !options.expiry || options.expiry !== istDate(now)) return null;
  const spot = finite(options.spot);
  let best = null;
  const strikes = [];
  for (const row of options.rows || []) {
    const strike = finite(row.strike);
    if (strike === null) continue;
    strikes.push(strike);
    const ce = finite(row.ce_oi), pe = finite(row.pe_oi);
    if (ce === null || pe === null) continue;
    if (best === null || ce + pe > best.oi) best = {strike, oi: ce + pe};
  }
  if (best === null) return {expiryDay: true, strike: null, reason: 'NO_OI'};
  const sorted = [...new Set(strikes)].sort((a, b) => a - b);
  const gaps = sorted.slice(1).map((s, i) => s - sorted[i]).filter(g => g > 0).sort((a, b) => a - b);
  const step = gaps.length ? gaps[Math.floor(gaps.length / 2)] : null;
  if (spot === null) return {expiryDay: true, strike: best.strike, distance: null, steps: null, reason: 'NO_SPOT'};
  const distance = spot - best.strike;
  return {
    expiryDay: true, strike: best.strike, distance,
    steps: step ? Math.abs(distance) / step : null,
    near: step ? Math.abs(distance) <= step : null,
    reason: null,
  };
}
