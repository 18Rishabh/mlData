// Intercepted synthetic Dhan-shaped data; no broker or NSE calls.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();const errors=[];let stale=false;
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{
  assert.equal(route.request().method(),'GET');const path=new URL(route.request().url()).pathname;assert.ok(!path.includes('nse'));let body;
  if(path.includes('/dashboard/')){body=structuredClone(fixture);body.provider='dhan';body.quality.usable_for_analysis=!stale;body.quality.quote_source_at=body.quality.chain_received_at=new Date().toISOString();for(const r of body.options.rows){r.ce_previous_close=100;r.ce_ltp=110;r.ce_prev_oi=1000;r.ce_oi=1200;r.pe_previous_close=100;r.pe_ltp=90;r.pe_prev_oi=1000;r.pe_oi=1200;}}
  else if(path.endsWith('/overview'))body=[];else if(path.endsWith('/context'))body={provider:'mock'};else if(path.includes('reference-levels'))body={items:[]};
  await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline fixture'})});
 });
 await page.goto('http://127.0.0.1:5174');
 if(width<700){await page.getByRole('button',{name:'More',exact:true}).click();assert.equal(await page.getByRole('button',{name:/NSE reports/}).count(),0);await page.getByRole('button',{name:'Close',exact:true}).click();}
 else assert.equal(await page.getByRole('button',{name:'NSE reports',exact:true}).count(),0);
 await page.getByRole('button',{name:'Options',exact:true}).click();const strike=page.getByRole('region',{name:'Understand an option strike'});await strike.waitFor();
 const select=page.getByLabel('Explain strike',{exact:true}),values=await select.locator('option').evaluateAll(nodes=>nodes.map(n=>n.value));await select.selectOption(values[0]);assert.equal(await select.inputValue(),values[0]);
 assert.match(await strike.innerText(),/Often called long build-up/);assert.match(await strike.innerText(),/Often called short build-up/);
 assert.equal(await page.locator('input[type=file]').count(),0);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await strike.scrollIntoViewIfNeeded();await strike.screenshot({path:`.verification/browser/strike-guide-${width}.png`});
 stale=true;await strike.getByText('Live interpretation paused',{exact:true}).first().waitFor({timeout:15000});
 assert.deepEqual(errors,[]);results.push({width,status:'PASS',noNseOrCsv:true,automaticStrikeData:true,staleSuppression:true});await context.close();
}await writeFile('.verification/browser/strike-guide-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}
