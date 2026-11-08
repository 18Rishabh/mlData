import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/chart-alerts-browser');await mkdir(out,{recursive:true});
const fixture=JSON.parse(await readFile(path.join(root,'.verification/chart-ui-fixture.json'),'utf8'));
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5194,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();
  const errors=[],mutations=[],external=[];let failure=false;
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const r=route.request(),u=new URL(r.url());if(u.hostname!=='127.0.0.1'){external.push(u.hostname);return route.abort();}
   if(!u.pathname.startsWith('/api/'))return route.continue();
   if(r.method()!=='GET'){mutations.push(u.pathname);return route.abort();}
   let body=u.pathname.includes('/dashboard/')?dashboard:u.pathname.endsWith('/overview')?[]:null;
   if(u.pathname.includes('/chart-bot/data/'))body=failure?null:fixture[u.searchParams.get('minutes')];
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Chart evidence unavailable'})});
  });
  await page.goto('http://127.0.0.1:5194/?view=charts&symbol=NIFTY&tf=5&layout=levels&zoom=near');
  await page.getByRole('heading',{name:'Chart alerts',exact:true}).waitFor();
  await page.getByRole('heading',{name:'NIFTY / 5m',exact:true}).waitFor();
  await page.getByText('SESSION REVIEW / NOT LIVE',{exact:true}).waitFor();
  const windowSize=()=>page.getByLabel('Visible candle window').innerText().then(t=>Number(t.match(/\d+/)?.[0]));
  await page.waitForFunction(()=>document.querySelector('[aria-label="Visible candle window"]')?.textContent.includes('Approx.'));
  const initial=await windowSize();await page.getByRole('button',{name:'Zoom in +',exact:true}).click();
  await page.waitForFunction(n=>Number(document.querySelector('[aria-label="Visible candle window"]').textContent.match(/\d+/)[0])<n,initial);
  const zoomed=await windowSize();await page.getByRole('button',{name:/^Zoom out/}).click();
  await page.waitForFunction(n=>Number(document.querySelector('[aria-label="Visible candle window"]').textContent.match(/\d+/)[0])>n,zoomed);
  for(const name of ['Clean','Full + DEMA','Levels']){const button=page.getByRole('button',{name,exact:true});await button.click();assert.equal(await button.getAttribute('aria-pressed'),'true');}
  await page.getByRole('button',{name:'Full screen',exact:true}).click();await page.locator('.alertChartExpanded').waitFor();
  await page.keyboard.press('Escape');assert.equal(await page.locator('.alertChartExpanded').count(),0);
  await page.getByRole('button',{name:'Full chart range',exact:true}).click();
  await page.getByRole('button',{name:'Reset chart',exact:true}).click();
  await page.locator('#chart-explanation').scrollIntoViewIfNeeded();assert.match(await page.locator('#chart-explanation').innerText(),/not a live entry/);
  await page.locator('#chart-explanation').screenshot({path:path.join(out,`explanation-${width}.png`)});
  await page.getByLabel('Chart timeframe',{exact:true}).selectOption('15');await page.getByRole('heading',{name:'NIFTY / 15m',exact:true}).waitFor();
  await page.locator('#chart-display').screenshot({path:path.join(out,`chart-${width}.png`)});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  failure=true;await page.getByRole('button',{name:'Refresh chart data',exact:true}).click();await page.getByRole('alert').filter({hasText:'Chart evidence unavailable'}).waitFor();assert.equal(await page.locator('#chart-display').count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(external,[]);
  results.push({width,zoomChangesRange:true,layouts:true,fullscreenEscape:true,timeframe:true,explanation:true,errorClearsChart:true,noOverflow:true});
  console.log(`Chart alerts PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}finally{await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('Chart alerts browser cleanup complete');}
