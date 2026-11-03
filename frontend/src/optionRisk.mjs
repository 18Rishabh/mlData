import {optionLiquidity} from './optionLiquidity.mjs';

const positive = value => Number.isFinite(value) && value > 0;
const failure = reason => ({ok:false,reason});

export function expiryTime(expiry){
 if(!/^\d{4}-\d{2}-\d{2}$/.test(expiry||''))return NaN;
 const midnight=Date.parse(expiry+'T00:00:00Z');
 if(!Number.isFinite(midnight)||new Date(midnight).toISOString().slice(0,10)!==expiry)return NaN;
 // Current index contracts: regular expiry-session close. No holiday inference.
 return Date.parse(expiry+'T15:30:00+05:30');
}

export function compareContracts(options,side='ce',sort='distance'){
 if(!['ce','pe'].includes(side)||!positive(options?.spot))return [];
 const rows=(options.rows||[]).filter(r=>positive(r.strike))
  .map(row=>({...row,liquidity:optionLiquidity(row,side)}))
  .sort((a,b)=>Math.abs(a.strike-options.spot)-Math.abs(b.strike-options.spot)||a.strike-b.strike).slice(0,5);
 if(sort==='spread')rows.sort((a,b)=>(a.liquidity.percent??Infinity)-(b.liquidity.percent??Infinity)||a.strike-b.strike);
 else rows.sort((a,b)=>a.strike-b.strike);
 return rows;
}

export function riskBase({options,row,side,usable,now}){
 if(!usable)return failure('Current scenarios paused: fresh, complete inputs are required.');
 const age=(now-Date.parse(options?.received_at))/1000;
 if(!Number.isFinite(age)||age < -5||age>15)return failure('Current scenarios paused: chain receipt is stale or unverified.');
 if(!['ce','pe'].includes(side)||!positive(options?.spot)||!positive(row?.strike))return failure('Select a valid contract.');
 if(!options.rows?.some(r=>r===row))return failure('Contract no longer belongs to this chain snapshot.');
 if(!/^\d+$/.test(String(row[side+'_security_id']||''))||Number(row[side+'_security_id'])<=0)return failure('Contract identity is unavailable.');
 const expires=expiryTime(options.expiry);
 if(!Number.isFinite(expires)||!Number.isFinite(now)||expires<=now)return failure('Expiry is missing, invalid or already reached.');
 const liquidity=optionLiquidity(row,side);
 if(liquidity.spread==null)return failure('A valid two-sided bid/ask quote is required.');
 return {ok:true,entry:row[side+'_ask'],bid:row[side+'_bid'],spread:liquidity.spread,expires};
}

export function expiryScenario(input){
 const base=riskBase(input);if(!base.ok)return base;
 const {row,side,expirySpot,cost}=input;
 if(!Number.isFinite(expirySpot)||expirySpot<0||!Number.isFinite(cost)||cost<0)return failure('Enter a non-negative expiry index level and cost per unit.');
 const intrinsic=Math.max(0,side==='ce'?expirySpot-row.strike:row.strike-expirySpot);
 const debit=base.entry+cost;
 const breakeven=side==='ce'?row.strike+debit:row.strike-debit;
 if(![intrinsic,debit,breakeven].every(Number.isFinite))return failure('Scenario inputs exceed the supported range.');
 return {ok:true,entry:base.entry,intrinsic,pnl:intrinsic-debit,maxLoss:debit,breakeven:breakeven>=0?breakeven:null};
}

export function greekScenario(input){
 const base=riskBase(input);if(!base.ok)return base;
 const {row,side,options,now,movePct,hours,ivPoints,cost}=input;
 if(![movePct,hours,ivPoints,cost].every(Number.isFinite)||Math.abs(movePct)>1||hours<0||hours>24||Math.abs(ivPoints)>2||cost<0)
  return failure('Use an index move within ±1%, 0–24 hours, IV change within ±2 points and non-negative costs.');
 if(base.expires-now<=86400000||now+hours*3600000>=base.expires)return failure('Greek estimates are withheld within 24 hours of expiry or when the scenario reaches expiry. Use expiry payoff instead.');
 const g=row[side+'_greeks'],iv=row[side+'_iv'];
 if(!g||![g.delta,g.gamma,g.theta,g.vega].every(Number.isFinite)||g.gamma<0||g.vega<0||g.delta<(side==='ce'?0:-1)||g.delta>(side==='ce'?1:0)||!positive(iv)||iv+ivPoints<=0)
  return failure('Valid delta, gamma, daily theta, vega and positive IV are required.');
 const move=options.spot*movePct/100;
 const effects={direction:g.delta*move,curvature:0.5*g.gamma*move*move,time:g.theta*hours/24,volatility:g.vega*ivPoints};
 const mark=(base.entry+base.bid)/2+Object.values(effects).reduce((a,b)=>a+b,0);
 const exit=mark-base.spread/2;
 if(!Number.isFinite(exit)||exit<0||mark>(side==='ce'?options.spot+move:row.strike))return failure('This approximation leaves a plausible price range. Reduce the scenario changes.');
 return {ok:true,entry:base.entry,mark,exit,pnl:exit-base.entry-cost,effects};
}

export function numericInput(value){
 return typeof value==='string'&&value.trim()!==''?Number(value):NaN;
}

export function lotScenario(input,expiry,greek){
 const base=riskBase(input);if(!base.ok)return base;
 const fetched=Date.parse(input.metadataAt),age=(input.now-fetched)/1000;
 const day=time=>new Date(time+19800000).toISOString().slice(0,10);
 if(!Number.isFinite(age)||age< -5||age>3600||day(fetched)!==day(input.now))return failure('Current matched lot metadata is unavailable. Per-unit values remain separate.');
 const size=input.row?.[input.side+'_lot_size'],lots=input.lots;
 if(!Number.isSafeInteger(size)||size<=0||size>100000)return failure('Lot size does not have a verified contract match.');
 if(!Number.isSafeInteger(lots)||lots<1||lots>100)return failure('Enter a whole number of lots between 1 and 100.');
 if(!expiry.ok)return failure(expiry.reason);
 const quantity=size*lots;
 const result={ok:true,size,lots,quantity,premium:base.entry*quantity,cost:input.cost*quantity,
  maxLoss:expiry.maxLoss*quantity,expiryPnl:expiry.pnl*quantity,greekPnl:greek.ok?greek.pnl*quantity:null};
 if(![result.premium,result.cost,result.maxLoss,result.expiryPnl,result.greekPnl??0].every(Number.isFinite))return failure('Lot totals exceed the supported numeric range.');
 return result;
}
