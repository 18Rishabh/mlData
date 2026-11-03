// Synthetic, intercepted data only. Never contacts a broker or Telegram.
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
fixture.research.market_view=JSON.parse(await readFile('.verification/signal-quality-view.json','utf8'));
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
const results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700});
 const page=await context.newPage();const errors=[];let mode='ready';page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{
  assert.equal(route.request().method(),'GET');const url=new URL(route.request().url());let body;
  if(url.pathname.includes('/dashboard/')){
   body=structuredClone(fixture);body.provider='dhan';body.quality.usable_for_analysis=mode!=='stale';
   body.quality.quote_source_at=body.quality.chain_received_at=new Date().toISOString();
   body.research.market_view.as_of=new Date(Date.now()-(mode==='old'?120000:mode==='future'?-60000:1000)).toISOString();
  }else if(url.pathname.endsWith('/notifications'))body={enabled:true,items:[{id:'synthetic-view',kind:'MARKET VIEW',symbol:'NIFTY',message:'Synthetic view change',observed_at:fixture.research.market_view.as_of,created_at:fixture.research.market_view.as_of,market_view:fixture.research.market_view}],errors:{}};
  else if(url.pathname.endsWith('/overview'))body=[];else if(url.pathname.endsWith('/context'))body={provider:'mock'};else if(url.pathname.includes('reference-levels'))body={items:[]};
  await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline test'})});
 });
 await page.goto('http://127.0.0.1:5174');const panel=page.getByRole('region',{name:'Broader market assessment'});
 await panel.getByText('What to watch next',{exact:true}).waitFor();
 assert.equal(await panel.getByRole('meter').count(),3);
 assert.match(await panel.getByLabel('Signal quality').innerText(),/CAUTION - extended or limited room/);
 assert.match(await panel.getByLabel('Signal quality').innerText(),/No currently confirmed/);
 assert.match(await panel.innerText(),/not a success probability/);
 assert.match(await panel.innerText(),/WAIT \/ RETEST/);
 await panel.scrollIntoViewIfNeeded();await page.screenshot({path:'.verification/browser/signal-quality-compact-'+width+'.png'});
 await panel.getByText('How much does each input support it?',{exact:true}).click();
 assert.match(await panel.innerText(),/60m trend/);assert.match(await panel.innerText(),/0 score points/);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await panel.scrollIntoViewIfNeeded();await panel.screenshot({path:'.verification/browser/signal-quality-'+width+'.png'});
 await page.getByRole('button',{name:/^Alerts/}).click();
 await page.getByText(/At alert time:/).click();
 await page.getByText('Historical assessment, not the current market view.',{exact:true}).waitFor();
 await page.getByLabel('Condition',{exact:true}).selectOption('MARKET VIEW');
 for(const staleMode of ['stale','old','future']){
  mode=staleMode;await page.reload();await panel.getByText('Broader market view paused',{exact:true}).waitFor();
  assert.equal(await panel.getByRole('meter').count(),0);
 }
 assert.deepEqual(errors,[]);results.push({width,status:'PASS',scores:true,details:true,staleAndFutureSuppression:true});await context.close();
}await writeFile('.verification/browser/signal-quality-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}
