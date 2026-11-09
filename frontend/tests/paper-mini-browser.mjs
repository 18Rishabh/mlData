import assert from 'node:assert/strict';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/paper-mini-browser');await mkdir(out,{recursive:true});
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5197,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],mutations=[],requests=[];let empty=false,failure=false,stale=false,missingMarks=false;
  const now=Date.now(),points=Array.from({length:160},(_,i)=>({at:new Date(now-(160-i)*15000).toISOString(),equity:i%20===0?null:100000+i*2,pnl:i%20===0?null:i*2}));
  const account={account_id:'synthetic-run',config:{session_date:'2026-11-06',capital:100000,fee_bps:10,slippage_bps:5},checked_at:new Date(now).toISOString(),mode:'RUNNING',cash:90000,equity:100320,daily_pnl:320,realized_pnl:0,positions:[{symbol:'TCS',quantity:2,entry:3000,mark:null,stop:2950,target:3100,opened_at:new Date(now).toISOString()}],pending:[],closed:[],events:[{kind:'PAPER_ENTRY',symbol:'TCS',at:new Date(now).toISOString(),message:'SYNTHETIC assumed entry <unsafe>'}],data_status:'Synthetic test only'};
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',route=>{
   const r=route.request(),u=new URL(r.url());
   if(u.hostname==='telegram.org')return route.fulfill({contentType:'text/javascript',body:"window.sdkCalls=[];window.Telegram={WebApp:{initData:'synthetic-only',ready:()=>sdkCalls.push('ready'),expand:()=>sdkCalls.push('expand'),isVersionAtLeast:()=>true,disableVerticalSwipes:()=>sdkCalls.push('swipes'),close:()=>sdkCalls.push('close')}};"});
   if(u.hostname!=='127.0.0.1')return route.abort();if(!u.pathname.startsWith('/api/'))return route.continue();requests.push(u.pathname);
   if(r.method()!=='GET'){mutations.push(u.pathname);return route.abort();}
   let body=null;
   if(u.pathname.endsWith('/equities/paper')&&!failure)body={paper_only:true,worker_running:true,account:empty?null:{...account,checked_at:new Date(stale?now-600000:now).toISOString()}};
   if(u.pathname.endsWith('/paper-bot/series'))body={account_id:'synthetic-run',points:missingMarks?points.map(p=>({...p,equity:null,pnl:null})):points,kind:'RECORDED_PAPER_MARKS'};
   if(u.pathname.includes('/chart-bot/data/'))body=null;
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Unavailable in offline test'})});
  });
  await page.goto('http://127.0.0.1:5197/?telegram=paper');await page.getByRole('heading',{name:'Virtual account summary',exact:true}).waitFor();
  assert.equal(await page.locator('.workspaceNav,.appHeader').count(),0);await page.getByRole('button',{name:'Return to chat',exact:true}).waitFor();assert.deepEqual(await page.evaluate(()=>sdkCalls),['ready','expand','swipes']);
  await page.getByRole('button',{name:'Positions',exact:true}).click();assert.match(await page.locator('main').innerText(),/mark Unavailable/);
  await page.getByRole('button',{name:'Journal',exact:true}).click();assert.match(await page.locator('main').innerText(),/SYNTHETIC assumed entry <unsafe>/);assert.equal(await page.locator('unsafe').count(),0);
  await page.getByRole('button',{name:'Charts',exact:true}).click();await page.getByRole('img',{name:'Recorded paper equity chart'}).waitFor();
  const range=await page.getByLabel('Paper curve range',{exact:true}).innerText();await page.getByRole('button',{name:'Zoom equity in',exact:true}).click();assert.notEqual(await page.getByLabel('Paper curve range',{exact:true}).innerText(),range);
  await page.getByRole('button',{name:'Earlier',exact:true}).click();await page.getByRole('button',{name:'All observations',exact:true}).click();
  assert.ok(await page.locator('.paperCurve svg path').count()>1,'Null marks must break the curve');await page.getByLabel('Inspect paper observation',{exact:true}).selectOption(points[20].at);assert.match(await page.getByLabel('Paper selected observation',{exact:true}).innerText(),/equity Unavailable/);
  for(let i=0;i<3;i++)await page.getByRole('button',{name:'Larger paper text',exact:true}).click();assert.equal(await page.getByLabel('Paper text size',{exact:true}).innerText(),'22px');
  await page.locator('.paperCurve').screenshot({path:path.join(out,`equity-${width}.png`)});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  missingMarks=true;await page.getByRole('button',{name:'Refresh paper data',exact:true}).click();await page.getByText('Recorded equity is unavailable in this window.',{exact:false}).waitFor();assert.equal(await page.getByRole('img',{name:'Recorded paper equity chart'}).count(),0);
  await page.getByRole('button',{name:'Summary',exact:true}).click();stale=true;await page.getByRole('button',{name:'Refresh paper data',exact:true}).click();await page.getByText('STALE / missing current observation',{exact:false}).waitFor();
  empty=true;await page.getByRole('button',{name:'Refresh paper data',exact:true}).click();await page.getByRole('heading',{name:'No virtual session configured',exact:true}).waitFor();assert.equal(await page.getByRole('button',{name:/Start paper|Pause paper|Request exit/}).count(),0);
  failure=true;await page.getByRole('button',{name:'Refresh paper data',exact:true}).click();await page.getByRole('alert').waitFor();assert.equal(await page.getByRole('heading',{name:'No virtual session configured',exact:true}).count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.ok(requests.every(p=>p.endsWith('/equities/paper')||p.endsWith('/paper-bot/series')));
  results.push({width,readOnly:true,sdkShell:true,tabs:true,nullMarksPreserved:true,gapCurve:true,zoomRange:true,largeTextNoOverflow:true,staleLabel:true,noAccount:true,errorClearsStatus:true,mutations:0});console.log(`Paper Mini App PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}finally{await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('Paper Mini App browser cleanup complete');}
