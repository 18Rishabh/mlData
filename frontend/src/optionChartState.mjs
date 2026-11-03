export function optionChartUsable(data,now=Date.now()){
 const frame=data?.research?.frames?.find(f=>f.minutes===5);
 const age=now-Date.parse(frame?.as_of);
 return Boolean(data?.usable&&frame?.history_complete&&Number.isFinite(age)&&age>=0&&age<=420000&&!['STALE','WARMING UP','INCOMPLETE HISTORY'].includes(frame.direction));
}
export function matchingOptionChart(data,symbol,expiry,strike,side){
 return data?.symbol===symbol&&data.expiry===expiry&&data.strike===Number(strike)&&data.side===side;
}
