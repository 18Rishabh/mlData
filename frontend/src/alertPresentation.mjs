// Presentation only: never derive trade eligibility or new market signals.
export const levelStates={
 'CLOSED ABOVE':{label:'Closed above',tone:'above',direction:'up',meaning:'Price finished above this reference after the buffer check. One close does not establish follow-through.'},
 'CLOSED BELOW':{label:'Closed below',tone:'below',direction:'down',meaning:'Price finished below this reference after the buffer check. One close does not establish follow-through.'},
 'FAILED BREAK BELOW':{label:'Returned above',tone:'above',direction:'up',meaning:'The previous close below did not hold. Price returned above the line; this does not confirm an upward trend.'},
 'FAILED BREAK ABOVE':{label:'Returned below',tone:'below',direction:'down',meaning:'The previous close above did not hold. Price returned below the line; this does not confirm a downward trend.'},
 'REJECTED TEST ABOVE':{label:'Test rejected',tone:'below',direction:'down',meaning:'The wick reached the previously known line, but the candle closed below it. A wick test alone is not a reversal signal.'},
 'HELD TEST BELOW':{label:'Test held',tone:'above',direction:'up',meaning:'The wick reached the previously known line, but the candle closed above it. A held test alone is not an entry signal.'}
};
export const finiteNumber=value=>typeof value==='number'&&Number.isFinite(value);
export function levelState(value){
 return Object.hasOwn(levelStates,value)?levelStates[value]:{label:typeof value==='string'&&value?value:'Event unavailable',tone:'unknown',direction:null,meaning:'No plain-language definition is available for this recorded event. Check the original message.'};
}
export function groupLevelEvents(events){
 const groups=new Map();
 for(const row of Array.isArray(events)?events:[]){
  if(!row||typeof row!=='object'||Array.isArray(row))continue;
  const minutes=finiteNumber(row.minutes)&&row.minutes>0?row.minutes:null;
  if(!groups.has(minutes))groups.set(minutes,[]);
  groups.get(minutes).push(row);
 }
 return [...groups].sort(([a],[b])=>(a??Infinity)-(b??Infinity)).map(([minutes,rows])=>{
  const states=[...new Set(rows.map(row=>row.state))],count=rows.length;
  const noun=count===1?'reference':'references';
  const summaries={
   'CLOSED ABOVE':`Price closed above ${count} ${noun}.`,
   'CLOSED BELOW':`Price closed below ${count} ${noun}.`,
   'FAILED BREAK BELOW':`Moves below ${count} ${noun} did not hold.`,
   'FAILED BREAK ABOVE':`Moves above ${count} ${noun} did not hold.`,
   'REJECTED TEST ABOVE':`Price tested ${count} ${noun} and closed below.`,
   'HELD TEST BELOW':`Price tested ${count} ${noun} and closed above.`
  };
  return {minutes,rows,states,summary:states.length===1&&Object.hasOwn(summaries,states[0])?summaries[states[0]]:`${count} separate observations; compare the rows below.`};
 });
}
export function shortObservation(message){
 if(typeof message!=='string'||!message.trim())return 'Open the recorded details for this observation.';
 const first=message.split(/(?<=[.!?])\s+(?=[A-Z])/)[0];
 // Use whole sentences only. Do not shorten away a qualification mid-sentence.
 return first.length<=260?first:'A recorded indicator observation is available. Open the original message for its full context.';
}
