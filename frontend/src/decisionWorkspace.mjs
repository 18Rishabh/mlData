// Fail closed on old servers, wrong-index responses and expired browser snapshots.
export function decisionWorkspace(decision, symbol, usable, now) {
 const base={state:'DATA BLOCKED',action:'WAIT',available:false,watch:'WAIT',scores:null,decisionId:null,reasons:[]};
 if(!decision||decision.schema!=='index-decision-v1'||decision.symbol!==symbol)return base;
 const age=(now-Date.parse(decision.evaluated_at))/1000;
 const remaining=Date.parse(decision.valid_until)-now;
 const available=usable===true&&decision.data_state==='AVAILABLE'&&Number.isFinite(now)&&
  Number.isFinite(age)&&age>=-5&&age<=15&&Number.isFinite(remaining)&&remaining>=0;
 const technical=decision.technical||{};
 const numbers=['bullish_score','bearish_score','coverage'].map(key=>technical[key]);
 const validScores=numbers.every(value=>typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=100)&&numbers[0]+numbers[1]<=numbers[2];
 const watchAge=(now-Date.parse(technical.watch_at))/1000;
 const watch=available&&Number.isFinite(watchAge)&&watchAge>=-5&&watchAge<=15&&['CE WATCH','PE WATCH'].includes(technical.watch)?technical.watch:'WAIT';
 return {...base,available,watch,scores:available&&validScores?technical:null,
  decisionId:typeof decision.decision_id==='string'?decision.decision_id:null,
  reasons:Array.isArray(decision.reason_codes)?decision.reason_codes.filter(x=>typeof x==='string'):[]};
}

export const decisionReasons={
 INDEX_IDENTITY_MISMATCH:'The source index does not match the selected index.',
 BOOK_SOURCE_TIME_UNVERIFIED:'Option bid/ask source time is unverified.',
 HISTORICAL_CONTRACT_RULES_UNVERIFIED:'Dated contract rules need verification.',
 MARKET_PAPER_RISK_ENGINE_UNAVAILABLE:'An options position and risk engine is not available.',
 INDEPENDENT_VALIDATION_INCOMPLETE:'Independent strategy validation is incomplete.',
 LIVE_PROVIDER_REQUIRED:'A live provider is required.',
 INPUT_QUALITY_INCOMPLETE:'Market inputs are incomplete.',
 QUOTE_SOURCE_STALE_OR_MISSING:'The index quote source time is missing or stale.',
 CHAIN_RECEIPT_STALE_OR_MISSING:'The option chain receipt is missing or stale.',
 CLOSED_BAR_EVIDENCE_UNAVAILABLE:'Fresh closed-bar evidence is unavailable.',
 UNSUPPORTED_INDEX:'This index is not supported.'
};
