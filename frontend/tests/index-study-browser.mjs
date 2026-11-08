// Isolated local UI check. All API requests are intercepted; no broker is contacted.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {createServer} from 'vite';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
const output=path.join(root,'.verification/index-study-browser');
await mkdir(output,{recursive:true});
const report=JSON.parse(await readFile(path.join(root,'research/paper/index-study.synthetic.report.json'),'utf8'));
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5186,strictPort:true}});
await server.listen();
let browser;
try{
 browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700});
  const page=await context.newPage(),errors=[],mutations=[],external=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);await route.abort();return;}
   if(url.pathname.startsWith('/api/')){
    if(request.method()!=='GET')mutations.push(url.pathname);
    await route.fulfill({status:503,contentType:'application/json',body:'{"detail":"Offline UI test"}'});return;
   }
   await route.continue();
  });
  await page.goto('http://127.0.0.1:5186/');
  if(width<700){await page.getByRole('button',{name:'More',exact:true}).click();await page.getByRole('button',{name:'Paper Trading Review offline paper experiment reports.'}).click();}
  else await page.getByRole('button',{name:'Paper Trading',exact:true}).click();
  const input=page.getByLabel('Report file');
  await input.setInputFiles(path.join(root,'research/paper/index-study.synthetic.report.json'));
  await page.getByRole('heading',{name:'NIFTY / historical setup outcomes'}).waitFor();
  await page.getByText('SYNTHETIC TEST DATA - not market performance',{exact:true}).waitFor();
  const details=page.getByText('How this study works',{exact:true});
  await details.focus();await page.keyboard.press('Enter');
  assert.equal(await details.evaluate(el=>el.parentElement.open),true);
  await page.getByText('Session observations (1)',{exact:true}).click();
  await page.getByText('2026-11-04 / Signal observed',{exact:true}).waitFor();
  assert.ok(await page.getByText('0 pts',{exact:true}).count()>0);
  let size=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(size.scroll<=size.width+1,`Overflow at ${width}`);
  await page.screenshot({path:path.join(output,`${width}.png`),fullPage:true});
  const missing=structuredClone(report);
  missing.summary['5']={coverage:{missing_bars:1},measured:0,median_directional_points:null,median_favourable_points:null,median_adverse_points:null};
  missing.sessions[0].horizons['5']={status:'missing_bars',directional_points:null,favourable_points:null,adverse_points:null};
  missing.source.name='<script>untrusted dataset label</script>';
  await input.setInputFiles({name:'missing.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(missing))});
  await page.locator('.studyComparison:visible,.paperTrades:visible').getByText('Unavailable',{exact:true}).first().waitFor();
  await page.getByText('How this study works',{exact:true}).click();
  await page.getByText(/untrusted dataset label/).waitFor();
  assert.equal(await page.locator('.paperReport script').count(),0);
  await input.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from('{"mode":"INDEX_STUDY"}')});
  await page.getByRole('alert').filter({hasText:'Invalid index study report'}).waitFor();
  assert.equal(await page.getByRole('heading',{name:'NIFTY / historical setup outcomes'}).count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(mutations,[]);assert.deepEqual(external,[]);
  results.push({width,status:'PASS',overflow:false,keyboardDetails:true,missingDistinctFromZero:true,invalidImportRejected:true});
  await context.close();
 }
 await writeFile(path.join(output,'results.json'),JSON.stringify(results,null,2));
 console.log(JSON.stringify(results));
}finally{await browser?.close();await server.close();}
