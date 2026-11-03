export function optionLiquidity(row,side){
 const bid=row?.[side+'_bid'],ask=row?.[side+'_ask'];
 if(!Number.isFinite(bid)||!Number.isFinite(ask)||bid<=0||ask<=0)return {status:'Two-sided quote unavailable',spread:null,percent:null};
 if(ask<bid)return {status:'Crossed quote / invalid',spread:null,percent:null};
 const spread=ask-bid;
 return {status:spread===0?'Locked quote':'Quoted spread',spread,percent:100*spread/((bid+ask)/2)};
}
