// Plain-language setup history for the CE/PE panel. Pure helper, no network or DOM.
// Counts are shown as "x of n" so small samples are obvious. Missing values are never shown as zero.

function times(share, n) {
  return Math.round(share * n);
}

export function historyLines(history) {
  if (!history || !history.sides) return [];
  const lines = [];
  for (const side of ['CE', 'PE']) {
    const s = history.sides[side];
    if (!s || !s.signals) continue;
    const h = s['30m'] || {};
    let text = `${side} WATCH: ${s.signals} past signal${s.signals === 1 ? '' : 's'}`;
    if (h.measured) {
      text += `, ${h.measured} measured after 30 min. The index moved the right way ${times(h.index_right_way_share, h.measured)} of ${h.measured} times`;
      if (h.option_profit_share !== null && h.option_profit_share !== undefined) {
        text += `; buying at the ask and selling at the bid would have made money ${times(h.option_profit_share, h.measured)} of ${h.measured} times`;
        if (typeof h.median_option_result_pct === 'number') text += ` (median ${h.median_option_result_pct > 0 ? '+' : ''}${h.median_option_result_pct}%)`;
      }
      text += '.';
    } else {
      text += ', none measured after 30 min yet.';
    }
    if (s.sample_status !== 'ENOUGH') text += ' Too few signals to rely on.';
    lines.push(text);
  }
  if (!lines.length) lines.push('No CE or PE watch has been recorded for this index yet.');
  return lines;
}
