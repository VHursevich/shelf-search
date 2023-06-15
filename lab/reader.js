const $ = s => document.querySelector(s);
const records = JSON.parse($('#data').textContent);
const index = indexNotes(records);
const examples = records.some(r=>r.path==='audio/recorders.md')
  ? ['clock drift', '"rain gauge"', 'reflection -glass', 'in:motion wheel']
  : [...new Set(index.docs.flatMap(d => d.heading.slice(0,1)))].slice(0,4);
const labels = new Map();
let mode = 'bm25', queryKey, ranking, focusPath, hits;
const view = $('article'), results = $('#results');

function el(tag, text, cls) {
  const x = document.createElement(tag);
  x.textContent = text;
  if (cls) x.className = cls;
  return x;
}
function highlight(node, text) {
  for (const piece of text.split(/([\p{L}\p{N}\p{M}]+)/gu)) {
    if (ranking.words.includes(fold(piece))) node.append(el('mark', piece));
    else node.append(piece);
  }
  return node;
}
function fmt(v) { return v.toFixed(3); }
function updateLabels() {
  let total = 0;
  for (const entries of labels.values()) total += entries.size;
  $('#progress').textContent = total + ' grades across ' + labels.size + ' queries · local to this tab';
  $('#save').disabled = $('#reset').disabled = !total;
}
function inspect() {
  view.replaceChildren();
  if (!hits?.length) {
    view.append(el('h2','No matching notes'), el('p','Try fewer words, or remove a folder filter.'));
    return;
  }
  const hit = hits.find(h => h.doc.path === focusPath) || hits[0];
  const d = hit.doc;
  focusPath = d.path;
  const rankOf = list => list.findIndex(h => h.doc.path === d.path) + 1;
  const stats = el('div','','stats');
  stats.append(el('span',d.path),el('span','BM25 #'+rankOf(ranking.bm25)+'  /  Count #'+rankOf(ranking.frequency)));
  view.append(stats, highlight(el('h2',''), d.title));
  for (const para of d.body.trim().split(/\n\s*\n/)) view.append(highlight(el('p',''), para));
  const table = el('table','');
  const head = el('tr','');
  for (const key of ['Word','Count','Docs','IDF','BM25']) head.append(el('th',key));
  table.append(head);
  for (const t of hit.terms) {
    const row = el('tr','');
    for (const x of [t.word,t.tf,t.df,fmt(t.idf),fmt(t.part)]) row.append(el('td',x));
    table.append(row);
  }
  view.append(table,el('aside',d.length+' words · average '+index.avg.toFixed(1)+' · total BM25 '+fmt(hit.score)));
  const grades = el('div','Relevance'); grades.id='grades';
  for (let grade=0; grade<=4; grade++) {
    const button = el('button',grade);
    const selected = labels.get(queryKey)?.get(d.path) === grade;
    button.setAttribute('aria-pressed',String(selected));
    button.onclick = () => {
      if (!labels.has(queryKey)) labels.set(queryKey,new Map());
      const set = labels.get(queryKey);
      if (selected) set.delete(d.path); else set.set(d.path,grade);
      if (!set.size) labels.delete(queryKey);
      refresh(true);
      $('#grades').querySelectorAll('button')[grade].focus({preventScroll:true});
    };
    grades.append(button);
  }
  grades.append(el('small','0 unrelated · 4 exact'));
  view.append(grades);
}
function refresh(keep) {
  $('#problem').textContent = '';
  const text = $('#search').value.trim(), all = $('#all').checked;
  const penalty = +$('#b').value;
  $('#weight').textContent = penalty.toFixed(2);
  if (!keep) focusPath = undefined;
  for (const key of ['bm25','frequency']) $('#'+key).setAttribute('aria-pressed',String(key===mode));
  queryKey = JSON.stringify([text,all]);
  results.replaceChildren();
  try {
    ranking = rank(index,text,penalty,all);
    hits = ranking[mode];
  } catch (e) {
    hits = [];
    $('#problem').textContent = e.message;
  }
  updateLabels();
  inspect();
  let active;
  hits.forEach((h,i) => {
    const item = el('button','');
    const info = el('span','');
    const grade = labels.get(queryKey)?.get(h.doc.path);
    info.append(el('span',h.doc.title,'title'),el('small',h.doc.path+(grade==null?'':' · grade '+grade)));
    item.append(el('small',i+1),info,el('span',mode==='bm25'?fmt(h.score):h.count,'score mono'));
    if (focusPath === h.doc.path) {
      item.setAttribute('aria-current','true');
      active = item;
    }
    item.onclick = () => {focusPath=h.doc.path;refresh(true);results.querySelector('[aria-current]').focus({preventScroll:true});};
    results.append(item);
  });
  if (!keep) results.scrollTop=0;
  else if (active) {
    const rect=active.getBoundingClientRect(), box=results.getBoundingClientRect();
    if (rect.top<box.top) results.scrollTop += rect.top-box.top;
    if (rect.bottom>box.bottom) results.scrollTop += rect.bottom-box.bottom;
  }
}

$('#size').textContent = records.length+' notes · '+index.df.size+' terms';
$('#examples').append(el('span','Try','muted'));
for (const example of examples) {
  const b=el('button',example);
  b.onclick=()=>{$('#search').value=example;refresh(false);};
  $('#examples').append(b);
}
$('#search').value=examples[0] || '';
$('#search').oninput=$('#all').onchange=()=>refresh(false);
$('#b').oninput=()=>refresh(true);
$('#bm25').onclick=()=>{mode='bm25';refresh(false);};
$('#frequency').onclick=()=>{mode='frequency';refresh(false);};
$('#reset').onclick=()=>{if(confirm('Clear every grade in this tab?')){labels.clear();refresh(true);}};
$('#save').onclick=()=>{
  const data = [];
  for (const [key,grades] of labels) {
    const [query,all]=JSON.parse(key), b=+$('#b').value;
    const runs=rank(index,query,b,all);
    const entries=list=>list.map(x=>x.doc.path);
    data.push({query,all,b,grades:Object.fromEntries(grades),bm25:entries(runs.bm25),frequency:entries(runs.frequency)});
  }
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const a=el('a','');a.href=url;a.download='judgments.json';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
};
refresh(false);
