const valid=value=>Number.isFinite(value)&&value>=0;
export function oiDistribution(options,all=false){
 const rows=(options?.rows||[]).filter(r=>Number.isFinite(r.strike)&&r.strike>0);
 const spot=options?.spot;
 const nearby=Number.isFinite(spot)&&spot>0;
 const selected=all?rows:nearby?[...rows].sort((a,b)=>Math.abs(a.strike-spot)-Math.abs(b.strike-spot)||a.strike-b.strike).slice(0,9):[];
 const maximum=rows.reduce((max,r)=>Math.max(max,valid(r.ce_oi)?r.ce_oi:0,valid(r.pe_oi)?r.pe_oi:0),0);
 return {total:rows.length,maximum,nearby,rows:[...selected].sort((a,b)=>a.strike-b.strike).map(r=>({strike:r.strike,legs:['ce','pe'].map(side=>({side,value:valid(r[side+'_oi'])?r[side+'_oi']:null,width:valid(r[side+'_oi'])?(maximum?r[side+'_oi']/maximum*100:0):null,change:Number.isFinite(r[side+'_oi_change'])?r[side+'_oi_change']:null}))}))};
}
