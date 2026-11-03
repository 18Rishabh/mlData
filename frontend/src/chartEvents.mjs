// Retrospective annotations of the plotted series, never replayed as notifications.
export function chartEvents(research,frame){
 const bars=research.chart_bars?.[frame]||[],technical=research.chart_technicals?.[frame]||{},emas=research.chart_emas?.[frame]||{};
 const map=points=>new Map((points||[]).filter(p=>Number.isFinite(p.time)&&Number.isFinite(p.value)).map(p=>[p.time,p.value]));
 const pairs=[['EMA20 / SMA50',emas['20'],technical.sma50,'price'],['EMA20 / EMA30',emas['20'],emas['30'],'price'],['SMA22 / SMA33',technical.sma22,technical.sma33,'price'],['MACD / signal',technical.macd,technical.macd_signal,'MACD'],['RSI / 50',technical.rsi,(technical.rsi||[]).map(p=>({...p,value:50})),'RSI'],['+DI / -DI',technical.plus_di,technical.minus_di,'ADX']];
 const events=[],rsi=map(technical.rsi),adx=map(technical.adx);
 for(const [name,fast,slow,pane] of pairs){
  const a=map(fast),b=map(slow);
  for(let i=1;i<bars.length;i++){
   const before=Date.parse(bars[i-1].time)/1000,time=Date.parse(bars[i].time)/1000;
   if(time-before!==Number(frame)*60)continue;
   const values=[a.get(before),b.get(before),a.get(time),b.get(time)];if(!values.every(Number.isFinite))continue;
   const old=values[0]-values[1],now=values[2]-values[3];
   const direction=old<=0&&now>0?'UP':old>=0&&now<0?'DOWN':null;if(!direction)continue;
   const evidence=[],cautions=[];
   if(rsi.has(time)) (direction==='UP'?rsi.get(time)>50:rsi.get(time)<50)?evidence.push(`RSI ${rsi.get(time).toFixed(1)} agrees with the cross.`):cautions.push(`RSI ${rsi.get(time).toFixed(1)} does not agree.`);
   else cautions.push('RSI at this candle is unavailable.');
   if(adx.has(time)) (adx.get(time)>=25?evidence:cautions).push(`ADX ${adx.get(time).toFixed(1)}: ${adx.get(time)>=25?'trend strength present':'trend strength not established'}.`);
   else cautions.push('ADX at this candle is unavailable.');
   events.push({id:`${name}:${time}`,name,pane,time,known_at:(time+Number(frame)*60)*1000,direction,
    title:`${name} ${direction==='UP'?'bullish':'bearish'} cross`,evidence,cautions,
    description:`${name.split(' / ')[0]} crossed ${direction==='UP'?'above':'below'} ${name.split(' / ')[1]} on this completed ${frame}m candle.`,
    next:'A later close must hold the direction; a cross alone is not confirmation. Review nearby price levels.'});
  }
 }
 const times=new Set(bars.map(b=>Date.parse(b.time)/1000));
 for(const p of [...(research.indicator_signals?.[frame]?.pattern_history||[]),...(research.indicator_signals?.[frame]?.candle_history||[])]){
  if(!times.has(p.time))continue;
  events.push({id:`pattern:${p.key}:${p.time}`,name:p.title,pane:'price',category:p.category||'PATTERN WATCH',stage:p.stage,
   time:p.time,known_at:Date.parse(p.observed_at),direction:p.direction,title:p.title,
   evidence:p.evidence||[],cautions:p.cautions||[],description:p.message,
   next:[p.next_check,p.invalidation].filter(Boolean).join(' ')});
 }
 return events.sort((a,b)=>a.time-b.time||a.name.localeCompare(b.name));
}
export function eventMarkers(events){
 const candles=events.filter(e=>e.category==='CANDLE WATCH').map(e=>({time:e.time,position:e.direction==='DOWN'?'aboveBar':'belowBar',shape:'square',color:'#70d7ef',text:e.title}));
 const patterns=events.filter(e=>e.category==='PATTERN WATCH').map(e=>({time:e.time,position:'belowBar',shape:'square',color:'#c59fff',text:({'STRETCH':'RSI+BB stretch','RECOVERY':'Band recovery','MOMENTUM':'RSI recovery','ALIGNMENT':'MACD+ADX'})[e.stage]||'Pattern'}));
 events=events.filter(e=>!['PATTERN WATCH','CANDLE WATCH'].includes(e.category));
 const groups=new Map();for(const e of events){if(!groups.has(e.time))groups.set(e.time,[]);groups.get(e.time).push(e);}
 return [...groups].map(([time,items])=>{const directions=new Set(items.map(e=>e.direction)),d=directions.size===1?items[0].direction:'MIXED';const label={'EMA20 / SMA50':'EMA/SMA','EMA20 / EMA30':'EMA cross','SMA22 / SMA33':'SMA cross','MACD / signal':'MACD','RSI / 50':'RSI50','+DI / -DI':'DI'}[items[0].name]||items[0].name;return {time,position:d==='UP'?'belowBar':'aboveBar',shape:d==='UP'?'arrowUp':d==='DOWN'?'arrowDown':'circle',color:d==='UP'?'#79e0b6':d==='DOWN'?'#ff9a9f':'#f1c875',text:items.length>1?`${items.length} crosses`:label+(d==='UP'?' ↑':' ↓')};}).concat(patterns,candles).sort((a,b)=>a.time-b.time);
}
