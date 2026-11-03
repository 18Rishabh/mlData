export function zoneDistance(zone, price){
 if(!Number.isFinite(price)||!Number.isFinite(zone?.low)||!Number.isFinite(zone?.high)||zone.low>zone.high)return null;
 return price<zone.low?zone.low-price:price>zone.high?zone.high-price:0;
}
export function orderedZones(zones,price){
 return [...(zones||[])].filter(z=>zoneDistance(z,price)!==null).sort((a,b)=>Math.abs(zoneDistance(a,price))-Math.abs(zoneDistance(b,price)));
}
