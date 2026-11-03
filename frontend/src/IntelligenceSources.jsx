import React from 'react';

const sources=[
 ['Hindi business live TV','CNBC Awaaz live on Moneycontrol','https://hindi.moneycontrol.com/tv/','Open the official live-TV page. Broadcast headlines are not transcribed or imported into this dashboard.'],
 ['Publisher headlines','Moneycontrol Hindi RSS','https://hindi.moneycontrol.com/rss','Markets and economy headlines are integrated in Today. Publisher feed delays are unknown; this is not an instant news wire.'],
 ['India company events','NSE announcements and board meetings','https://www.nseindia.com/companies-listing/corporate-filings-application?id=allAnnouncements','Check original filings, results notices and meeting dates. A board meeting date is not an exact result publication time.'],
 ['Results and calls','Screener company filings','https://www.screener.in/filings/','Browse results, upcoming calls and original documents. Opens the source; no paid export or automated financial extraction.'],
 ['India economic calendar','MoSPI release calendar','https://mospi.gov.in/release-calendar','Check CPI, GDP and IIP publication schedules and revisions.'],
 ['Indian policy','RBI releases and notifications','https://www.rbi.org.in/Scripts/rss.aspx','Official headlines are integrated in Today. Feed times without a timezone are interpreted as IST.'],
 ['Global economic calendar','Forex Factory','https://www.forexfactory.com/calendar','Check event importance, forecasts and releases. Set the website timezone to India; global events are supplementary context.'],
 ['US monetary policy','Federal Reserve meeting calendar','https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm','Policy decisions, statements and minutes have separate dates.'],
 ['Crude oil events','EIA petroleum release schedule','https://www.eia.gov/petroleum/supply/weekly/schedule.php','Oil inventory release times follow US Eastern time, daylight saving and holiday exceptions.'],
 ['Company research','Tijori','https://www.tijorifinance.com/dashboard/','Business and sector context. External research site; some features may require an account or subscription.'],
];
export default function IntelligenceSources(){
 return <section aria-label="Free research and calendar sources"><p className="muted">Source shortcuts, not an imported calendar. Open the original website for current dates and figures. No paid service is connected.</p><div className="sourceGrid">{sources.map(([group,name,url,note])=><article className="newsItem" key={name}><span className="eyebrow">{group}</span><a href={url} target="_blank" rel="noopener noreferrer">{name} ↗</a><p className="muted">{note}</p></article>)}</div></section>;
}
