import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const root=fileURLToPath(new URL('../../',import.meta.url)),out=path.join(root,'.verification/options-guide-browser');await mkdir(out,{recursive:true});
const fixture=JSON.parse(await readFile(path.join(root,'.verification/options-lab-fixtures.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5199,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700}),page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],requests=[],posts=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',route=>{const r=route.request(),u=new URL(r.url());if(u.hostname!=='127.0.0.1')return route.abort();if(!u.pathname.startsWith('/api/'))return route.continue();requests.push(u.pathname);if(u.pathname==='/api/v1/options-lab/quality')return route.fulfill({contentType:'application/json',body:JSON.stringify(fixture.quality)});if(u.pathname==='/api/v1/options-lab'&&r.method()==='GET')return route.fulfill({contentType:'application/json',body:JSON.stringify(fixture.status)});if(u.pathname==='/api/v1/options-lab/simulate'&&r.method()==='POST'){const body=r.postDataJSON();posts.push(body);return route.fulfill({contentType:'application/json',body:JSON.stringify(fixture.reports[body.side+':'+body.scenario])});}return route.abort();});
  await page.goto('http://127.0.0.1:5199/?view=ce-pe-guide');await page.getByRole('heading',{name:'CE/PE lab guide',exact:true}).waitFor();
  assert.deepEqual(requests,[]);assert.equal(await page.getByLabel('Jump to a worked example').locator('option').count(),29);
  assert.equal(await page.locator('.og-article section').count(),13);
  await page.getByRole('button',{name:'First ten minutes',exact:true}).click();await page.waitForFunction(()=>document.activeElement?.id==='2-your-first-ten-minutes');
  if(width<900){await page.locator('.og-mobile-contents summary').click();await page.getByRole('navigation',{name:'Guide chapters'}).getByRole('link',{name:'3. Understand the controls',exact:true}).click();assert.equal(await page.locator('.og-mobile-contents').evaluate(e=>e.open),false);}
  await page.getByLabel('Jump to a worked example').selectOption(await page.getByLabel('Jump to a worked example').locator('option').filter({hasText:/^Example 7 /}).getAttribute('value'));
  await page.waitForFunction(()=>document.activeElement?.id.startsWith('example-7-'));
  for(const n of [20,28]){await page.getByLabel('Jump to a worked example').selectOption(await page.getByLabel('Jump to a worked example').locator('option').filter({hasText:new RegExp(`^Example ${n} `)}).getAttribute('value'));await page.waitForFunction(n=>document.activeElement?.id.startsWith(`example-${n}-`),n);}
  await page.getByRole('searchbox',{name:'Search chapters'}).fill('unlikely-nonexistent-term');await page.getByText('No chapters match that search.').waitFor();assert.equal(await page.locator('.og-article section').count(),0);await page.getByRole('button',{name:'Clear guide search'}).click();assert.equal(await page.locator('.og-article section').count(),13);
  await page.getByRole('searchbox',{name:'Search chapters'}).fill('cooldown');assert.ok(await page.locator('.og-article section').count()<13);await page.getByRole('button',{name:'Data quality',exact:true}).click();await page.waitForFunction(()=>document.activeElement?.id==='9-read-the-data-quality-report');assert.equal(await page.getByRole('searchbox',{name:'Search chapters'}).inputValue(),'');
  for(let i=0;i<3;i++)await page.getByRole('button',{name:'Larger guide text'}).click();assert.equal(await page.getByLabel('Guide text size').innerText(),'22px');assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  const table=page.locator('.og-table').first();if(width<900){assert.ok(await table.evaluate(e=>e.scrollWidth>e.clientWidth));await table.evaluate(e=>e.scrollLeft=100);assert.ok(await table.evaluate(e=>e.scrollLeft>0));}
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download full guide',exact:true}).click();const d=await download,p=path.join(out,`guide-${width}.md`);await d.saveAs(p);const text=await readFile(p,'utf8');assert.ok(text.includes('Example 28'));assert.ok(text.includes('848.10'));
  await page.getByRole('button',{name:'Back to guide top',exact:true}).click();await page.screenshot({path:path.join(out,`guide-${width}.png`)});await page.getByRole('button',{name:'Data quality',exact:true}).click();await page.screenshot({path:path.join(out,`quality-guide-${width}.png`)});
  assert.deepEqual(requests,[]);assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);
  await page.getByRole('link',{name:'Open CE/PE lab',exact:true}).click();await page.getByLabel('Option side',{exact:true}).selectOption('PE');await page.getByRole('checkbox',{name:/I understand that prices/}).check();await page.getByRole('button',{name:'Run simulated scenario',exact:true}).click();await page.getByRole('heading',{name:'CLOSED',exact:true}).waitFor();assert.equal(posts.length,1);
  await page.getByRole('button',{name:'How to use this lab',exact:true}).click();await page.getByRole('heading',{name:'CE/PE lab guide',exact:true}).waitFor();await page.getByRole('button',{name:'Return to your lab',exact:true}).first().click();await page.getByRole('heading',{name:'CLOSED',exact:true}).waitFor();assert.equal(await page.getByLabel('Option side',{exact:true}).inputValue(),'PE');assert.equal(await page.getByRole('checkbox',{name:/I understand that prices/}).isChecked(),true);assert.equal(posts.length,1);assert.deepEqual(errors,[]);
  results.push({width,chapters:13,examples:28,standaloneNoApi:true,mobileContents:true,search:true,exampleJumps:true,tableScroll:true,text22NoOverflow:true,download:true,exercisePreserved:true,runtimeErrors:0});console.log(`Options guide PASS ${width}px`);await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));
}finally{await browser?.close();await server.close();}
