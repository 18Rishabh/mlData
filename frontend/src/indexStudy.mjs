const horizons=['5','15','30'];
const finite=x=>typeof x==='number'&&Number.isFinite(x)&&Math.abs(x)<=2e9;
const count=x=>Number.isInteger(x)&&x>=0&&x<=1000;
const text=x=>typeof x==='string'&&x.trim().length>0&&x.length<=2000;
const date=x=>typeof x==='string'&&Number.isFinite(Date.parse(x))&&/(Z|[+-]\d{2}:\d{2})$/.test(x);
export function validateIndexStudy(data){
 const fail=()=>{throw new Error('Invalid index study report. Generate a new index-study-report-v1 report.');};
 if(data?.schema!=='index-study-report-v1'||data.mode!=='INDEX_STUDY'||!['SYNTHETIC','HISTORICAL_BARS'].includes(data.data_kind))fail();
 if(!['NIFTY','BANKNIFTY','SENSEX'].includes(data.symbol)||data.exchange!==(data.symbol==='SENSEX'?'BSE':'NSE'))fail();
 if(!date(data.as_of)||!text(data.strategy_version)||!text(data.rule)||!text(data.source?.name)||!date(data.source?.retrieved_at)||data.source?.availability_assumption!=='BAR_END_ASSUMED')fail();
 if(!Array.isArray(data.limitations)||data.limitations.length>30||!data.limitations.length||data.limitations.some(x=>!text(x)))fail();
 if(!Array.isArray(data.sessions)||!data.sessions.length||data.sessions.length>1000||!Number.isInteger(data.excluded_unclosed_bars)||data.excluded_unclosed_bars<0||data.excluded_unclosed_bars>100000)fail();
 const coverage={}, seen=new Set(), horizonCoverage=Object.fromEntries(horizons.map(h=>[h,{}]));
 for(const row of data.sessions){
  if(!row||typeof row.date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(row.date)||!Number.isFinite(Date.parse(row.date))||seen.has(row.date)||!['signal','no_signal','pending','unavailable'].includes(row.status))fail();
  seen.add(row.date);coverage[row.status]=(coverage[row.status]||0)+1;
  if(!count(row.completed_bars)||!count(row.expected_bars)||row.expected_bars<17||row.completed_bars>row.expected_bars||!row.horizons||typeof row.horizons!=='object')fail();
  if(row.status==='signal'){
   if(!date(row.signal_at)||Date.parse(row.signal_at)>Date.parse(data.as_of)||!['UP','DOWN'].includes(row.direction)||!finite(row.reference_close)||row.reference_close<=0||!finite(row.opening_high)||!finite(row.opening_low)||row.opening_low<=0||row.opening_high<row.opening_low)fail();
   for(const h of horizons){
    const value=row.horizons[h];
    if(!value||!['measured','pending','missing_bars','session_censored'].includes(value.status))fail();
    horizonCoverage[h][value.status]=(horizonCoverage[h][value.status]||0)+1;
    for(const k of ['directional_points','favourable_points','adverse_points'])if(value.status==='measured'?(!finite(value[k])||(k!=='directional_points'&&value[k]<0)):value[k]!==null)fail();
   }
  }else if(row.signal_at!==null||row.direction!==null||row.reference_close!==null||!text(row.reason)||Object.keys(row.horizons).length)fail();
 }
 const sameCounts=(a,b)=>a&&typeof a==='object'&&!Array.isArray(a)&&Object.keys(a).every(k=>count(a[k])&&a[k]===(b[k]||0))&&Object.keys(b).every(k=>a[k]===b[k]);
 if(!sameCounts(data.session_coverage,coverage))fail();
 for(const h of horizons){
  const value=data.summary?.[h], measured=horizonCoverage[h].measured||0;
  if(!value||value.measured!==measured||!sameCounts(value.coverage,horizonCoverage[h]))fail();
  for(const k of ['directional_points','favourable_points','adverse_points'])if(measured?(!finite(value['median_'+k])||(k!=='directional_points'&&value['median_'+k]<0)):value['median_'+k]!==null)fail();
 }
 return data;
}
