// Exercise all page guides and responsive hierarchy with intercepted, offline APIs.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
const output=path.join(root,'.verification/workspace-browser');await mkdir(output,{recursive:true});
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const pages={overview:'Market overview',options:'Options workspace',news:'News & market events',decision:'Market context',history:'Session history',alerts:'Alert centre',learn:'Learn the essentials',paper:'Research lab'};
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5187,strictPort:true}});
await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700});
  const page=await context.newPage(),errors=[],external=[],mutations=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);return route.abort();}
   if(!url.pathname.startsWith('/api/'))return route.continue();
   if(request.method()!=='GET')mutations.push(url.pathname);
   let body=url.pathname.includes('/dashboard/')?dashboard:url.pathname.endsWith('/overview')?[]:url.pathname.endsWith('/context')?{provider:'mock'}:url.pathname.includes('reference-levels')?{items:[]}:null;
   if(url.pathname.endsWith('/notifications'))body={enabled:true,items:[],monitoring:{},errors:{},telegram_enabled:false};
   if(url.pathname.endsWith('/news'))body={items:[],sources:[],market_focus:[],checked_at:'2026-11-04T10:00:00Z'};
   if(url.pathname.endsWith('/news-notifications'))body={enabled:false,running:false,items:[],catalysts:[],counts:{}};
   if(url.pathname.endsWith('/market-context'))body={enabled:false};
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline UI test'})});
  });
  for(const [key,title] of Object.entries(pages)){
   await page.goto(`http://127.0.0.1:5187/?view=${key}`);
   await page.getByRole('heading',{level:1,name:title,exact:true}).waitFor();
   const guide=page.getByRole('navigation',{name:'Page reading order'});
   await guide.waitFor();
   if(key==='paper'){
    await page.getByLabel('Report file').setInputFiles(path.join(root,'research/paper/index-study.synthetic.report.json'));
    await page.getByRole('heading',{name:'NIFTY / historical setup outcomes'}).waitFor();
    assert.equal(await page.locator('.studyComparison').isVisible(),width>700);
    assert.equal(await page.locator('.paperTrades.mobileOnly').isVisible(),width<=700);
    const importY=await page.locator('#paper-import').evaluate(el=>el.getBoundingClientRect().top);
    const planY=await page.locator('#paper-plans').evaluate(el=>el.getBoundingClientRect().top);
    assert.ok(importY<planY,'Import before prospective plans');
   }
   if(key==='alerts'){
    const first=await page.locator('#alerts-records').evaluate(el=>el.getBoundingClientRect().top);
    const next=await page.locator('#alerts-monitoring').evaluate(el=>el.getBoundingClientRect().top);
    assert.ok(first<next,'Recorded changes before monitoring settings');
   }
   if(['paper','alerts','news','learn'].includes(key))assert.equal(await page.locator('.workspaceHeading .symbolBadge').count(),0,'Do not imply these pages are filtered by selected index');
   const links=guide.locator('a');
   for(let i=0;i<await links.count();i++){
    const link=links.nth(i),id=(await link.getAttribute('href')).slice(1);
    assert.equal(await page.locator(`[id="${id}"]`).count(),1,`${key}: unique target ${id}`);
    await link.click();
    assert.equal(await page.evaluate(()=>document.activeElement?.id),id,`${key}: target focused`);
    if(key==='news'&&id==='news-context')assert.equal(await page.locator('#news-context').getAttribute('open'),'');
   }
   await page.evaluate(()=>scrollTo(0,0));
   const size=await page.evaluate(()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth}));
   assert.ok(size.scrollWidth<=size.width+1,`${key}: overflow ${JSON.stringify(size)}`);
   await page.screenshot({path:path.join(output,`${key}-${width}.png`),fullPage:false});
   results.push({page:key,width,guideLinks:'PASS',overflow:false});
  }
  // Reading guidance can be hidden without hiding the heading or data context.
  await page.getByRole('button',{name:'Guided view on',exact:true}).click();
  assert.equal(await page.getByRole('navigation',{name:'Page reading order'}).count(),0);
  await page.getByRole('heading',{level:1,name:'Research lab',exact:true}).waitFor();
  await page.getByRole('button',{name:'Guided view off',exact:true}).click();
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(external,[]);
  await context.close();
 }
 await writeFile(path.join(output,'results.json'),JSON.stringify(results,null,2));
 console.log(`Workspace browser checks passed: ${results.length} page/width combinations`);
}finally{await browser?.close();await server.close();}
