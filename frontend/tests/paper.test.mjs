import {test} from 'node:test';
import assert from 'node:assert/strict';
import {validatePaperReport,readPaperFile} from '../src/paperReport.mjs';
import {readFile} from 'node:fs/promises';
test('paper viewer rejects live, malformed and inconsistent reports',()=>{
 const data={mode:'PAPER',data_kind:'SYNTHETIC',curve:[],closed_trades:0,net_pnl:'0',ending_closed_equity:'100',max_closed_trade_drawdown:'0',limitations:[]};
 assert.equal(validatePaperReport(data),data);
 for(const patch of [{mode:'LIVE'},{net_pnl:'NaN'},{closed_trades:1},{limitations:null}])assert.throws(()=>validatePaperReport({...data,...patch}));
});
test('actual experiment output imports and missing daily baseline remains null',async()=>{
 const text=await readFile(new URL('../../research/paper/replay.synthetic.report.json',import.meta.url),'utf8');
 const data=await readPaperFile({size:text.length,text:async()=>text});
 assert.equal(data.closed_trades,1);
 data.replay.daily_pnl={day:'2026-09-23',baseline_equity:null,equity:'10100',net:null};
 assert.equal(validatePaperReport(data).replay.daily_pnl.net,null);
 data.replay.daily_pnl.net='0';assert.throws(()=>validatePaperReport(data));
});
test('file import rejects oversized unreadable malformed and null records',async()=>{
 await assert.rejects(readPaperFile({size:3*1024*1024,text:async()=>{throw Error('must not read')}}),/smaller/);
 await assert.rejects(readPaperFile({size:1,text:async()=>{throw Error('file moved')}}),/Could not read/);
 await assert.rejects(readPaperFile({size:1,text:async()=>'{'}),/Invalid JSON/);
 await assert.rejects(readPaperFile({size:4,text:async()=> 'null'}),/PAPER/);
});
