import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
const results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700});
 const page=await context.newPage();const errors=[];let paused=false;page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{
  assert.equal(route.request().method(),'GET');const url=new URL(route.request().url());let body;
  if(url.pathname.includes('/dashboard/')){
   body=structuredClone(fixture);body.provider='dhan';body.quality.usable_for_analysis=!paused;body.quality.quote_source_at=body.quality.chain_received_at=new Date().toISOString();
  }else if(url.pathname.endsWith('/overview'))body=[];else if(url.pathname.endsWith('/context'))body={provider:'mock'};else if(url.pathname.includes('reference-levels'))body={items:[]};
  await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline test'})});
 });
 await page.goto('http://127.0.0.1:5174');const review=page.getByRole('region',{name:'Crossover assessment'}).first();
 await review.waitFor();assert.match(await review.innerText(),/What to wait for/);assert.match(await review.innerText(),/EMA200.*201 completed bars/);
 assert.match(await review.innerText(),/Invalidation references/);
 await review.scrollIntoViewIfNeeded();await review.screenshot({path:'.verification/browser/crossover-'+width+'.png'});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await page.getByText('Chart settings & indicators',{exact:true}).click();
 await page.getByRole('checkbox',{name:'EMA200 (pink trend filter)',exact:true}).check();
 await page.getByRole('checkbox',{name:'SMA50 (EMA20/SMA50 comparison)',exact:true}).check();
 paused=true;await page.waitForFunction(()=>!document.querySelector('.crossoverReview'),{},{timeout:15000});
 assert.deepEqual(errors,[]);results.push({width,status:'PASS',missingEvidence:true,staleSuppression:true});await context.close();
}await writeFile('.verification/browser/crossover-results.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}
