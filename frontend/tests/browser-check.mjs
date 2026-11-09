import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../../',import.meta.url));
const out=path.join(root,'.verification/browser');await mkdir(out,{recursive:true});
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
const results=[];
try{
 for(const [name,width,height] of [['laptop',1366,900],['mobile',390,844],['small-mobile',320,740]]){
  const context=await browser.newContext({viewport:{width,height},isMobile:width<700,hasTouch:width<700,deviceScaleFactor:1});
  const page=await context.newPage();const errors=[];const mutations=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/api/**',async route=>{
   const request=route.request();const pathname=new URL(request.url()).pathname;
   if(request.method()!=='GET')mutations.push(pathname);
   const body=pathname.includes('/dashboard/')?dashboard:pathname.endsWith('/overview')?[]:pathname.endsWith('/context')?{provider:'mock'}:pathname.includes('reference-levels')?{items:[]}:null;
   await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Offline browser test: endpoint unavailable'})});
  });
  await page.goto(process.env.UI_URL||'http://127.0.0.1:5173/');
  await page.getByRole('heading',{name:'Price chart / NIFTY',exact:true}).waitFor();
  await page.locator('.chartHost canvas').first().waitFor();
  const overflow=()=>page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
  let dimensions=await overflow();assert.ok(dimensions.scroll<=dimensions.width+1,`${name}: overview overflow ${JSON.stringify(dimensions)}`);
  await page.locator('.chartCard').scrollIntoViewIfNeeded();
  await page.locator('.chartCard').screenshot({path:path.join(out,name+'-chart.png')});
  assert.match(await page.locator('.candleInspector').innerText(),/EMA 20/);
  assert.match(await page.locator('.candleEma').innerText(),/25,\d{3}\.\d{2}/);
  await page.getByText('Chart settings & indicators',{exact:true}).click();
  await page.getByRole('checkbox',{name:'EMA20/50',exact:true}).uncheck();
  assert.equal(await page.locator('.candleEma').count(),0);
  await page.getByRole('checkbox',{name:'EMA20/50',exact:true}).check();
  await page.getByRole('checkbox',{name:'EMA30 (green)',exact:true}).uncheck();
  await page.getByRole('checkbox',{name:'EMA30 (green)',exact:true}).check();
  await page.getByRole('checkbox',{name:'RSI / ADX / DI and MACD panes',exact:true}).check();
  await page.locator('.chartCard').screenshot({path:path.join(out,name+'-indicators.png')});
  await page.getByRole('checkbox',{name:'RSI / ADX / DI and MACD panes',exact:true}).uncheck();
  await page.getByText('Chart settings & indicators',{exact:true}).click();
  await page.getByRole('heading',{name:/Indicator signals/}).waitFor();
  if(width>=700){
   const box=await page.locator('.chartCard .chartHost').boundingBox();
   await page.mouse.move(box.x+box.width/2,box.y+box.height/2);
   await page.getByText(/Selected candle/).waitFor();
  }
  if(width<700){
   await page.locator('.chartCard .chartHost').scrollIntoViewIfNeeded();
   const box=await page.locator('.chartCard .chartHost').boundingBox();
   const touch=await context.newCDPSession(page);
   await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:box.x+box.width/2,y:box.y+box.height/2}]});
   await page.waitForTimeout(700);
   await page.getByText(/Selected candle/).waitFor();
   await page.screenshot({path:path.join(out,name+'-touch.png')});
   await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
   await touch.detach();
  }
  await page.getByRole('button',{name:'1 min',exact:true}).click();
  await page.getByText('Latest completed candle',{exact:false}).waitFor();
  if(width<700){await page.getByRole('button',{name:'More',exact:true}).click();await page.getByRole('button',{name:'Paper Trading Review offline paper experiment reports.'}).click();}
  else await page.getByRole('button',{name:'Paper Trading',exact:true}).click();
  const input=page.getByLabel('Report file');
  await input.setInputFiles(path.join(root,'research/paper/strategy.synthetic.report.json'));
  await page.getByText('SYNTHETIC TEST DATA - not market performance',{exact:true}).waitFor();
  const explanation=page.getByText('How to interpret these results',{exact:true});
  await explanation.focus();await page.keyboard.press('Enter');
  assert.equal(await explanation.evaluate(el=>el.parentElement.open),true);
  await page.getByText('Closed trades (1)',{exact:true}).click();
  await page.locator('.paperTrades article').waitFor();
  dimensions=await overflow();assert.ok(dimensions.scroll<=dimensions.width+1,`${name}: report overflow`);
  const cards=await page.locator('.paperTrades').evaluate(el=>getComputedStyle(el).gridTemplateColumns);
  if(width<700)assert.equal(cards.split(' ').length,1);
  await page.screenshot({path:path.join(out,name+'-paper.png'),fullPage:true});
  await input.setInputFiles({name:'broken.json',mimeType:'application/json',buffer:Buffer.from('{')});
  await page.getByText('Invalid JSON report.',{exact:true}).waitFor();
  await input.setInputFiles({name:'large.json',mimeType:'application/json',buffer:Buffer.alloc(2*1024*1024+1,32)});
  await page.getByText('Choose a report smaller than 2 MB.',{exact:true}).waitFor();
  const report=JSON.parse(await readFile(path.join(root,'research/paper/strategy.synthetic.report.json'),'utf8'));
  report.replay.daily_pnl={day:'2026-09-23',baseline_equity:null,equity:'10000',net:null};
  await input.setInputFiles({name:'missing-baseline.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(report))});
  await page.getByText(/Daily P&L unavailable: the required closing baseline/).waitFor();
  assert.deepEqual(errors,[],`${name}: browser runtime errors`);assert.deepEqual(mutations,[],'No mutating API requests');
  results.push({name,width,height,status:'PASS',horizontalOverflow:false,runtimeErrors:errors.length});
  await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
}finally{await browser.close();}
