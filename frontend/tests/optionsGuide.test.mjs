import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseGuide,inlineParts,safeGuideHref} from '../src/optionsGuideContent.mjs';
const source=readFileSync(new URL('../../docs/CE_PE_LAB_USER_GUIDE.md',import.meta.url),'utf8');
test('the real user guide retains all chapters, examples and working contents anchors',()=>{
 const {sections,examples}=parseGuide(source);
 assert.equal(sections.length,13);
 assert.deepEqual(examples.map(ex=>Number(/Example (\d+)/.exec(ex.title)[1])),Array.from({length:28},(_,i)=>i+1));
 const ids=new Set(sections.map(s=>s.id));
 for(const href of source.matchAll(/\]\(#([^)]+)\)/g))assert.ok(ids.has(href[1]),href[1]);
 assert.equal(new Set(examples.map(ex=>ex.id)).size,28);
 const tables=sections.flatMap(s=>s.blocks.filter(b=>b.type==='table'));
 assert.ok(tables.some(table=>JSON.stringify(table).includes('848.10')));
});
test('unsafe links never become clickable markup and text remains data',()=>{
 for(const href of ['javascript:alert(1)','data:text/html,test','http://example.com','../backend/private','https://user:password@example.com'])assert.equal(safeGuideHref(href),null);
 assert.equal(safeGuideHref('#5-worked-scenario-exercises'),'#5-worked-scenario-exercises');
 const parts=inlineParts('**Important** <script>alert(1)</script> `ask` [bad](javascript:bad)');
 assert.ok(parts.some(p=>p.type==='text'&&p.text.includes('<script>')));
 assert.ok(parts.some(p=>p.type==='link'&&p.href===null));
 assert.ok(parts.some(p=>p.type==='strong'&&p.text==='Important'));
});
