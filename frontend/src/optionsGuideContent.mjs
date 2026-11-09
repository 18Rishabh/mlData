// The repository guide's small Markdown subset, rendered as React text nodes.
// No HTML evaluation or general-purpose Markdown plugin is used.
export const guideId=text=>text.toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu,'').trim().replace(/\s+/g,'-');
export function safeGuideHref(value){
 if(value.startsWith('#'))return value;
 try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;}catch{return null;}
}
export function inlineParts(text){
 const result=[],pattern=/(\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\))/g;let last=0,match;
 while((match=pattern.exec(text))){if(match.index>last)result.push({type:'text',text:text.slice(last,match.index)});result.push(match[2]?{type:'strong',text:match[2]}:match[3]?{type:'code',text:match[3]}:{type:'link',text:match[4],href:safeGuideHref(match[5])});last=pattern.lastIndex;}
 if(last<text.length)result.push({type:'text',text:text.slice(last)});return result;
}
const cells=line=>line.trim().replace(/^\||\|$/g,'').split('|').map(s=>s.trim());
function blocks(lines){
 const result=[];let i=0;
 while(i<lines.length){const line=lines[i].trim();if(!line){i++;continue;}
  const heading=/^(#{3,4})\s+(.+)$/.exec(line);
  if(heading){result.push({type:'heading',level:heading[1].length,text:heading[2],id:guideId(heading[2])});i++;continue;}
  if(line.startsWith('|')&&i+1<lines.length&&cells(lines[i+1]).every(c=>/^:?-+:?$/.test(c))){const header=cells(line),rows=[];i+=2;while(i<lines.length&&lines[i].trim().startsWith('|'))rows.push(cells(lines[i++]));result.push({type:'table',header,rows});continue;}
  if(/^(- |\d+\. )/.test(line)){const ordered=/^\d/.test(line),items=[];while(i<lines.length&&(ordered?/^\d+\. /:/^- /).test(lines[i].trim()))items.push(lines[i++].trim().replace(/^(- |\d+\. )/,''));result.push({type:'list',ordered,items});continue;}
  const paragraph=[];while(i<lines.length&&lines[i].trim()&&!/^(#{2,4})\s/.test(lines[i])&&!/^(\|\s|\d+\. |- )/.test(lines[i]))paragraph.push(lines[i++].trim());
  // This is a known, repository-controlled subset. Preserve unrecognised syntax as text.
  if(!paragraph.length)paragraph.push(lines[i++]);
  const text=paragraph.join(' '),example=/^\*\*(Example \d+ .+?)\*\*/.exec(text);
  result.push({type:'paragraph',text,...(example?{exampleTitle:example[1],id:guideId(example[1])}:{})});
 }
 return result;
}
export function parseGuide(markdown){
 const sections=[];let title='',lines=[];
 function finish(){if(title&&title!=='Contents')sections.push({title,id:guideId(title),blocks:blocks(lines),search:[title,...lines].join(' ').toLowerCase()});lines=[];}
 for(const line of markdown.split(/\r?\n/)){const h=/^##\s+(.+)$/.exec(line);if(h){finish();title=h[1];}else if(title)lines.push(line);}
 finish();
 return {sections,examples:sections.flatMap(section=>section.blocks.filter(b=>b.exampleTitle||/^Example \d+ /.test(b.text||'')).map(b=>({id:b.id,title:b.exampleTitle||b.text})))};
}
