import { useEffect, useState } from 'react';

export const API = import.meta.env.VITE_API_BASE || '';

export async function readJson(response) {
  const payload = await response.json().catch(() => null);
  if (response.ok && payload) return payload;
  const detail = payload?.detail;
  throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`);
}

export function useDashboard(symbol) {
  const [state, setState] = useState({ data: null, error: '', loading: true });
  useEffect(() => {
    let active = true;
    let timer;
    let controller;
    setState({ data: null, error: '', loading: true });
    async function refresh() {
      controller = new AbortController();
      // The next request starts only after this one completes.
      const timeout = setTimeout(() => controller.abort(), 30000);
      try {
        const response = await fetch(`${API}/api/v1/dashboard/${symbol}`, { signal: controller.signal });
        const data = await readJson(response);
        if (active) setState({ data, error: '', loading: false });
      } catch (error) {
        if (active) setState(previous => ({ ...previous, error: error.name === 'AbortError' ? 'Refresh timed out. Retry to reconnect.' : error.message, loading: false }));
      } finally {
        clearTimeout(timeout);
        if (active) timer = setTimeout(refresh, 5000);
      }
    }
    refresh();
    return () => { active = false; clearTimeout(timer); controller?.abort(); };
  }, [symbol]);
  // Render cannot briefly show the old index between the selection and effect.
  return { ...state, data: state.data?.market?.symbol === symbol ? state.data : null };
}
