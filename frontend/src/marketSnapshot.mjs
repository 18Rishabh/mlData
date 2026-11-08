const finite=x=>typeof x==='number'&&Number.isFinite(x);
const ageOk=(at,now,max)=>{const age=(now-Date.parse(at))/1000;return Number.isFinite(age)&&age>=0&&age<=max;};
export function sensexFiveBarReturn(history,now){
 if(!Number.isFinite(now)||history?.symbol!=='SENSEX'||history?.provider!=='dhan'||!Array.isArray(history.days)||history.days.length<6)return null;
 const days=history.days.slice(-6),today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(now));
 const validDay=day=>{if(!/^\d{4}-\d{2}-\d{2}$/.test(day||''))return false;const millis=Date.parse(day+'T00:00:00Z');return Number.isFinite(millis)&&new Date(millis).toISOString().slice(0,10)===day;};
 if(days.some((d,i)=>!validDay(d?.date)||d.date>=today||!finite(d?.price?.close)||d.price.close<=0||(i>0&&days[i-1].date>=d.date)))return null;
 const last=days[5], age=(Date.parse(today+'T00:00:00Z')-Date.parse(last.date+'T00:00:00Z'))/86400000;
 if(!Number.isFinite(age)||age<1||age>7)return null;
 return {percent:(last.price.close/days[0].price.close-1)*100,base:days[0].date,asOf:last.date};
}
export function snapshot(data,usable,now,references,overview){
 const frame=data?.research?.frames?.find(f=>f.minutes===5);
 const goodFrame=usable&&frame?.history_complete===true&&!['STALE','WARMING UP','INCOMPLETE HISTORY'].includes(frame.direction)&&ageOk(frame.as_of,now,420);
 const rsi=goodFrame&&finite(frame.rsi14)&&frame.rsi14>=0&&frame.rsi14<=100?frame.rsi14:null;
 const view=data?.research?.market_view;
 const direction=usable&&view?.status==='READY'&&ageOk(view.as_of,now,90)&&['UP','DOWN','MIXED'].includes(view.direction)?view.direction:null;
 const o=usable?data?.research?.option_summary:null;
 const spot=data?.market?.spot;
 const zones=Array.isArray(data?.research?.zones)?data.research.zones:[];
 const inside=usable&&finite(spot)?zones.find(z=>['DEMAND CANDIDATE','SUPPLY CANDIDATE'].includes(z.kind)&&finite(z.low)&&finite(z.high)&&z.low<=spot&&spot<=z.high&&ageOk(z.confirmed_at,now,86400)):null;
 const vix=references?.state?.items?.find(r=>r.name==='INDIA VIX');
 const vixValue=!references?.error&&finite(vix?.level)&&vix.level>0&&ageOk(vix.source_at,now,60)?vix.level:null;
 const daily={};
 for(const symbol of ['NIFTY','BANKNIFTY','SENSEX']){
  const row=overview?.rows?.find(r=>r.symbol===symbol);
  daily[symbol]=['dhan','upstox'].includes(data?.provider)&&!overview?.error&&row?.status!=='mock'&&row?.status!=='unavailable'&&finite(row?.change_pct)&&ageOk(row.source_at,now,15)?row.change_pct:null;
 }
 return {rsi,zone:rsi==null?'Unavailable':rsi>=70?'Overbought':rsi<=30?'Oversold':'Between 30 and 70',direction,priceZone:inside?inside.kind:null,
  pcr:finite(o?.pcr)&&o.pcr>=0?o.pcr:null,ceOi:finite(o?.ce_oi_change)?o.ce_oi_change:null,peOi:finite(o?.pe_oi_change)?o.pe_oi_change:null,
  ceIv:finite(o?.atm_call_iv)&&o.atm_call_iv>=0?o.atm_call_iv:null,peIv:finite(o?.atm_put_iv)&&o.atm_put_iv>=0?o.atm_put_iv:null,vix:vixValue,daily};
}
