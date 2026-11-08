export const cleanOverlays={ema:true,ema30:false,ema200:false,sma50:false,sma:false,vwap:false,bollinger:false,supertrend:false,previous:true,opening:false,zones:false,pivots:false,allPivots:false,nearest:true,setups:false,signals:false,labels:false,oscillator:true};
export function chartPreset(name){return {...cleanOverlays,...(name==='Levels'?{ema:false,opening:true,zones:true,nearest:false}:{})};}
export function nearestReferences(levels,close){
 if(!Number.isFinite(close))return [];
 const valid=levels.filter(l=>Number.isFinite(l.price));
 const below=valid.filter(l=>l.price<=close).sort((a,b)=>b.price-a.price)[0];
 const above=valid.filter(l=>l.price>close).sort((a,b)=>a.price-b.price)[0];
 return [below,above].filter(Boolean);
}
export function candleAt(research,frame,time){
 const bar=(research.chart_bars?.[frame]||[]).find(b=>Date.parse(b.time)/1000===time);
 if(!bar)return null;
 const value=points=>{const v=points?.find(p=>p.time===time)?.value;return Number.isFinite(v)?v:null;};
 return {...bar,time,...Object.fromEntries(['20','30','50'].map(p=>['ema'+p,value(research.chart_emas?.[frame]?.[p])])),...Object.fromEntries(['rsi','adx','plus_di','minus_di','macd','macd_signal','sma50'].map(p=>[p,value(research.chart_technicals?.[frame]?.[p])]))};
}
export function compactMarkers(events,labels=false){
 const groups=new Map();
 for(const e of events){if(!groups.has(e.time))groups.set(e.time,[]);groups.get(e.time).push(e);}
 return [...groups].sort((a,b)=>a[0]-b[0]).map(([time,items])=>({time,position:'aboveBar',shape:'circle',color:'#70d7ef',text:labels?(items.length>1?`${items.length} events`:items[0].title||items[0].name):''}));
}
export function eventFamily(event){return event.category==='CANDLE WATCH'?'Candle patterns':event.category==='PATTERN WATCH'?'Indicator watches':event.category==='SETUP'?'Setup changes':'Crossovers';}
export function readChartPreferences(){
 try{const saved=JSON.parse(localStorage.getItem('index-desk-clear-chart-v1'));return {overlays:{...cleanOverlays,...Object.fromEntries(Object.entries(saved?.overlays||{}).filter(([k,v])=>Object.hasOwn(cleanOverlays,k)&&typeof v==='boolean'))},momentum:['RSI','MACD','ADX'].includes(saved?.momentum)?saved.momentum:'RSI',compare:saved?.compare===true};}catch{return {overlays:{...cleanOverlays},momentum:'RSI',compare:false};}
}
