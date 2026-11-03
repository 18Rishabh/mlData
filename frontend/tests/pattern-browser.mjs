import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
const bar=fixture.research.chart_bars['5'].at(-1), time=Date.parse(bar.time)/1000;
const pattern={key:'BB_RSI_STRETCH_LOW',category:'PATTERN WATCH',stage:'STRETCH',title:'RSI + lower-band stretch',direction:'NEUTRAL',minutes:5,time,observed_at:new Date((time+300)*1000).toISOString(),message:'RSI14 below 24 and close below the lower band.',next_check:'Watch for a later close inside the band, RSI above 30 and price above the prior high.',evidence:['Closed price 25000; RSI14 23.','Bollinger 20/2 lower 25010, upper 25100.'],cautions:['Experimental pattern; no validated win rate.','Strong trends can continue outside bands.']};
fixture.research.indicator_signals['5']={status:'READY',as_of:pattern.observed_at,events:[pattern],pattern_history:[pattern],summary:'Synthetic mechanics check'};
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700}),page=await context.newPage(),errors=[];let stale=false;
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{assert.equal(route.request().method(),'GET');const path=new URL(route.request().url()).pathname;let body;
 if(path.includes('/dashboard/')){body=structuredClone(fixture);body.provider='dhan';body.quality.usable_for_analysis=!stale;body.quality.quote_source_at=body.quality.chain_received_at=new Date().toISOString();}
 else if(path.endsWith('/notifications'))body={enabled:true,items:[{id:'pattern-qa',kind:'PATTERN WATCH',symbol:'NIFTY',message:pattern.message,pattern,observed_at:pattern.observed_at,created_at:pattern.observed_at}],errors:{}};
 else if(path.endsWith('/overview'))body=[];else if(path.endsWith('/context'))body={provider:'mock'};else if(path.includes('reference-levels'))body={items:[]};
 await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline QA'})});});
 await page.goto('http://127.0.0.1:5174');await page.locator('.chartHost canvas').first().waitFor();
 const chart=page.locator('.chartCard').first(),select=chart.getByLabel('Inspect crossover',{exact:true});
 await select.selectOption(`pattern:${pattern.key}:${time}`);
 await chart.locator('.patternBadge').first().waitFor();
 assert.match(await chart.locator('.chartEventDetails').innerText(),/RSI14 below 24/);
 await chart.screenshot({path:`.verification/browser/pattern-chart-${width}.png`});
 await page.locator('.indicatorSignals').getByRole('button',{name:'5 min',exact:true}).click();
 await page.locator('.indicatorSignals .patternWatch').waitFor();
 await page.getByRole('button',{name:/Alerts/}).first().click();
 await page.locator('[data-category="PATTERN WATCH"]').waitFor();
 await page.getByLabel('Condition',{exact:true}).selectOption('PATTERN WATCH');
 await page.locator('[data-category="PATTERN WATCH"]').screenshot({path:`.verification/browser/pattern-alert-${width}.png`});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 stale=true;await page.reload();
 await page.locator('.indicatorSignals').waitFor();assert.equal(await page.locator('.indicatorSignals .patternWatch').count(),0);
 results.push({width,status:'PASS',chartPattern:true,alertCategory:true,staleSuppression:true});await context.close();
}await writeFile('.verification/browser/pattern-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}

