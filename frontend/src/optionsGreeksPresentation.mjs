// Pure helpers for the Options page greeks and GEX section. No network, no DOM.

export const REASON_TEXT = {
  NO_QUOTE: 'No usable bid and ask for this option.',
  NO_FORWARD: 'Too few strikes with both sides quoted to estimate the forward price.',
  NO_IV: 'No implied volatility could be solved from the quote.',
  NO_GREEKS: 'Greeks could not be calculated.',
  NO_SPOT: 'Index price is missing.',
  BAD_EXPIRY: 'Expiry date is not valid.',
  EXPIRED: 'This expiry has passed the close (15:30 IST).',
  NO_MULTIPLIER: 'Enter the OI multiplier (shares per open-interest unit) to see GEX.',
  NO_GEX_LEGS: 'No strike has both gamma and open interest, so GEX cannot be shown.',
};

export function reasonText(reason) {
  if (!reason) return null;
  return REASON_TEXT[reason] || `Unavailable (${reason}).`;
}

export function greeksUrl(api, symbol, expiry, rate = 0.065) {
  const params = new URLSearchParams({ symbol: String(symbol || ''), rate: String(rate) });
  if (expiry) params.set('expiry', String(expiry));
  return `${api}/api/v1/options/greeks?${params.toString()}`;
}

export function gexUrl(api, symbol, expiry, multiplier, signModel = 'writers_short_both', rate = 0.065) {
  const params = new URLSearchParams({ symbol: String(symbol || ''), rate: String(rate), sign_model: signModel });
  if (expiry) params.set('expiry', String(expiry));
  if (multiplier !== null && multiplier !== undefined && multiplier !== '') params.set('multiplier', String(multiplier));
  return `${api}/api/v1/options/gex?${params.toString()}`;
}

export function parseMultiplier(text) {
  const value = Number(String(text ?? '').trim());
  if (!String(text ?? '').trim() || !Number.isFinite(value) || value <= 0) return null;
  return value;
}

export function formatCell(value, digits = 2) {
  return value === null || value === undefined || !Number.isFinite(value) ? '–' : value.toFixed(digits);
}

export function formatRupees(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–';
  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} lakh`;
  return `${sign}₹${abs.toFixed(0)}`;
}

export function summaryLine(greeks) {
  if (!greeks) return null;
  if (greeks.status === 'READY') return `Forward ${formatCell(greeks.forward, 1)} from ${greeks.forward_strikes_used} strikes.`;
  return reasonText(greeks.reason) || 'Greeks unavailable.';
}

// Plain-language reading of a GEX result for beginners. Legs with missing GEX are skipped, never counted as zero.
export function gexReading(gex) {
  if (!gex || (gex.status !== 'READY' && gex.status !== 'PARTIAL') || !Number.isFinite(gex.total_gex)) return null;
  let line;
  if (gex.sign_model === 'writers_short_both') {
    line = 'Option sellers are assumed short both calls and puts. If they hedge, they buy as the index rises and sell as it falls, '
      + 'which can make moves bigger. A larger number means more of that pressure.';
  } else if (gex.total_gex > 0) {
    line = 'Positive total: hedging tends to work against the move (sell rallies, buy dips), so moves may be calmer.';
  } else if (gex.total_gex < 0) {
    line = 'Negative total: hedging tends to go with the move, so moves may be bigger.';
  } else {
    line = 'Total is about zero: hedging pressure is balanced at the current price.';
  }
  let top = null;
  for (const r of gex.rows || []) {
    if (!Number.isFinite(r.net_gex) || !Number.isFinite(r.strike)) continue;
    if (top === null || Math.abs(r.net_gex) > Math.abs(top.net_gex)) top = r;
  }
  return {line, topStrike: top ? top.strike : null, topGex: top ? top.net_gex : null};
}
