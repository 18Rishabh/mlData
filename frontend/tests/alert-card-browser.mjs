import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
import {levelAlert} from './alert-card.fixture.mjs';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url)),output=path.join(root,'.verification/alert-card-browser');
await mkdir(output,{recursive:true});
const legacy={id:'legacy-example',symbol:'NIFTY',kind:'INDICATOR UP',observed_at:levelAlert.observed_at,message:'Legacy observation without structured events. Full context is retained.',delivery:'dashboard'};
const pattern={id:'pattern-example',symbol:'NIFTY',kind:'PATTERN WATCH',observed_at:levelAlert.observed_at,message:'A named pattern was observed.',pattern:{title:'Pattern fixture',minutes:15,stage:'ALIGNMENT',message:'A named pattern was observed.',evidence:['Recorded evidence'],next_check:'Wait for the next close.',invalidation:'An opposite cross removes the alignment.',cautions:['Experimental; no validated win rate.']}};
const unsafe={...structuredClone(levelAlert),id:'missing-example',symbol:'BANKNIFTY',buying_watch:null,level_watch:{events:[{minutes:5,name:'<script>example</script>',state:'NEW STATE',price:null},{minutes:5,name:'Zero fixture',state:'CLOSED BELOW',price:0}]}};
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5189,strictPort:true}});
await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700});
  const page=await context.newPage(),errors=[],mutations=[],external=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);return route.abort();}
   if(!url.pathname.startsWith('/api/'))return route.continue();
   if(request.method()!=='GET')mutations.push(url.pathname);
   const body=url.pathname.endsWith('/notifications')?{enabled:false,items:[levelAlert,legacy,unsafe,pattern],errors:{}}:null;
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline UI test'})});
  });
  await page.goto('http://127.0.0.1:5189/?view=alerts');
  const card=page.locator('.structuredAlert').filter({has:page.locator('.alertIdentity>strong',{hasText:'SENSEX'})});
  try{await card.waitFor({timeout:10000});}catch(error){await page.screenshot({path:path.join(output,'failure.png'),fullPage:true});throw error;}
  assert.equal(await card.locator('.observationFrame').count(),2);
  assert.equal(await card.locator('.observationTable tbody tr').count(),5);
  await card.getByText('Price closed above 3 references.',{exact:true}).waitFor();
  await card.getByText('Moves below 2 references did not hold.',{exact:true}).waitFor();
  assert.equal(await card.locator('.observationBadge').filter({hasText:/^Returned above$/}).count(),2);
  await card.getByText('77,263.98',{exact:true}).waitFor();
  const details=card.getByText('What does this mean?',{exact:true}).last();
  await details.focus();await page.keyboard.press('Enter');
  assert.equal(await details.evaluate(el=>el.parentElement.open),true);
  await card.getByText('Why this status?',{exact:true}).click();
  await card.getByText('5m close and DEMA10/20/50 are mixed; no directional combination.',{exact:true}).waitFor();
  await card.getByText('Original message & context',{exact:true}).click();
  await card.getByText(levelAlert.message,{exact:true}).waitFor();
  await card.getByText('Original message & context',{exact:true}).click();
  await card.scrollIntoViewIfNeeded();
  await card.screenshot({path:path.join(output,`${width}.png`),style:'.workspaceNav { visibility: hidden !important; }'});
  const tables=await card.locator('.observationTable').evaluateAll(elements=>elements.map(el=>({width:el.clientWidth,scroll:el.scrollWidth})));
  const size=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(size.scroll<=size.width+1,'No page overflow');
  assert.ok(tables.every(t=>t.scroll<=t.width+1),`No horizontal table scroll: ${JSON.stringify(tables)}`);
  const missing=page.locator('.structuredAlert').filter({has:page.locator('.alertIdentity>strong',{hasText:'BANKNIFTY'})});
  await missing.locator('.missingObservation').getByText('Unavailable',{exact:true}).waitFor();
  await missing.getByText('0.00',{exact:true}).waitFor();
  assert.equal(await missing.locator('script').count(),0);
  await page.getByText('Experimental; no validated win rate.',{exact:true}).waitFor();
  await page.getByText('An opposite cross removes the alignment.',{exact:true}).waitFor();
  await page.getByRole('combobox',{name:'Index',exact:true}).selectOption('SENSEX');
  assert.equal(await page.locator('.structuredAlert').count(),1);
  await card.getByRole('button',{name:'Mark read',exact:true}).click();
  assert.equal(await card.getByRole('button',{name:'Read',exact:true}).isDisabled(),true);
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(external,[]);
  results.push({width,status:'PASS',frames:2,observations:5,tableOverflow:false,originalPreserved:true,filterAndReadPassed:true});
  await context.close();
 }
 await writeFile(path.join(output,'results.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
}finally{await browser?.close();await server.close();}
