import React from 'react';
export default function PriceChange({change,percent}){
 const valid=Number.isFinite(change),pct=Number.isFinite(percent);
 const signed=value=>(value>0?'+':'')+value.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
 return <span className={'priceChange '+(!valid?'muted':change>0?'up':change<0?'down':'neutral')} title="Change versus previous close"><span>{valid?signed(change)+' pts':'Change unavailable'}</span>{pct&&<span> ({signed(percent)}%)</span>}{valid&&change!==0&&<span aria-hidden="true"> {change>0?'↗':'↘'}</span>}</span>;
}
