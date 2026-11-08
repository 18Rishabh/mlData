// Offline integration: exercise real filters and help navigation; no external writes.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/news-guide-browser');await mkdir(out,{recursive:true});
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5193,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],external=[],mutations=[];let failNews=false;
  const now=new Date().toISOString();
  const row=(id,title,overrides={})=>({id,title,url:'https://example.test/'+id,published_at:now,source:'Test publisher',scope:'India',topics:['India markets'],priority:'High watch',bias:'Mixed / unclear',evidence:'Publisher report',symbols:[],reason:'Synthetic test only',...overrides});
  const news={checked_at:now,refresh_seconds:60,market_focus:[],sources:[{name:'Test feed',status:'ok',item_count:4,last_success_at:now,newest_published_at:now,coverage:'Synthetic test coverage'}],items:[row('risk','SYNTHETIC crude risk headline',{topics:['Crude / energy']}),row('results','SYNTHETIC TCS results headline',{symbols:['TCS'],topics:['Earnings / calls'],event_type:'Earnings / calls'}),row('policy','SYNTHETIC RBI policy headline',{topics:['Policy / regulation'],evidence:'Official release'}),row('cached','SYNTHETIC cached banking headline',{topics:['Banking'],feed_stale:true})]};
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);return route.abort();}
   if(!url.pathname.startsWith('/api/'))return route.continue();
   if(request.method()!=='GET'){mutations.push(url.pathname);return route.abort();}
   let body=url.pathname.includes('/dashboard/')?dashboard:url.pathname.endsWith('/overview')?[]:url.pathname.endsWith('/context')?{provider:'mock'}:null;
   if(url.pathname.endsWith('/news')){if(failNews)return route.fulfill({status:503,contentType:'application/json',body:'{"detail":"Offline test"}'});body=news;}
   if(url.pathname.endsWith('/news-notifications'))body={enabled:false,running:false,items:[],catalysts:[],counts:{},policy:'Synthetic disabled bot'};
   if(url.pathname.endsWith('/market-context'))body={enabled:false};
   await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline test'})});
  });
  await page.goto('http://127.0.0.1:5193/?view=news');
  await page.getByRole('heading',{name:'News & market events',exact:true}).waitFor();await page.locator('.newsList > article').first().waitFor();
  await page.locator('.readingSteps a[href="#news-guide"]').click();assert.equal(await page.evaluate(()=>document.activeElement.id),'news-guide');
  const help=page.locator('#news-guide');assert.equal(await help.getAttribute('open'),'');
  for(const summary of await help.locator('.newsGuideTopic > summary').all())await summary.click();
  assert.match(await help.innerText(),/not a probability/);assert.match(await help.innerText(),/Your page filters do not change its delivery rules/);
  await help.screenshot({path:path.join(out,`news-guide-${width}.png`),style:'.workspaceNav{visibility:hidden}'});
  if(width<700)await page.getByRole('button',{name:'Filters +',exact:true}).click();
  await page.getByLabel('Stock',{exact:true}).selectOption('TCS');await page.getByLabel('Company or keyword',{exact:true}).fill('no match');
  await page.getByLabel('High watch only',{exact:true}).check();await page.getByLabel('Topic',{exact:true}).selectOption('Banking');await page.getByLabel('Coverage',{exact:true}).selectOption('All sources');
  await page.getByText('No matching headlines available.',{exact:false}).waitFor();
  await help.getByRole('button',{name:'Company results',exact:false}).click();
  await page.getByRole('button',{name:'Results / calls',exact:true}).getAttribute('aria-pressed').then(v=>assert.equal(v,'true'));
  assert.equal(await page.locator('.newsList > article').count(),1);assert.match(await page.locator('.newsList > article').innerText(),/TCS results/);
  assert.equal(await page.getByLabel('Company or keyword',{exact:true}).inputValue(),'');assert.equal(await page.getByLabel('Stock',{exact:true}).inputValue(),'All');assert.equal(await page.getByLabel('Coverage',{exact:true}).inputValue(),'India first');assert.equal(await page.getByLabel('Topic',{exact:true}).inputValue(),'All');assert.equal(await page.getByLabel('High watch only',{exact:true}).isChecked(),false);
  await help.getByRole('button',{name:'Official announcements',exact:false}).click();assert.equal(await page.locator('.newsList > article').count(),1);assert.match(await page.locator('.newsList > article').innerText(),/RBI policy/);
  await help.getByRole('button',{name:'Upcoming events & filings',exact:false}).click();await page.getByRole('region',{name:'Free research and calendar sources'}).waitFor();
  await help.getByRole('link',{name:'Check feed health',exact:true}).click();assert.equal(await page.evaluate(()=>document.activeElement.id),'news-feed-health');assert.equal(await page.locator('#news-feed-health > details').getAttribute('open'),'');assert.equal(await page.getByRole('button',{name:'Today',exact:true}).getAttribute('aria-pressed'),'true');
  await help.getByRole('button',{name:'Upcoming events & filings',exact:false}).click();await help.getByRole('link',{name:'Check dated market context',exact:true}).click();assert.equal(await page.locator('#news-context').getAttribute('open'),'');assert.equal(await page.evaluate(()=>document.activeElement.id),'news-context');
  await help.getByRole('link',{name:'Check Telegram status',exact:true}).click();await page.waitForFunction(()=>document.activeElement.id==='news-delivery');assert.equal(await page.locator('#news-delivery > details').getAttribute('open'),'');assert.match(await page.locator('#news-delivery').innerText(),/Disabled/);
  await help.getByRole('button',{name:'Market risks',exact:false}).click();assert.equal(await page.locator('.newsList > article').count(),4);assert.match(await page.locator('.newsList').innerText(),/Cached \/ feed unavailable/);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  failNews=true;await page.reload();await page.getByText('News refresh failed.',{exact:false}).waitFor();
  await page.locator('.readingSteps a[href="#news-guide"]').click();await page.locator('#news-guide .newsGuideTopic').last().locator('summary').click();
  await page.getByRole('link',{name:'Check feed health',exact:true}).click();await page.getByText('Feed health is unavailable until the news source responds.',{exact:true}).waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(mutations,[]);
  results.push({width,filtersReset:true,allFourShortcuts:true,evidenceLinks:true,errorGuide:true,keyboardFocus:true,noOverflow:true,runtimeErrors:0,mutations:0});console.log(`News guide PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}catch(error){console.error(error);throw error;}finally{await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('News guide browser cleanup complete');}
