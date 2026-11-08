import React,{useState} from 'react';
import ChartAlerts from './ChartAlerts';
import useTelegramWindow from './useTelegramWindow';

export default function TelegramChart(){
 const query=new URLSearchParams(typeof window==='undefined'?'':window.location.search);
 const [symbol,setSymbol]=useState(['NIFTY','BANKNIFTY','SENSEX'].includes(query.get('symbol'))?query.get('symbol'):'NIFTY');
 const {native,sdkError}=useTelegramWindow();
 return <main className="telegramChartShell"><header className="telegramChartHeader"><span className="eyebrow">INDEX DESK / TELEGRAM CHART</span><h1>Interactive chart</h1><p>Pinch to zoom, drag to pan, or tap a candle. The readings below follow your selection. Use A− / A+ to resize the text.</p><label>Index<select aria-label="Chart index" value={symbol} onChange={e=>setSymbol(e.target.value)}>{['NIFTY','BANKNIFTY','SENSEX'].map(s=><option key={s}>{s}</option>)}</select></label>{native&&<button onClick={()=>window.Telegram?.WebApp?.close()}>Return to chat</button>}{sdkError&&<p role="status">Telegram window controls are unavailable. The interactive chart still works below.</p>}<p className="muted">Private chart: keep Tailscale connected on this device. This view loads the latest available evidence; compare its date with the alert.</p></header><ChartAlerts symbol={symbol}/></main>;
}
