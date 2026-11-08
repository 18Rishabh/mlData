import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
import {stockSnapshot,paperStatus,paperAccount,replayFixture} from './stock-research.fixture.mjs';
const root=fileURLToPath(new URL('../../',import.meta.url));
const out=path.join(root,'.verification/stock-research-browser');await mkdir(out,{recursive:true});
const dashboard=JSON.parse(await readFile(path.join(root,'.verification/browser-dashboard.json'),'utf8'));
const lab=JSON.parse(await readFile(path.join(root,'.verification/stock-lab-fixture.json'),'utf8'));
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const server=await createServer({root:path.join(root,'frontend'),server:{host:'127.0.0.1',port:5191,strictPort:true}});await server.listen();let browser;
try{
 console.log('Starting isolated browser checks');
 browser=await chromium.launch({headless:true,timeout:15000,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const results=[];
 for(const width of [1366,390,320]){
  const context=await browser.newContext({viewport:{width,height:900},isMobile:width<700,hasTouch:width<700});
  const page=await context.newPage();page.setDefaultTimeout(10000);
  const errors=[],external=[],mutations=[];let status=structuredClone(paperStatus),researchCount=0,replayCount=0,historyCount=0,studyCount=0,auditCount=0;
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname!=='127.0.0.1'){external.push(url.hostname);return route.abort();}
   if(!url.pathname.startsWith('/api/'))return route.continue();
   let body=null;
   if(url.pathname.endsWith('/equities/research')){researchCount++;body=stockSnapshot;}
   else if(url.pathname.endsWith('/equities/history')){assert.equal(request.headers()['x-desk-paper'],'1');historyCount++;body=lab.dataset;}
   else if(url.pathname.endsWith('/equities/audit')){assert.equal(request.headers()['x-desk-paper'],'1');auditCount++;body=request.postDataJSON().dataset.sessions.includes('2026-10-20')?lab.issue_audit:lab.audit;}
   else if(url.pathname.endsWith('/equities/backtest')){assert.equal(request.headers()['x-desk-paper'],'1');assert.equal(request.postDataJSON().config.holdout_sessions,3);assert.equal(request.postDataJSON().config.assumptions_accepted,true);studyCount++;body=lab.report;}
   else if(url.pathname.endsWith('/equities/paper/qualification'))body=lab.qualification;
   else if(url.pathname.endsWith('/equities/paper'))body=status;
   else if(url.pathname.endsWith('/equities/paper/recording'))body={schema:'equity-paper-recording-v1',complete:true,records:[],note:'SYNTHETIC TEST DATA'};
   else if(url.pathname.endsWith('/equities/paper/replay')){
    assert.equal(request.method(),'POST');assert.equal(request.headers()['x-desk-paper'],'1');replayCount++;
    if(replayCount===2)return route.fulfill({status:409,contentType:'application/json',body:JSON.stringify({detail:'Recording is incomplete. No replay result was accepted.'})});
    body=replayFixture;
   }
   else if(request.method()==='POST'){
    assert.equal(request.headers()['x-desk-paper'],'1');assert.ok(url.pathname.startsWith('/api/v1/equities/paper/'));
    mutations.push(url.pathname);
    if(url.pathname.endsWith('/start')){const data=request.postDataJSON();assert.equal(data.config.assumptions_accepted,true);assert.equal(data.config.session_confirmed,true);assert.equal(data.config.capital,100000);status={...status,account:paperAccount(data.config)};}
    else if(url.pathname.endsWith('/pause'))status.account.mode='PAUSED';
    else if(url.pathname.endsWith('/exit')){status.account.mode='PAUSED';status.account.exit_requested=true;}
    else throw Error('Unexpected mutation');
    body=status;
   }else if(url.pathname.includes('/dashboard/'))body=dashboard;
   else if(url.pathname.endsWith('/overview'))body=[];
   else if(url.pathname.endsWith('/context'))body={provider:'mock'};
   else if(url.pathname.includes('reference-levels'))body={items:[]};
   await route.fulfill({status:body?200:503,contentType:'application/json',body:JSON.stringify(body||{detail:'Intercepted offline test'})});
  });
  await page.goto('http://127.0.0.1:5191/?view=stocks');
  await page.getByRole('heading',{name:'Stocks & paper trading',exact:true}).waitFor();
  const help=page.locator('#stocks-guide');
  await help.locator(':scope > summary').focus();await page.keyboard.press('Enter');assert.equal(await help.getAttribute('open'),'');
  for(const topic of await help.locator('.newsGuideTopic > summary').all())await topic.click();
  assert.match(await help.innerText(),/pause does not close them/);assert.match(await help.innerText(),/Live execution remains disabled/);
  await help.screenshot({path:path.join(out,`stock-guide-${width}.png`),style:'.workspaceNav{visibility:hidden}'});
  for(const [label,id] of [['Open historical test lab','stocks-backtest'],['Open paper monitor','stocks-paper'],['Open stock research','stocks-discovery']]){
   await help.getByRole('button',{name:label,exact:false}).click();assert.equal(await page.evaluate(()=>document.activeElement.id),id);
  }
  assert.equal(researchCount,0);assert.equal(historyCount,0);assert.deepEqual(mutations,[],'Guide never starts paper or calls controls');
  const steps=page.getByRole('navigation',{name:'Stocks workspace',exact:true});
  assert.equal(historyCount,0);assert.equal(studyCount,0);
  await steps.getByRole('button',{name:'Monitor paper trading',exact:false}).click();
  await page.getByText('No paper run configured.',{exact:false}).waitFor();assert.equal(researchCount,0,'No automatic broker research on first visit');
  assert.equal(await page.locator('.symbolBadge').count(),0,'Watchlist is independent of index badge');
  const guide=page.getByRole('navigation',{name:'Page reading order'});
  for(const link of await guide.getByRole('link').all()){await link.click();const id=(await link.getAttribute('href')).slice(1);assert.equal(await page.evaluate(()=>document.activeElement.id),id);}
  await steps.getByRole('button',{name:'Inspect stocks',exact:false}).click();
  await page.getByLabel('NSE symbols (maximum 10)').fill('TESTONE,TESTTWO');
  await page.getByRole('button',{name:'Load stock research',exact:true}).click();await page.locator('.stockCandidate').first().waitFor();
  assert.equal(await page.locator('.stockCandidate').count(),2);assert.match(await page.locator('.stockSourceNote').innerText(),/SYNTHETIC TEST DATA/);
  assert.match(await page.locator('.stockCandidate').nth(1).innerText(),/Unavailable/);assert.match(await page.locator('.stockCandidate').nth(1).innerText(),/0%/);
  const checklist=page.getByText('Company research checklist',{exact:true}).first();await checklist.focus();await page.keyboard.press('Enter');
  await page.getByText('Valuation unavailable.',{exact:false}).first().waitFor();
  const downloadEvent=page.waitForEvent('download');await page.getByRole('button',{name:'Export research brief',exact:true}).first().click();
  const download=await downloadEvent;const report=JSON.parse(await readFile(await download.path(),'utf8'));
  assert.equal(report.schema,'stock-research-brief-v1');assert.equal(report.valuation.status,'UNAVAILABLE');
  await page.getByRole('button',{name:'Load stock research',exact:true}).click();await page.waitForFunction(()=>document.querySelectorAll('.stockCandidate').length===2);assert.equal(researchCount,2,'Same watchlist refresh is immediate');
  await steps.getByRole('button',{name:'Test historical evidence',exact:false}).click();
  const study=page.locator('#stocks-backtest');
  await study.getByRole('button',{name:'Fetch historical data',exact:true}).click();
  await study.getByText('TCS dataset loaded',{exact:true}).waitFor();
  await study.getByRole('region',{name:'Historical data quality'}).waitFor();assert.equal(auditCount,1);
  assert.equal(await study.getByRole('button',{name:'Run chronological study',exact:true}).isDisabled(),true);
  await study.getByLabel('Later sessions reserved for holdout',{exact:true}).fill('3');
  await study.getByLabel('I accept the bar-fill assumptions',{exact:false}).check();
  await study.getByRole('button',{name:'Run chronological study',exact:true}).click();
  await study.getByRole('heading',{name:'TCS · chronological bar study',exact:true}).waitFor();
  assert.match(await study.innerText(),/SYNTHETIC TEST/);assert.equal(await study.getByRole('img',{name:'Accumulated known outcomes; path stops at the first missing session'}).count(),1);
  await study.getByLabel('Inspect a session',{exact:true}).selectOption('7');
  assert.match(await study.locator('.stockSessionDetail').innerText(),/2026-11-04/);
  const studyDownload=page.waitForEvent('download');await study.getByRole('button',{name:'Export study report',exact:true}).click();
  const studyExport=JSON.parse(await readFile(await(await studyDownload).path(),'utf8'));assert.equal(studyExport.live_execution_qualified,false);assert.equal(studyExport.split.holdout.length,3);
  const studyDims=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));assert.ok(studyDims.scroll<=studyDims.width+1);
  await study.screenshot({path:path.join(out,`study-${width}.png`),style:'.workspaceNav{visibility:hidden}'});
  console.log(`Checking imported audit at ${width}px`);
  await study.getByLabel('Historical dataset JSON',{exact:true}).setInputFiles({name:'audit-issues.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(lab.issue_dataset))});
  const auditPanel=study.getByRole('region',{name:'Historical data quality',exact:true});await auditPanel.getByText('Scheduled holidays',{exact:true}).waitFor();
  await auditPanel.getByText('Review dates and next steps',{exact:true}).click();
  await auditPanel.getByText('2026-10-20',{exact:true}).waitFor();await auditPanel.getByText('2026-11-04',{exact:true}).waitFor();
  assert.match(await auditPanel.innerText(),/Scheduled holiday/);assert.match(await auditPanel.innerText(),/No pilot bars/);
  assert.equal(await study.getByRole('button',{name:'Run chronological study',exact:true}).isDisabled(),true);
  assert.equal(await study.locator('#stock-study-results').count(),0,'Import clears prior results');
  await auditPanel.getByLabel('Dates to inspect',{exact:true}).selectOption('all');assert.equal(await auditPanel.locator('.stockAuditDates article').count(),9);
  const auditDownload=page.waitForEvent('download');await study.getByRole('button',{name:'Save data-quality audit',exact:true}).click();
  const auditExport=JSON.parse(await readFile(await(await auditDownload).path(),'utf8'));assert.equal(auditExport.summary.MISSING_ALL_BARS,1);assert.equal(auditExport.source_claims_trusted,false);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await auditPanel.screenshot({path:path.join(out,`audit-${width}.png`)});assert.equal(auditCount,2);
  await steps.getByRole('button',{name:'Monitor paper trading',exact:false}).click();
  await page.getByText('Configure a new virtual session',{exact:true}).click();
  const start=page.getByRole('button',{name:'Start paper session',exact:true});assert.equal(await start.isDisabled(),true);
  await page.getByLabel('I confirm this dated regular session.',{exact:false}).check();
  await page.getByLabel('I accept the sampled paper-fill and cost assumptions.',{exact:false}).check();
  await start.click();await page.getByText('RUNNING',{exact:true}).waitFor();
  assert.match(await page.locator('#stocks-paper').innerText(),/Real order execution is disabled/);
  await page.getByRole('button',{name:'Pause paper entries',exact:true}).click();await page.getByText('PAUSED',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Request exit of paper positions',exact:true}).click();
  assert.equal(status.account.exit_requested,true);
  await page.locator('#stocks-paper .stockEvidence > summary').click();
  const recordingDownload=page.waitForEvent('download');await page.getByRole('button',{name:'Export decision recording',exact:true}).click();
  const recording=JSON.parse(await readFile(await (await recordingDownload).path(),'utf8'));assert.equal(recording.schema,'equity-paper-recording-v1');
  await page.getByRole('button',{name:'Verify replay and stress costs',exact:true}).click();
  const replayPanel=page.getByRole('region',{name:'Recorded decision replay'});await replayPanel.waitFor();
  assert.match(await replayPanel.innerText(),/Live execution is not qualified/);assert.match(await replayPanel.innerText(),/2× fees and slippage/);
  assert.equal(await replayPanel.getByText('Unavailable',{exact:true}).count(),2);assert.equal(await replayPanel.getByText(/Unresolved paper positions or intents remain/).count(),2);
  const replayDownload=page.waitForEvent('download');await page.getByRole('button',{name:'Export replay report',exact:true}).click();
  const exportedReplay=JSON.parse(await readFile(await (await replayDownload).path(),'utf8'));assert.equal(exportedReplay.live_execution_qualified,false);assert.equal(exportedReplay.baseline.net_marked_pnl,null);
  await replayPanel.getByText('Replay evidence and limitations',{exact:true}).focus();await page.keyboard.press('Enter');await replayPanel.getByText('SYNTHETIC TEST DATA. Not a historical backtest.',{exact:true}).waitFor();
  const dimensions=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));assert.ok(dimensions.scroll<=dimensions.width+1,JSON.stringify(dimensions));
  await page.getByText('Configure a new virtual session',{exact:true}).click();
  await steps.getByRole('button',{name:'Inspect stocks',exact:false}).click();
  await page.locator('#stocks-discovery').screenshot({path:path.join(out,`discovery-${width}.png`),style:'.workspaceNav{visibility:hidden}'});
  await steps.getByRole('button',{name:'Monitor paper trading',exact:false}).click();
  await page.locator('#stocks-paper').screenshot({path:path.join(out,`paper-${width}.png`),style:'.workspaceNav{visibility:hidden}'});
  await page.getByRole('button',{name:'Verify replay and stress costs',exact:true}).click();await page.getByRole('alert').getByText('Recording is incomplete.',{exact:false}).waitFor();
  assert.equal(await page.getByRole('region',{name:'Recorded decision replay'}).count(),0,'Rejected replay must not leave an accepted result visible');
  // Reload preserves the server response while no per-browser strategy loop is needed.
  await page.reload();await steps.getByRole('button',{name:'Monitor paper trading',exact:false}).click();await page.getByText('PAUSED',{exact:true}).waitFor();
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.equal(mutations.length,3);
  assert.equal(replayCount,2);assert.equal(historyCount,1);assert.equal(studyCount,1);results.push({width,status:'PASS',historicalStudy:true,chronologicalHoldout:true,interactiveSessionInspector:true,readiness:true,readOnlyResearch:true,briefExport:true,explicitPaperControls:true,recordingExport:true,replayCostsAndMissingMarks:true,incompleteReplayError:true,noRealOrders:true,noOverflow:true,runtimeErrors:0});
  await context.close();
 }
 await writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
}catch(error){console.error(error);throw error;}finally{console.log('Closing test browser');await browser?.close();server.httpServer?.closeAllConnections();await server.close();console.log('Test cleanup complete');}
