// Dashboard context readiness only; this never qualifies an options trade.
export function dashboardUsable(data, symbol, now, error) {
 if (error || !Number.isFinite(now) || data?.market?.symbol !== symbol ||
     data?.provider !== 'dhan' && data?.provider !== 'upstox' ||
     data?.quality?.usable_for_analysis !== true) return false;
 const recent = value => {
  if (typeof value !== 'string' || !value.trim()) return false;
  const age = (now - Date.parse(value)) / 1000;
  return Number.isFinite(age) && age >= -5 && age <= 15;
 };
 return recent(data.quality.quote_source_at) && recent(data.quality.chain_received_at);
}
