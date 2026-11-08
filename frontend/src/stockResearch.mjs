export const researchQuestions=[
 ['Business quality','What does the company sell, who competes with it, and what could weaken its advantage?'],
 ['Earnings and cash flow','Check dated filings: revenue, profit, operating cash flow, debt and diluted share count. Cite the original report and page.'],
 ['Valuation scenarios','Build bear / base / bull assumptions only after verified cash flows, discount rate, debt and share-count inputs are available.'],
 ['Thesis and risks','Write the reason for interest, evidence against it, next review date and what would invalidate it.']
];
export function istDay(now=new Date()){
 const p=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now).map(v=>[v.type,v.value]));return `${p.year}-${p.month}-${p.day}`;
}
export function paperConfig(form,symbols){
 const numeric=['capital','risk_pct','daily_loss','position_pct','fee_bps','slippage_bps','max_spread_pct','min_turnover','max_positions'];
 const result=Object.fromEntries(numeric.map(key=>[key,form[key]===''?null:Number(form[key])]));
 if(Object.values(result).some(v=>v===null||!Number.isFinite(v)))throw Error('Enter every paper limit and cost assumption. Blank values are unavailable.');
 return {...result,symbols:symbols.split(',').map(s=>s.trim().toUpperCase()),session_date:form.session_date,session_policy:'cash-continuous-prefix-v1',assumptions_accepted:form.assumptions_accepted,session_confirmed:form.session_confirmed};
}
export function stockBrief(item){
 return {schema:'stock-research-brief-v1',symbol:item.symbol,classification:'TECHNICAL_RESEARCH_ONLY',data:item,
         questions:researchQuestions.map(([area,question])=>({area,question,status:'NEEDS_VERIFIED_SOURCES'})),
         valuation:{status:'UNAVAILABLE',reason:'Verified financial statements and valuation assumptions are not loaded.'},
         note:'No real orders. Technical score is not a win probability, company valuation or validated strategy result.'};
}
