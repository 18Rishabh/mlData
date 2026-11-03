import assert from 'node:assert/strict';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
try {for(const width of [1366,390,320]) {
 const page=await browser.newPage({viewport:{width,height:844}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{assert.equal(route.request().method(),'GET');const path=new URL(route.request().url()).pathname;let body;
 if(path.endsWith('/auth/status'))body={auto_renew_enabled:true,renewal_owner:true,renewal_history:[{at:'2026-09-25T01:00:00Z',outcome:'http_error',http_status:400,broker_code:'DH-906'}]};
 else if(path.endsWith('/notifications'))body={enabled:true,items:[],errors:{}};
 else if(path.endsWith('/overview'))body=[];
 else if(path.endsWith('/context'))body={provider:'mock'};
 await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline synthetic test'})});});
 await page.goto('http://127.0.0.1:5174');await page.getByRole('button',{name:/^Alerts/}).click();
 await page.getByText('Saved renewal history',{exact:true}).click();await page.getByText(/http_error \/ HTTP 400 \/ DH-906/).waitFor();
 assert.match(await page.locator('body').innerText(),/may concern an older token/);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 console.log('Renewal history UI PASS',width);await page.close();
}}finally{await browser.close();}
