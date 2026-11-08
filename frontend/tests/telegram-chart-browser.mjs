// Mini App shell and real chart interactions; Telegram SDK transport is stubbed.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/telegram-chart-browser');await mkdir(out,{recursive:true});
const fixture=JSON.parse(await readFile(path.join(root,'.verification/chart-ui-fixture.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5195,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],mutations=[],external=[],apiRequests=[];let failure=false,sdkFailure=false;
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const r=route.request(),u=new URL(r.url());
   if(u.hostname==='telegram.org'&&u.pathname==='/js/telegram-web-app.js')return sdkFailure?route.abort():route.fulfill({contentType:'text/javascript',body:"window.sdkCalls=[];window.Telegram={WebApp:{initData:'synthetic-test-only',ready:()=>sdkCalls.push('ready'),expand:()=>sdkCalls.push('expand'),isVersionAtLeast:()=>true,disableVerticalSwipes:()=>sdkCalls.push('swipes'),close:()=>sdkCalls.push('close')}};"});
   if(u.hostname!=='127.0.0.1'){external.push(u.hostname);return route.abort();}
   if(!u.pathname.startsWith('/api/'))return route.continue();apiRequests.push(u.pathname);
   if(r.method()!=='GET'){mutations.push(u.pathname);return route.abort();}
   const body=u.pathname.includes('/chart-bot/data/')&&!failure?{...fixture[u.searchParams.get('minutes')],symbol:u.pathname.split('/').at(-1)}:null;
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Chart evidence unavailable'})});
  });
  await page.goto('http://127.0.0.1:5195/?view=charts&telegram=1&symbol=NIFTY&tf=5&layout=full&zoom=near');
  await page.getByRole('heading',{name:'Interactive chart',exact:true}).waitFor();await page.getByRole('heading',{name:'NIFTY / 5m',exact:true}).waitFor();
  assert.equal(await page.locator('.workspaceNav,.appHeader,.notificationPane').count(),0);
  await page.getByRole('button',{name:'Return to chat',exact:true}).waitFor();assert.deepEqual(await page.evaluate(()=>sdkCalls),['ready','expand','swipes']);
  const slots=()=>page.getByLabel('Visible candle window').innerText().then(t=>Number(t.match(/\d+/)?.[0]));
  await page.waitForFunction(()=>document.querySelector('[aria-label="Visible candle window"]')?.textContent.includes('Approx.'));
  const originalSummary=await page.getByLabel('Visible candle summary').innerText(),initial=await slots();
  await page.getByRole('button',{name:'Zoom in +',exact:true}).click();await page.waitForFunction(n=>Number(document.querySelector('[aria-label="Visible candle window"]').textContent.match(/\d+/)[0])<n,initial);
  assert.notEqual(await page.getByLabel('Visible candle summary').innerText(),originalSummary);
  const zoomed=await slots();await page.getByRole('button',{name:'Larger chart text',exact:true}).click();await page.getByLabel('Chart text size',{exact:true}).filter({hasText:'18px'}).waitFor();
  assert.ok(Math.abs(await slots()-zoomed)<3,'Text resize must preserve zoom');
  assert.equal(await page.locator('#chart-controls > p').first().evaluate(e=>getComputedStyle(e).fontSize),'18px');
  await page.getByLabel('Inspect candle',{exact:true}).selectOption('0');assert.match(await page.getByLabel('Selected candle values',{exact:true}).innerText(),/09:15/);
  const firstReading=await page.getByLabel('Selected candle values',{exact:true}).innerText();
  await page.getByRole('button',{name:'Reset chart',exact:true}).click();
  await page.locator('.alertChartCanvas').scrollIntoViewIfNeeded();await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  const box=await page.locator('.alertChartCanvas').boundingBox();await page.mouse.click(box.x+box.width*.6,box.y+140);
  await page.waitForFunction(()=>document.querySelector('[aria-label="Inspect candle"]').value!=='0');
  assert.notEqual(await page.getByLabel('Inspect candle',{exact:true}).inputValue(),'0','Pointer selection must change readings');
  for(const name of ['Clean','Levels','Full + DEMA']){const b=page.getByRole('button',{name,exact:true});await b.click();assert.equal(await b.getAttribute('aria-pressed'),'true');}
  await page.getByRole('button',{name:'Full screen',exact:true}).click();await page.locator('.alertChartExpanded').waitFor();await page.keyboard.press('Escape');
  await page.getByLabel('Chart timeframe',{exact:true}).selectOption('15');await page.getByRole('heading',{name:'NIFTY / 15m',exact:true}).waitFor();
  await page.getByLabel('Chart index',{exact:true}).selectOption('BANKNIFTY');await page.getByRole('heading',{name:'BANKNIFTY / 15m',exact:true}).waitFor();
  await page.getByRole('button',{name:'Larger chart text',exact:true}).click();await page.getByRole('button',{name:'Larger chart text',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Larger chart text',exact:true}).isDisabled(),true);
  await page.locator('#chart-display').screenshot({path:path.join(out,`chart-${width}.png`)});await page.locator('#chart-explanation').screenshot({path:path.join(out,`explanation-${width}.png`)});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.getByRole('button',{name:'Return to chat',exact:true}).click();assert.ok((await page.evaluate(()=>sdkCalls)).includes('close'));
  sdkFailure=true;await page.reload();await page.getByText('Telegram window controls are unavailable.',{exact:false}).waitFor();await page.getByRole('heading',{name:'NIFTY / 5m',exact:true}).waitFor();
  failure=true;await page.getByRole('button',{name:'Refresh chart data',exact:true}).click();await page.getByRole('alert').waitFor();assert.equal(await page.locator('#chart-display').count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(external,[]);assert.ok(apiRequests.every(p=>p.includes('/chart-bot/data/')));
  results.push({width,miniShell:true,sdkReadyExpand:true,swipesDisabled:true,zoomTextSync:true,candlePointerSelection:true,textSizePreservesZoom:true,indexTimeframe:true,largeTextNoOverflow:true,sdkFailureFallback:true,apiFailureClearsChart:true,noExtraApi:true});console.log(`Telegram chart PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}finally{await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('Telegram chart browser cleanup complete');}
