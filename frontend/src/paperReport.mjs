import {validateIndexStudy} from './indexStudy.mjs';
export function validatePaperReport(data){
 if(data?.mode==='INDEX_STUDY'||data?.schema==='index-study-report-v1')return validateIndexStudy(data);
 if(data?.mode!=='PAPER'||!['SYNTHETIC','RECORDED'].includes(data.data_kind)||!Array.isArray(data.curve)||data.curve.length>10000)throw new Error('Choose an offline PAPER report, not an input or broker file.');
 for(const key of ['net_pnl','ending_closed_equity','max_closed_trade_drawdown'])if(typeof data[key]!=='string'||!data[key].trim()||!Number.isFinite(Number(data[key])))throw new Error('Report contains invalid totals.');
 if(!Number.isInteger(data.closed_trades)||data.closed_trades!==data.curve.length)throw new Error('Report trade count does not match its records.');
 if(!Array.isArray(data.limitations)||data.limitations.some(x=>typeof x!=='string'))throw new Error('Report limitations are missing.');
 if(data.curve.some(t=>!t||typeof t.id!=='string'||!Number.isFinite(Date.parse(t.closed_at))||typeof t.net_pnl!=='string'||!t.net_pnl.trim()||!Number.isFinite(Number(t.net_pnl))||typeof t.closed_equity!=='string'||!t.closed_equity.trim()||!Number.isFinite(Number(t.closed_equity))))throw new Error('Report contains invalid trade records.');
 if(data.replay){
  for(const key of ['cash','realized_pnl'])if(typeof data.replay[key]!=='string'||!data.replay[key].trim()||!Number.isFinite(Number(data.replay[key])))throw new Error('Replay contains invalid account totals.');
  if(!Number.isInteger(data.replay.events)||data.replay.events<0||data.replay.events>10000)throw new Error('Replay event count is invalid.');
  const daily=data.replay.daily_pnl;
  if(daily){
   if(typeof daily.day!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(daily.day))throw new Error('Daily result date is invalid.');
   for(const key of ['baseline_equity','equity','net'])if(daily[key]!==null&&(typeof daily[key]!=='string'||!daily[key].trim()||!Number.isFinite(Number(daily[key]))))throw new Error('Daily result contains invalid values.');
   if((daily.baseline_equity===null)!==(daily.net===null))throw new Error('Daily result needs a recorded baseline.');
  }
 }
 return data;
}

export async function readPaperFile(file){
 if(file.size>2*1024*1024)throw new Error('Choose a report smaller than 2 MB.');
 let text;
 try{text=await file.text();}catch{throw new Error('Could not read this file. Choose it again.');}
 let data;
 try{data=JSON.parse(text);}catch{throw new Error('Invalid JSON report.');}
 return validatePaperReport(data);
}
