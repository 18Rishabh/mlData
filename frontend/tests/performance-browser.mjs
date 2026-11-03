import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'file:///C:/Users/Rishabh%20Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
const fixture=JSON.parse(await readFile('.verification/browser-dashboard.json','utf8'));
const empty={sample_size:0,positive_share:null,median_directional_return_pct:null,counts:{delivery_time_unknown:8}};
const data={enabled:true,start:'2026-09-25',end:'2026-10-01',sent:8,with_acknowledgement_time:0,reliability:'Not established',decisions:{},items:[{period:'2026-10-01',symbol:'NIFTY',kind:'INDICATOR UP',direction:'UP',alerts:8,version:'unknown',horizons:Object.fromEntries([5,15,30,60].map(h=>[h,empty]))}]};
const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700}),page=await context.newPage(),errors=[],queries=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{assert.equal(route.request().method(),'GET');const url=new URL(route.request().url()),path=url.pathname;let body;
 if(path.includes('/dashboard/'))body=fixture;
 else if(path.endsWith('/notifications'))body={enabled:true,items:[],errors:{}};
 else if(path.endsWith('/alert-performance')){queries.push(url.search);body=data;}
 else if(path.endsWith('/overview'))body=[];
 else if(path.endsWith('/context'))body={provider:'mock'};
 else if(path.includes('reference-levels'))body={items:[]};
 await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline QA'})});});
 await page.goto('http://127.0.0.1:5174');await page.getByRole('button',{name:/Alerts/}).first().click();
 await page.getByRole('button',{name:'Open performance review',exact:true}).click();
 await page.getByText('Reliability: Not established',{exact:true}).waitFor();
 assert.match(await page.locator('.performanceCards').innerText(),/Positive directional move: Unavailable/);
 await page.getByLabel('Group by',{exact:true}).selectOption('week');
 await page.getByText('Reliability: Not established',{exact:true}).waitFor();
 assert.ok(queries.some(q=>q.includes('group=week')));
 await page.getByLabel('Window',{exact:true}).selectOption('1');
 await page.getByText('Reliability: Not established',{exact:true}).waitFor();
 assert.ok(queries.some(q=>q.includes('days=1')));
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 await page.getByRole('heading',{name:'Alert performance review',exact:true}).locator('..').screenshot({path:`.verification/browser/performance-${width}.png`});
 console.log(JSON.stringify({width,result:'PASS',unknownNotZero:true,weekly:true,daily:true}));await context.close();
}}finally{await browser.close();}
