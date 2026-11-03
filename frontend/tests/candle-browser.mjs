import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
const now=Date.now(),start=Math.floor(now/300000)*300000;
const oldEnd=Date.parse(fixture.research.chart_bars['5'].at(-1).time);
const shift=start-300000-oldEnd;
fixture.research.chart_bars['5']=fixture.research.chart_bars['5'].map(b=>({...b,time:new Date(Date.parse(b.time)+shift).toISOString()}));
fixture.research.chart_emas['5']={};fixture.research.chart_technicals['5']={};
fixture.research.developing_candles={'5':{status:'DEVELOPING',minutes:5,completed_minutes:2,as_of:new Date(now).toISOString(),closes_at:new Date(now+300000).toISOString(),bar:{time:new Date(start).toISOString(),open:25000,high:25010,low:24990,close:25005},shape:'Long lower wick',note:'Incomplete snapshot; not tick-live. No Telegram alert.'}};
const bar=fixture.research.chart_bars['5'].at(-1), time=Date.parse(bar.time)/1000;
const pattern={key:'HAMMER_FOLLOW',category:'CANDLE WATCH',stage:'FOLLOW_THROUGH',title:'Hammer / range break',direction:'UP',minutes:15,time,observed_at:new Date((time+300)*1000).toISOString(),message:'Later close above the hammer range supports a possible rebound.',next_check:'Watch whether later closes hold above 25040. Compare the broader trend.',invalidation:'A 15m close below 25010 cancels this pattern view.',evidence:['15m close 25052.88; pattern range 25010 to 25040.'],cautions:['Experimental pattern; no validated win rate.','No independent traded-volume confirmation on spot indices.']};
fixture.research.indicator_signals['5']={status:'READY',as_of:pattern.observed_at,events:[pattern],candle_history:[pattern],summary:'Synthetic mechanics check'};
fixture.research.indicator_signals['15']={status:'READY',as_of:pattern.observed_at,events:[pattern],summary:'Synthetic candle check'};
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700}),page=await context.newPage(),errors=[];let stale=false;
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{assert.equal(route.request().method(),'GET');const path=new URL(route.request().url()).pathname;let body;
 if(path.includes('/dashboard/')){body=structuredClone(fixture);body.provider='dhan';body.quality.usable_for_analysis=!stale;body.quality.quote_source_at=body.quality.chain_received_at=new Date().toISOString();}
 else if(path.endsWith('/notifications'))body={enabled:true,items:[{id:'pattern-qa',kind:'CANDLE WATCH',symbol:'NIFTY',message:pattern.message,pattern,observed_at:pattern.observed_at,created_at:pattern.observed_at}],errors:{}};
 else if(path.endsWith('/overview'))body=[];else if(path.endsWith('/context'))body={provider:'mock'};else if(path.includes('reference-levels'))body={items:[]};
 await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline QA'})});});
 await page.goto('http://127.0.0.1:5174');await page.locator('.chartHost canvas').first().waitFor();
 const chart=page.locator('.chartCard').first(),select=chart.getByLabel('Inspect crossover',{exact:true});
 await select.selectOption(`pattern:${pattern.key}:${time}`);
 await chart.locator('.patternBadge').first().waitFor();
 assert.match(await chart.locator('.chartEventDetails').innerText(),/possible rebound/);
 await chart.screenshot({path:`.verification/browser/candle-chart-${width}.png`});
 await chart.locator('.developingCandle').waitFor();
 assert.match(await chart.locator('.developingCandle').innerText(),/2 of 5/);
 await page.locator('.indicatorSignals .candleWatch').waitFor();
 await page.getByRole('button',{name:/Alerts/}).first().click();
 await page.locator('[data-category="CANDLE WATCH"]').waitFor();
 await page.getByLabel('Condition',{exact:true}).selectOption('CANDLE WATCH');
 await page.locator('[data-category="CANDLE WATCH"]').screenshot({path:`.verification/browser/candle-alert-${width}.png`});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 stale=true;await page.reload();
 await page.locator('.indicatorSignals').waitFor();assert.equal(await page.locator('.indicatorSignals .candleWatch').count(),0);
 assert.equal(await page.locator('.developingCandle').count(),0);
 results.push({width,status:'PASS',chartPattern:true,alertCategory:true,staleSuppression:true});await context.close();
}await writeFile('.verification/browser/candle-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}

