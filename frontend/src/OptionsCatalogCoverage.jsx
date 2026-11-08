import React from 'react';

export default function OptionsCatalogCoverage({catalog}){
 if(!Array.isArray(catalog?.indexes))return <p className="ol-muted">Per-index catalog coverage is unavailable from this server.</p>;
 return <section aria-label="Contract catalog coverage"><h3>Contract metadata by index</h3>
  <p>Metadata identifies observed contracts and lot sizes. Historical rules, tick-price units and executable quote timing still require verification.</p>
  <dl className="ol-facts">{['NIFTY','BANKNIFTY','SENSEX'].map(symbol=>{
   const row=catalog.indexes.find(item=>item?.symbol===symbol);
   const count=Number.isInteger(row?.contracts)&&row.contracts>=0?row.contracts:null;
   const fresh=row?.fresh===true&&catalog.fresh===true&&count>0;
   return <div key={symbol}><dt>{symbol}</dt><dd>{fresh?`${count} observed contracts`:'Fresh metadata unavailable'}</dd>
    <p className="ol-muted">{row?.exact_quote_sampling_supported===true?'Exact-quote recorder supports this index when enabled.':'Exact-quote recording is not integrated for this index.'}</p>
    {fresh&&row.nearest_future&&<p className="ol-muted">Nearest observed future: {row.nearest_future.expiry}. No futures quote qualification.</p>}
   </div>;
  })}</dl>
 </section>;
}
