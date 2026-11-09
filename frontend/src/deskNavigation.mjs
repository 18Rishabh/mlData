const symbols=['NIFTY','BANKNIFTY','SENSEX'];
const views=['overview','options','news','decision','history','alerts','learn','paper','stocks','charts','server-paper'];
export function initialNavigation(search=''){
 const params=new URLSearchParams(search);
 return {symbol:symbols.includes(params.get('symbol'))?params.get('symbol'):'NIFTY',
         page:views.includes(params.get('view'))?params.get('view'):'overview'};
}
