// Plain-language CE/PE watch plan, market-session status and expiry caution. Pure helpers.
// Levels are INDEX references, not option-premium stops or targets. Missing numbers say "unavailable".

function level(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toLocaleString('en-IN', {maximumFractionDigits: 2}) : 'unavailable';
}

export function planLines(plan) {
  if (!plan || !['CE', 'PE'].includes(plan.side)) return null;
  const up = plan.side === 'CE';
  const lines = {
    trigger: `Trigger: index ${up ? 'holding above' : 'holding below'} ${level(plan.trigger)}`,
    cancel: `Cancel the idea if the index closes ${up ? 'below' : 'above'} ${level(plan.invalidation)}`,
    next: `Next reference level: ${level(plan.next_level)}`,
    breakEven: null,
  };
  const be = plan.break_even;
  if (be && typeof be.required_move_points === 'number' && typeof be.typical_move_points === 'number') {
    lines.breakEven = `Break-even: the index must move about ${Math.round(be.required_move_points)} points in ` +
      `${be.holding_minutes || 30} min just to cover spread, charges and decay; a typical move is about ` +
      `${Math.round(be.typical_move_points)} points.`;
  } else {
    lines.breakEven = 'Break-even check unavailable.';
  }
  return lines;
}

// Banner text: prefer the server's calendar-aware session when the market is closed.
export function sessionStatus(session, fallback) {
  if (session && session.open === false && typeof session.label === 'string') {
    return session.state === 'HOLIDAY' ? `Market closed: ${session.holiday || 'exchange holiday'}`
      : session.state === 'WEEKEND' ? 'Market closed: weekend'
      : session.state === 'AFTER_CLOSE' ? 'Market closed for the day'
      : session.state === 'PRE_OPEN' ? 'Pre-open'
      : session.state === 'BEFORE_OPEN' ? 'Market not open yet'
      : fallback;
  }
  return fallback;
}
