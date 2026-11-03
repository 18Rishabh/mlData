// Reference overlays only: never feed these selections into signal eligibility.
export function pivotOverlays(pivots, close, all=false){
 const levels=(pivots?.levels||[]).filter(l=>Number.isFinite(l.price)&&l.price>0);
 if(!Number.isFinite(close)||close<=0)return [];
 const sorted=[...levels].sort((a,b)=>a.price-b.price);
 const selected=all?sorted:[sorted.filter(l=>l.price<=close).at(-1),sorted.find(l=>l.price>close)].filter(Boolean);
 return selected.map(l=>({...l,kind:'reference',label:`${pivots.method} ${l.name} / ${pivots.source_date}`}));
}
export function revealDetails(target){
 if(!target)return;
 let parent=target.parentElement;
 while(parent){if(parent.tagName==='DETAILS')parent.open=true;parent=parent.parentElement;}
 if(target.tagName==='DETAILS')target.open=true;
 target.querySelector('summary')?.focus({preventScroll:true});
 target.scrollIntoView({block:'start',behavior:'instant'});
}
