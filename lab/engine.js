'use strict';
// This file is also run directly under Node to compare the two implementations.
function fold(s) {
  return s.normalize('NFC').toLowerCase().replace(/ß/g, 'ss').replace(/ς/g, 'σ');
}
function words(s) { return fold(s).match(/[\p{L}\p{N}]+/gu) || []; }
function query(text) {
  if (text.length > 512) throw Error('Use at most 512 characters');
  const positive = new Set(), negative = new Set(), phrases = [];
  let folder = '';
  for (const [, quoted, word, invalid] of text.matchAll(/"([^"]*)"|([^\s"]+)|(")/g)) {
    if (invalid) throw Error('Close the quotation mark');
    if (quoted !== undefined) {
      const phrase = words(quoted);
      if (!phrase.length) throw Error('Enter a nonempty phrase');
      phrases.push(phrase);
      for (const w of phrase) positive.add(w);
    } else if (word.startsWith('in:')) {
      const key = word.slice(3).replace(/^\/+|\/+$/g, '');
      if (!key || folder) throw Error('Use one folder name');
      folder = key + '/';
    } else {
      const dest = word.startsWith('-') ? negative : positive;
      for (const w of words(word)) dest.add(w);
    }
  }
  if (!positive.size) throw Error('Enter a word or phrase');
  return {positive: [...positive], negative: [...negative], phrases, folder};
}

function indexNotes(records) {
  const df = new Map(), docs = [];
  let size = 0;
  for (const {title, path, body} of records) {
    const heading = words(title), content = words(body), counts = new Map();
    function add(list, weight) {
      for (const w of list) counts.set(w, (counts.get(w) || 0) + weight);
    }
    add(heading, 2);
    add(content, 1);
    const length = heading.length + content.length;
    size += length;
    for (const term of counts.keys()) df.set(term, (df.get(term) || 0) + 1);
    docs.push({title, path, body, counts, length, heading, content});
  }
  return {df, docs, avg: size / Math.max(1, docs.length) || 1};
}

function contains(tokens, phrase) {
  return tokens.some((w, i) => w === phrase[0] && phrase.every((p, j) => tokens[i + j] === p));
}

function rank(index, text, b = .75, all = false) {
  const q = query(text);
  const hits = [];
  for (const doc of index.docs) {
    if (!doc.path.startsWith(q.folder) || q.negative.some(w => doc.counts.has(w))) continue;
    if (all && !q.positive.every(w => doc.counts.has(w))) continue;
    if (q.phrases.some(p => !contains(doc.heading,p) && !contains(doc.content,p))) continue;
    const terms = [], norm = 1.2 * (1 - b + b * doc.length / index.avg);
    let score = 0, count = 0;
    for (const word of q.positive) {
      const tf = doc.counts.get(word) || 0;
      if (!tf) continue;
      const df = index.df.get(word);
      const idf = Math.log1p((index.docs.length - df + .5) / (df + .5));
      const part = idf * tf * 2.2 / (tf + norm);
      terms.push({word, tf, df, idf, part});
      score += part;
      count += tf;
    }
    if (count) hits.push({doc, terms, score, count});
  }
  const by = key => (a, b) => b[key] - a[key] || (a.doc.path < b.doc.path ? -1 : a.doc.path > b.doc.path ? 1 : 0);
  return {bm25: [...hits].sort(by('score')), frequency: [...hits].sort(by('count')), words:q.positive};
}

if (typeof module !== 'undefined') module.exports = {rank, indexNotes, query};
