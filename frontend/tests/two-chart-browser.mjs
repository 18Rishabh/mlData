import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
// Synthetic plotted crossover, to exercise markers and historical explanations.
const ema=fixture.research.chart_emas['5']['20'];fixture.research.chart_technicals['5'].sma50=ema.map((p,i)=>({...p,value:p.value+(i%12<6?2:-2)}));
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700}),page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{assert.equal(route.request().method(),'GET');const path=new URL(route.request().url()).pathname;let body;if(path.includes('/dashboard/'))body=fixture;else if(path.endsWith('/overview'))body=[];else if(path.endsWith('/context'))body={provider:'mock'};else if(path.includes('reference-levels'))body={items:[]};await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline QA'})});});
 await page.goto('http://127.0.0.1:5174');await page.locator('.chartHost canvas').first().waitFor();
 const chart=page.locator('.chartCard').first();await chart.getByRole('button',{name:'MACD',exact:true}).waitFor();
 assert.equal(await chart.getByRole('button',{name:'RSI',exact:true}).getAttribute('aria-pressed'),'true');
 const select=chart.getByLabel('Inspect crossover',{exact:true}),value=await select.locator('option').evaluateAll(options=>options.find(o=>o.value&&o.textContent.includes('EMA20 / SMA50'))?.value);assert.ok(value);await select.selectOption(value);await chart.getByText(/Known at candle close:/).waitFor();
 assert.match(await chart.locator('.chartEventDetails').innerText(),/historical chart annotations/);
 await chart.scrollIntoViewIfNeeded();await chart.screenshot({path:`.verification/browser/two-chart-${width}.png`});
 for(const name of ['RSI','ADX / DI','MACD']){await chart.getByRole('button',{name,exact:true}).click();assert.equal(await chart.getByRole('button',{name,exact:true}).getAttribute('aria-pressed'),'true');}
 await chart.getByRole('button',{name:'15 min',exact:true}).click();assert.equal(await select.inputValue(),'');
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);results.push({width,status:'PASS',historyMarkers:true,momentumTabs:true,timeframeReset:true});await context.close();
}await writeFile('.verification/browser/two-chart-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}
