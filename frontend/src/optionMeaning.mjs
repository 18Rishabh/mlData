const valid=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
export function optionMeaning(row,side,spot,usable){
 if(!usable)return {title:'Live interpretation paused',text:'This is an earlier snapshot. Wait for fresh inputs.',tone:'neutral'};
 const price=row?.[`${side}_ltp`],previous=row?.[`${side}_previous_close`],oi=row?.[`${side}_oi`],oldOi=row?.[`${side}_prev_oi`];
 if(!valid(price)||!valid(previous)||previous===0||!valid(oi)||!valid(oldOi))return {title:'Not enough evidence',text:'A valid premium and previous-day price/OI baseline are required. Missing values are not zero.',tone:'neutral'};
 const priceChange=price-previous,oiChange=oi-oldOi;
 let title=oiChange>0?'Open positions increased':oiChange<0?'Open positions decreased':'Open positions unchanged';
 let description=oiChange>0?'More contracts remain open.':oiChange<0?'Fewer contracts remain open.':'The outstanding position count is unchanged.';
 description+=priceChange>0?' The option premium rose.':priceChange<0?' The option premium fell.':' The option premium is unchanged.';
 const pattern=oiChange>0&&priceChange>0?'Often called long build-up':oiChange>0&&priceChange<0?'Often called short build-up':oiChange<0&&priceChange>0?'Often called short covering':oiChange<0&&priceChange<0?'Often called long unwinding':'No clear price/OI pattern';
 const intrinsic=Number.isFinite(spot)?(side==='ce'?spot-row.strike:row.strike-spot):null;
 return {title,text:description,pattern:pattern+'; a heuristic, not proof of who bought or sold.',priceChange,oiChange,
  moneyness:intrinsic==null?'Unavailable':intrinsic>0?'In the money':intrinsic<0?'Out of the money':'At the money',tone:'neutral',
  caution:'Changes are versus the previous day. Every open contract has a long and a short side. IV, time decay and hedges can change premiums; this is not a buy/sell instruction.'};
}
