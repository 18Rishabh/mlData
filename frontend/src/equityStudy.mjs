import {istDay} from './stockResearch.mjs';
export function studyDefaults(now=new Date()){
 const end=istDay(now),start=new Date(end+'T00:00:00Z');start.setUTCDate(start.getUTCDate()-28);
 return {symbol:'TCS',start:start.toISOString().slice(0,10),end,capital:'100000',risk_pct:'0.25',daily_loss:'1000',position_pct:'10',fee_bps:'10',slippage_bps:'5',min_turnover:'100000000',holdout_sessions:'5',assumptions_accepted:false};
}
export function studyConfig(form){
 const keys=['capital','risk_pct','daily_loss','position_pct','fee_bps','slippage_bps','min_turnover','holdout_sessions'];
 const data=Object.fromEntries(keys.map(k=>[k,form[k]===''?null:Number(form[k])]));
 if(Object.values(data).some(v=>v===null||!Number.isFinite(v)))throw Error('Enter every study limit and cost assumption.');
 return {...data,session_policy:'cash-continuous-prefix-v1',assumptions_accepted:form.assumptions_accepted};
}
export function studyCurve(rows){let sum=0,known=true;return rows.map((r,index)=>{if(r.net_pnl==null)known=false;else if(known)sum+=r.net_pnl;return {date:r.date,index,value:known?sum:null};});}
export function validateStudyFile(data){
 if(!data||data.schema!=='equity-bar-study-v1'||!Array.isArray(data.daily)||!Array.isArray(data.intraday)||!Array.isArray(data.sessions))throw Error('Choose an equity-bar-study-v1 dataset. Decision recordings use a different schema.');
 if(data.daily.length>300||data.intraday.length>3000||data.sessions.length>35)throw Error('Dataset exceeds the study limits.');
 return data;
}
