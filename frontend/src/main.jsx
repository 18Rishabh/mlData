import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Activity, TrendingUp, ShieldAlert} from 'lucide-react';
import './styles.css';

const API=import.meta.env.VITE_API_BASE || 'http://localhost:8000';
function Card({title,children}){return <section className="card"><h3>{title}</h3>{children}</section>}
function App(){
 const [m,setM]=useState(null),[o,setO]=useState(null),[err,setErr]=useState('');
 async function readJson(response){
  const payload = await response.json().catch(() => null);
  if(response.ok) return payload;
  throw new Error(payload?.detail || `Request failed (${response.status})`);
 }
 async function load(){try{const [market,options]=await Promise.all([fetch(`${API}/api/v1/market/nifty`).then(readJson),fetch(`${API}/api/v1/options/nifty`).then(readJson)]);setM(market);setO(options);setErr('')}catch(e){setErr(e.message)}}
 useEffect(()=>{load();const id=setInterval(load,5000);return()=>clearInterval(id)},[])
 if(!m||!o)return <main className="shell"><h1>F&O Desk</h1><p>{err||'Loading market data…'}</p></main>;
 return <main className="shell">
  <header><div><div className="eyebrow">PHASE 1 · NIFTY</div><h1>{m.spot.toLocaleString('en-IN')} <span className={m.change>=0?'up':'down'}>{m.change>=0?'▲':'▼'} {m.change_pct}%</span></h1></div><div className={`regime ${m.regime.toLowerCase()}`}><Activity size={18}/>{m.regime} · {m.score}/100</div></header>
  {err&&<div className="error">{err}</div>}
  <div className="grid">
   <Card title="Market structure"><div className="metrics"><b>VWAP</b><span>{m.vwap}</span><b>EMA 20</b><span>{m.ema20}</span><b>RSI 14</b><span>{m.rsi14}</span><b>Support</b><span>{m.support}</span><b>Resistance</b><span>{m.resistance}</span></div></Card>
   <Card title="Options pulse"><div className="big">PCR {o.pcr}</div><p>Max Call OI: <b>{o.max_call_oi_strike}</b></p><p>Max Put OI: <b>{o.max_put_oi_strike}</b></p></Card>
   <Card title="Setup status"><div className="wait"><ShieldAlert size={20}/> WAIT / OBSERVE</div><p>Phase 1 does not place orders. It collects and interprets market structure first.</p></Card>
  </div>
  <section className="card tableCard"><h3>Option chain · {o.expiry}</h3><div className="tableWrap"><table><thead><tr><th>CE ΔOI</th><th>CE OI</th><th>CE LTP</th><th>Strike</th><th>PE LTP</th><th>PE OI</th><th>PE ΔOI</th></tr></thead><tbody>{o.rows.map(r=><tr key={r.strike}><td className={r.ce_oi_change<0?'hot':''}>{r.ce_oi_change.toLocaleString('en-IN')}</td><td>{r.ce_oi.toLocaleString('en-IN')}</td><td>{r.ce_ltp}</td><td className="strike">{r.strike}</td><td>{r.pe_ltp}</td><td>{r.pe_oi.toLocaleString('en-IN')}</td><td className={r.pe_oi_change>0?'good':''}>{r.pe_oi_change.toLocaleString('en-IN')}</td></tr>)}</tbody></table></div></section>
  <footer><TrendingUp size={16}/> Auto-refresh every 5 seconds · decision-support only</footer>
 </main>
}
createRoot(document.getElementById('root')).render(<App/>);
