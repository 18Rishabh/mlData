import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../../',import.meta.url));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH});
const results=[];
try{for(const width of [1366,390,320]){
 const context=await browser.newContext({viewport:{width,height:844},isMobile:width<700,hasTouch:width<700});
 const page=await context.newPage();const errors=[];const requests=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',async route=>{
  assert.equal(route.request().method(),'GET');const url=new URL(route.request().url());let body;
  if(url.pathname.includes('/dashboard/'))body=dashboard;
  else if(url.pathname.includes('/option-expiries/'))body={expiries:[dashboard.options.expiry]};
  else if(url.pathname.includes('/option-explorer/'))body={options:dashboard.options,metadata_at:new Date().toISOString()};
  else if(url.pathname.includes('/option-chart/')){
   requests.push(url.search);body={symbol:'NIFTY',expiry:url.searchParams.get('expiry'),strike:Number(url.searchParams.get('strike')),side:url.searchParams.get('side'),research:dashboard.research,usable:true};
  }else if(url.pathname.endsWith('/overview'))body=[];
  else if(url.pathname.endsWith('/context'))body={provider:'mock'};
  else if(url.pathname.includes('reference-levels'))body={items:[]};
  await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline test'})});
 });
 await page.goto(process.env.UI_URL||'http://127.0.0.1:5174');
 await page.getByRole('button',{name:'Options',exact:true}).click();
 await page.getByRole('heading',{name:'Exact option-contract chart'}).waitFor();
 await page.getByRole('button',{name:'Load option chart'}).click();
 await page.locator('.optionChart .chartHost canvas').first().waitFor();
 await page.locator('.optionChart').getByLabel('Contract side',{exact:true}).selectOption('pe');
 await page.getByRole('heading',{name:/Price chart .* PE$/}).waitFor();
 assert.match(requests.at(-1),/side=pe/);
 await page.locator('.optionChart').getByText('Chart settings & indicators',{exact:true}).click();
 await page.getByRole('checkbox',{name:'RSI / ADX / DI and MACD panes',exact:true}).check();
 await page.locator('.optionChart .chartCard').scrollIntoViewIfNeeded();
 const dimensions=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
 assert.ok(dimensions.scroll<=dimensions.width+1);
 await page.locator('.optionChart .chartCard').screenshot({path:path.join(root,`.verification/browser/option-${width}.png`)});
 assert.deepEqual(errors,[]);
 results.push({width,status:'PASS',contractSwitch:true,runtimeErrors:0});await context.close();
}await writeFile(path.join(root,'.verification/browser/option-results.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));}finally{await browser.close();}
