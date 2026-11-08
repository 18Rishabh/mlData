// Plain-language labels for the chain recorder health panel. Never treats missing values as zero.
export function recorderStatusLabel(status) {
  switch (status) {
    case 'recording': return { text: 'Recording', tone: 'ready' };
    case 'stale': return { text: 'Not updated recently', tone: 'warn' };
    case 'partial': return { text: 'Some indexes not recording', tone: 'warn' };
    case 'no_rows_today': return { text: 'No rows recorded yet today', tone: 'muted' };
    case 'no_store': return { text: 'No recorder database found', tone: 'warn' };
    case 'recording_disabled': return { text: 'Recording is turned off', tone: 'muted' };
    default: return { text: 'Status unknown', tone: 'muted' };
  }
}

export function nullRateText(rate) {
  if (rate === null || rate === undefined || !Number.isFinite(rate)) return 'Not available';
  return `${Math.round(rate * 100)}% of bid/ask prices missing in the latest chain`;
}

export function ageText(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return 'Time unknown';
  if (seconds < 60) return `${Math.round(seconds)} seconds ago`;
  return `${Math.round(seconds / 60)} minutes ago`;
}
