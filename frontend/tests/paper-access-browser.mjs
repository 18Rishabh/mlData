import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/paper-access-browser');await mkdir(out,{recursive:true});
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5196,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],mutations=[],extra=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const r=route.request(),u=new URL(r.url());if(u.hostname!=='127.0.0.1')return route.abort();if(!u.pathname.startsWith('/api/'))return route.continue();
   if(r.method()!=='GET'){mutations.push(u.pathname);return route.abort();}
   if(u.pathname.includes('/equities/')&&!u.pathname.endsWith('/paper')&&!u.pathname.endsWith('/qualification'))extra.push(u.pathname);
   let body=u.pathname.includes('/dashboard/')?dashboard:u.pathname.endsWith('/overview')?[]:null;
   if(u.pathname.endsWith('/equities/paper'))body={paper_only:true,worker_running:true,account:null,assumptions:['Synthetic sampled-fill assumptions'],live_order_execution:false};
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline fixture'})});
  });
  await page.goto('http://127.0.0.1:5196/?view=overview');
  await page.getByRole('navigation',{name:'Quick access',exact:true}).getByRole('button',{name:/Server paper trading/}).click();
  await page.getByRole('heading',{name:'Server paper trading',level:1}).waitFor();await page.getByText('No paper run configured.',{exact:false}).waitFor();
  assert.equal(await page.locator('#stocks-paper > details').getAttribute('open'),'');assert.equal(await page.locator('#stocks-discovery,#stocks-backtest').count(),0);
  await page.locator('.readingSteps a[href="#paper-session-config"]').click();assert.equal(await page.locator('#paper-session-config').getAttribute('open'),'');
  assert.equal(await page.getByRole('button',{name:'Start paper session',exact:true}).isDisabled(),true);
  assert.equal(await page.getByRole('checkbox').nth(0).isChecked(),false);assert.equal(await page.getByRole('checkbox').nth(1).isChecked(),false);
  await page.getByRole('textbox',{name:'NSE symbols (maximum 10)',exact:true}).fill('TCS,INFY');
  assert.equal(await page.getByRole('button',{name:'Start paper session',exact:true}).isDisabled(),true);
  await page.locator('#paper-intro').screenshot({path:path.join(out,`intro-${width}.png`)});await page.locator('#stocks-paper').screenshot({path:path.join(out,`monitor-${width}.png`)});
  const paperTab=page.getByRole('navigation',{name:'Workspace',exact:true}).getByRole('button',{name:'Paper',exact:true});assert.ok(await paperTab.isVisible());await paperTab.click();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.goto('http://127.0.0.1:5196/?view=server-paper');await page.getByRole('heading',{name:'Server paper trading',level:1}).waitFor();await page.getByText('No paper run configured.',{exact:false}).waitFor();
  assert.equal(await page.locator('#stocks-paper > details').getAttribute('open'),'');
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(extra,[]);
  results.push({width,directLink:true,quickAccess:true,primaryPaperTab:true,paperSectionOpen:true,noResearchFetch:true,confirmationPreserved:true,noAutoStart:true,noOverflow:true});console.log(`Paper access PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}finally{await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('Paper access browser cleanup complete');}
