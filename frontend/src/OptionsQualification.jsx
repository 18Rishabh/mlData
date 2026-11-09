import React from 'react';

const reasons={NO_OPTION_OBSERVATIONS:'No exact-option observations for this index.',CONTRACT_IDENTITY_INCOMPLETE:'Some contract identities are incomplete or inconsistent.',BOOK_SOURCE_TIME_MISSING:'Option-book source timestamps are missing.',BOOK_SOURCE_TIME_STALE_OR_FUTURE:'Some book source times are stale or in the future.',BOOK_CLOCK_SEMANTICS_UNVERIFIED:'Provider book-clock meaning is unverified.',DISPLAYED_QUANTITIES_UNAVAILABLE:'Top bid/ask quantities are unavailable.',DISPLAYED_PRICES_INVALID:'Top bid/ask prices are unavailable, locked or crossed.',LOT_SIZE_UNAVAILABLE:'Observed lot sizes are unavailable.',TICK_UNITS_UNAVAILABLE:'Tick sizes in rupees are unavailable.',HISTORICAL_CONTRACT_RULES_UNVERIFIED:'Historical lot/tick rules are unverified.',INDEPENDENT_FEED_VALIDATION_INCOMPLETE:'Independent feed validation is incomplete.',MARKET_RISK_ENGINE_UNQUALIFIED:'The real-market risk engine is not qualified.',STRATEGY_VALIDATION_INCOMPLETE:'Strategy validation is incomplete.',PARTIAL_AUDIT:'Only part of the selected date was audited.'};
const count=value=>Number.isInteger(value)&&value>=0?value:'Unavailable';

export default function OptionsQualification({report}){
 if(!report||report.schema!=='options-observation-gaps-v1')return <p className="ol-muted">Per-index qualification detail is unavailable from this report.</p>;
 const rows=Array.isArray(report.indexes)?report.indexes:[];
 return <section aria-label="Index qualification gaps"><h3>What is still missing for each index?</h3>
  <p>These are observations from the selected report date, not current trading signals. A practice-account result cannot qualify a market entry.</p>
  {report.partial&&<p className="ol-error">Partial audit: counts below are incomplete.</p>}
  {['NIFTY','BANKNIFTY','SENSEX'].map(symbol=>{
   const row=rows.find(value=>value?.symbol===symbol);
   return <details key={symbol} className="qualificationIndex"><summary>{symbol} — DATA BLOCKED · {row?count(row.option_observations):'Unavailable'} option samples</summary>
    {row?<>{row.option_observations>0?<dl className="ol-facts">{[['Future context samples',row.future_context_observations],['Missing book source timestamps',row.missing_book_source_time],['Stale / future book times',row.stale_or_future_book_source_time],['Unverified book-clock declarations',row.unverified_book_clock_semantics],['Missing top quantities',row.missing_top_quantities],['Invalid top prices',row.invalid_top_prices],['Missing lot sizes',row.missing_lot_size],['Missing tick units',row.missing_tick_units]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{count(value)}</dd></div>)}</dl>:<p>No option samples: book and contract checks are not assessed. Future context samples: {count(row.future_context_observations)}.</p>}
    <ul>{(Array.isArray(row.reason_codes)?row.reason_codes:[]).map((reason,i)=><li key={`${reason}-${i}`}>{reasons[reason]||'An additional qualification check is incomplete.'}</li>)}</ul></>:<p>No per-index audit result is available.</p>}
   </details>;
  })}
  <p className="ol-muted">Samples without a recognized index: {count(report.unassigned_observations)}. Futures are context only. Trade time and receipt time never substitute for option-book source time. A timestamp declaration alone does not verify a feed.</p>
 </section>;
}
