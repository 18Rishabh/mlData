import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {validatePaperReport,readPaperFile} from '../src/paperReport.mjs';
const raw=await readFile(new URL('../../research/paper/index-study.synthetic.report.json',import.meta.url),'utf8');
const fixture=JSON.parse(raw);
test('Python index report imports through the existing browser file reader',async()=>{
 const report=await readPaperFile({size:raw.length,text:async()=>raw});
 assert.equal(report.mode,'INDEX_STUDY');
 assert.equal(report.summary['5'].median_directional_points,0);
 assert.equal(report.sessions[0].direction,'UP');
});
test('index imports reject malformed counts, unavailable values, mode and identity',()=>{
 const changes=[d=>d.symbol='OTHER',d=>d.exchange='BSE',d=>d.mode='PAPER',
 d=>d.sessions.push(structuredClone(d.sessions[0])),d=>d.sessions[0].reference_close=null,
 d=>d.sessions[0].horizons['5'].status='unknown',d=>d.session_coverage.signal=2,
 d=>d.summary['5'].measured=2,d=>d.summary['5'].median_adverse_points=-1,
 d=>d.source.availability_assumption='LIVE',d=>d.limitations=null,
 d=>d.sessions[0].horizons['5'].directional_points=Infinity];
 for(const change of changes){const report=structuredClone(fixture);change(report);assert.throws(()=>validatePaperReport(report),/Invalid index/);}
});
test('missing observations remain null instead of displaying a zero median',()=>{
 const report=structuredClone(fixture);
 report.sessions[0].horizons['5']={status:'missing_bars',directional_points:null,favourable_points:null,adverse_points:null};
 report.summary['5']={coverage:{missing_bars:1},measured:0,median_directional_points:null,median_favourable_points:null,median_adverse_points:null};
 assert.equal(validatePaperReport(report).summary['5'].median_directional_points,null);
 report.summary['5'].median_directional_points=0;
 assert.throws(()=>validatePaperReport(report));
});
