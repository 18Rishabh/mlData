import {riskBase,lotScenario,expiryScenario} from './optionRisk.mjs';

export const NIFTY_BUDGET=Object.freeze({capital:100000,perTrade:3000,daily:5000});
const wait=reason=>({ok:false,reason});

export function tradeBudget(input){
 const {mode,lossUsed,reservedRisk,availableCapital,stop,cost}=input;
 if(!['intraday','overnight'].includes(mode))return wait('Select a holding mode.');
 if(![lossUsed,reservedRisk,availableCapital,cost].every(v=>Number.isFinite(v)&&v>=0))
  return wait('Enter losses today, open-position risk, available capital and a cost/slippage allowance. Missing is not zero.');
 if(availableCapital>NIFTY_BUDGET.capital)return wait('Available capital cannot exceed your ₹1,00,000 budget.');
 const remaining=Math.max(0,NIFTY_BUDGET.daily-lossUsed-reservedRisk);
 if(remaining===0)return wait('Daily risk budget exhausted. No new trade fits.');
 const budget=Math.min(NIFTY_BUDGET.perTrade,remaining);
 const base=riskBase(input);if(!base.ok)return base;
 if(input.options.source_at){
  const age=(input.now-Date.parse(input.options.source_at))/1000;
  if(!Number.isFinite(age)||age<0||age>15)return wait('Exchange quote timestamp is stale or invalid.');
 }
 const day=value=>new Date(value+19800000).toISOString().slice(0,10);
 if(day(base.expires)===day(input.now))return wait('Expiry-day contracts are excluded from this research plan.');
 if(mode==='overnight'){
  const horizon=Date.parse(input.holdUntil);
  if(!Number.isFinite(horizon)||horizon<=input.now||horizon>=base.expires||day(horizon)<=day(input.now))
   return wait('Choose a planned exit on a later day, before this contract expires.');
 }
 const expiry=expiryScenario({...input,expirySpot:input.options.spot});
 const one=lotScenario({...input,lots:1},expiry,{ok:false});if(!one.ok)return one;
 if(mode==='intraday'&&(!Number.isFinite(stop)||stop<=0||stop>=base.bid))
  return wait('Enter an option-premium exit below the current bid. An index stop is not an option stop.');
 const perLot=mode==='overnight'?one.maxLoss:(base.entry-stop+cost)*one.size;
 const lots=Math.min(Math.floor(budget/perLot),Math.floor(availableCapital/one.maxLoss),100);
 if(!Number.isSafeInteger(lots)||lots<1)return wait('WAIT: one matched lot exceeds your remaining risk or capital budget.');
 const quantity=lots*one.size;
 if(!Number.isFinite(input.row[input.side+'_ask_quantity'])||input.row[input.side+'_ask_quantity']<quantity)
  return wait('Displayed ask quantity does not cover this size. A fill is not established.');
 return {ok:true,mode,lots,quantity,budget,remaining,plannedLoss:perLot*lots,
  premium:base.entry*quantity,totalDebit:one.maxLoss*lots,fullPremiumRisk:one.maxLoss*lots};
}
