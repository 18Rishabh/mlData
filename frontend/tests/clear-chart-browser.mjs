// Real canvas, touch and preference checks against intercepted synthetic data only.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
const out=path.join(root,'.verification/clear-chart-browser');await mkdir(out,{recursive:true});
const fixture=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const research=fixture.research;
for(const frame of ['1','5','15']){
 const bars=research.chart_bars[frame],time=Date.parse(bars.at(-1).time)/1000;
 const make=value=>bars.map((b,i)=>({time:Date.parse(b.time)/1000,value:typeof value==='function'?value(i):value}));
 research.chart_emas[frame]['20']=make(i=>bars[i].close+(i%2===0?1:-1));
 research.chart_technicals[frame].sma50=make(i=>bars[i].close);
 Object.assign(research.chart_technicals[frame],{rsi:make(frame==='15'?61:56),adx:make(26.08),plus_di:make(38.87),minus_di:make(15.13),macd:make(0),macd_signal:make(1)});
 if(frame==='5')research.chart_technicals[frame].rsi.pop();
 const observed_at=new Date((time+Number(frame)*60)*1000).toISOString();
 research.indicator_signals[frame]={...research.indicator_signals[frame],pattern_history:[{key:'TEST_WATCH',title:'Synthetic indicator watch',stage:'ALIGNMENT',time,observed_at,category:'PATTERN WATCH',direction:'UP',message:'Synthetic supporting checks.',evidence:['Recorded at this candle'],cautions:['Synthetic fixture only'],next_check:'Wait for a later completed close.'}],candle_history:[{key:'TEST_CANDLE',title:'Synthetic <candle> & watch',time,observed_at,category:'CANDLE WATCH',direction:'DOWN',message:'Synthetic candle shape.',evidence:[],cautions:['A pattern alone is insufficient'],next_check:'Wait for range confirmation.'}]};
}
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5189,strictPort:true}});await server.listen();let browser;
try{
 browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const results=[];
 for(const width of (process.env.CHART_WIDTH?[Number(process.env.CHART_WIDTH)]:[1366,390,320])){
  console.log(`Checking chart at ${width}px`);
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700});
  const page=await context.newPage(),errors=[],external=[],mutations=[];let empty=false;page.setDefaultTimeout(12000);
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);return route.abort();}
   if(!url.pathname.startsWith('/api/'))return route.continue();
   if(request.method()!=='GET')mutations.push(url.pathname);
   let body=url.pathname.includes('/dashboard/')?structuredClone(fixture):url.pathname.endsWith('/overview')?[]:url.pathname.endsWith('/context')?{provider:'mock'}:url.pathname.includes('reference-levels')?{items:[]}:null;
   if(body?.research&&empty){body.research.chart_bars={'1':[],'5':[],'15':[]};body.research.chart_emas={};body.research.chart_technicals={};}
   return route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Synthetic offline test'})});
  });
  await page.goto('http://127.0.0.1:5189/');const chart=page.locator('.clearChart').first();
  await chart.locator('canvas').first().waitFor();
  const button=name=>chart.getByRole('button',{name,exact:true});
  const check=()=>page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
  const noOverflow=async()=>{const d=await check();assert.ok(d.scroll<=d.width+1,`${width}: overflow ${JSON.stringify(d)}`);};
  await noOverflow();
  assert.equal(await button('Clean').getAttribute('aria-pressed'),'true');
  assert.equal(await button('RSI').getAttribute('aria-pressed'),'true');
  assert.equal(await chart.locator('.chartPaneBadge').count(),1);
  assert.equal(await chart.getByRole('checkbox',{name:'Historical crossover markers',exact:true,includeHidden:true}).isChecked(),false);
  assert.equal(await chart.getByRole('checkbox',{name:'SMA50 (EMA20/SMA50 comparison)',exact:true,includeHidden:true}).isChecked(),false);
  assert.equal(await chart.locator('.visibleChartLegend').innerText(),'EMA20\nEMA50');
  assert.match(await chart.locator('.chartCandleDetails').innerText(),/Historical snapshot \/ live interpretation paused/);
  assert.match(await chart.locator('.chartReadingGrid article').nth(1).innerText(),/Unavailable/);
  assert.match(await chart.locator('.chartReadingGrid article').nth(2).innerText(),/MACD 0 · Signal 1/);
  assert.match(await chart.locator('.chartReadingGrid article').nth(3).innerText(),/26.08.*38.87.*15.13/s);
  await chart.locator('.clearChartCanvas').screenshot({path:path.join(out,`clean-${width}.png`)});
  // Every observation on the same candle remains independently inspectable.
  const choices=chart.locator('.selectedCandleEvents button');assert.ok(await choices.count()>=3);
  await chart.getByRole('button',{name:'Candle patterns · Synthetic <candle> & watch',exact:true}).click();
  await chart.locator('.chartEventDetails h4').getByText('Synthetic <candle> & watch',{exact:false}).waitFor();
  assert.match(await chart.locator('.chartEventDetails').innerText(),/A pattern alone is insufficient/);
  assert.equal(await chart.locator('.chartEventDetails candle').count(),0,'Text is escaped');
  const selected=await chart.locator('.candleHeading time').innerText();
  await page.waitForResponse(response=>new URL(response.url()).pathname.includes('/dashboard/'));
  assert.equal(await chart.locator('.candleHeading time').innerText(),selected,'Polling preserves selected candle');
  await button('MACD').click();assert.equal(await chart.locator('.candleHeading time').innerText(),selected);
  await button('Compare indicators').click();assert.deepEqual(await chart.locator('.chartPaneBadge').allTextContents(),['RSI','MACD','ADX / DI']);
  assert.equal(await chart.locator('.candleHeading time').innerText(),selected);
  await chart.locator('.clearChartCanvas').screenshot({path:path.join(out,`compare-${width}.png`),style:'.workspaceNav{visibility:hidden}'});await noOverflow();
  await chart.locator('.chartEventFilter select').selectOption('Candle patterns');
  assert.equal(await chart.locator('.chartEventDetails option').count(),2);
  await chart.locator('.chartEventFilter select').selectOption('All events');
  await button('Custom').click();
  await chart.getByRole('checkbox',{name:'Historical crossover markers',exact:true}).check();
  await chart.getByRole('checkbox',{name:'Overlay price labels and marker text',exact:true}).check();
  await chart.getByRole('checkbox',{name:'Overlay price labels and marker text',exact:true}).uncheck();
  await chart.getByText('Chart settings & indicators',{exact:true}).click();
  await button('Levels').click();assert.equal(await chart.locator('.visibleChartLegend span').count(),0);
  await button('Reset view').click();
  assert.equal(await chart.locator('.chartPaneBadge').count(),1);
  // Crosshair selection survives leaving the chart, then clears explicitly.
  await chart.locator('.chartHost').scrollIntoViewIfNeeded();await page.waitForTimeout(300);const box=await chart.locator('.chartHost').boundingBox();
  if(width>=700){await page.mouse.move(box.x+box.width*.45,box.y+100);}
  else{
   const touch=await context.newCDPSession(page);
   await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:box.x+box.width*.45,y:box.y+100}]});
   await page.waitForTimeout(1000);await page.screenshot({path:path.join(out,`touch-${width}.png`)});await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await touch.detach();
  }
  await chart.locator('.candleHeading').filter({hasText:'Selected candle'}).waitFor();
  await page.mouse.move(0,0);assert.match(await chart.locator('.candleHeading').innerText(),/Selected candle/);
  await button('Return to latest').click();assert.match(await chart.locator('.candleHeading').innerText(),/Latest completed candle/);
  await button('15 min').click();assert.match(await chart.locator('.chartReadingGrid article').nth(1).innerText(),/61/);
  assert.match(await chart.locator('.candleHeading').innerText(),/15 min/);
  await button('Expand chart').click();assert.equal(await chart.evaluate(el=>getComputedStyle(el).position),'fixed');await noOverflow();
  await page.keyboard.press('Escape');assert.equal(await button('Expand chart').count(),1);
  await button('ADX / DI').click();await page.reload();await chart.locator('canvas').first().waitFor();
  assert.equal(await button('ADX / DI').getAttribute('aria-pressed'),'true','Preference survives reload');
  await button('Reset view').click();empty=true;await page.reload();await chart.locator('canvas').first().waitFor();
  assert.match(await chart.locator('.chartCandleDetails').innerText(),/No completed candle available/);await noOverflow();
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(mutations,[]);
  results.push({width,status:'PASS',selectionAndTouch:true,multiEvent:true,separatePanels:true,savedPreferences:true,emptyAndMissing:true,runtimeErrors:0});
  await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
}finally{await browser?.close();await server.close();}
