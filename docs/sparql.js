const $ = id => document.getElementById(id);
const PATH = JSON.parse($('data').textContent).path;
const BASE = 'https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/';
const PRE = `PREFIX hz: <${BASE}ns#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX schema: <https://schema.org/>
`;
const SAMPLES = [
  ['国の浸水ランクコードから、深さの範囲と色を引く', `SELECT ?code ?name ?from ?to ?color WHERE {
  ?class hz:ksjDepthRankCode ?code ; skos:prefLabel ?name ; hz:minDepthInclusive ?from .
  OPTIONAL { ?class hz:maxDepthExclusive ?to }
  ?c hz:depthClass ?class ; hz:palette <${BASE}palette/mlit-standard6> ; schema:color ?color .
  FILTER(lang(?name) = "ja")
} ORDER BY ?code`],
  ['3mの境目は、誰にとって見分けにくいか', `PREFIX qb: <http://purl.org/linked-data/cube#>
SELECT ?vision ?difference WHERE {
  <${BASE}threshold/3m> hz:shallowerClass ?a ; hz:deeperClass ?b .
  ?pair a hz:ClassPair ; hz:shallowerClass ?a ; hz:deeperClass ?b .
  ?o hz:classPair ?pair ; hz:palette <${BASE}palette/mlit-standard6> ;
     hz:simulationModel ?model ;
     hz:viewingCondition/skos:prefLabel ?vision ; hz:deltaE2000 ?difference .
  FILTER(lang(?vision) = "ja" && ?model != <${BASE}model/vienot1999>)
} ORDER BY ?difference`],
  ['配色ごとの、いちばん苦手な見え方', `PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?palette ?vision ?worst WHERE {
  { SELECT ?p (MIN(?d) AS ?worst) WHERE { ?o hz:leastDistinguishablePair ?x ; hz:palette ?p ; hz:deltaE2000 ?d } GROUP BY ?p }
  ?o hz:leastDistinguishablePair ?y ; hz:palette ?p ; hz:deltaE2000 ?worst ; hz:viewingCondition/skos:prefLabel ?vision .
  ?p rdfs:label ?palette . FILTER(lang(?palette) = "ja" && lang(?vision) = "ja")
} ORDER BY DESC(?worst)`],
  ['見え方の条件からたどれる、外部の用語', `SELECT ?vision ?external WHERE {
  ?v a hz:ViewingCondition ; skos:prefLabel ?vision ; skos:relatedMatch ?external .
  FILTER(lang(?vision) = "ja")
} ORDER BY ?vision ?external`],
  ['下地が濃くなると、2型色覚で別の区分に見え始める明るさ', `SELECT ?true ?seen (MAX(?gray) AS ?startsAt) WHERE {
  ?o hz:basemapGray ?gray ; hz:palette <${BASE}palette/mlit-standard6> ;
     hz:viewingCondition <${BASE}vision/deuteranopia> ;
     hz:depthClass/skos:prefLabel ?true ; hz:nearestLegendClass/skos:prefLabel ?seen ; hz:classShift ?shift .
  FILTER(?shift != 0 && lang(?true) = "ja" && lang(?seen) = "ja")
} GROUP BY ?true ?seen ORDER BY DESC(?startsAt)`]];
$('sample').innerHTML = SAMPLES.map(([t], i) => `<option value="${i}">${t}</option>`).join('');
const pick = () => { $('q').value = PRE + SAMPLES[$('sample').value][1]; $('out').innerHTML = ''; $('state').textContent = ''; };
$('sample').onchange = pick; pick();

let store;
async function open() {
  if (store) return store;
  const ox = await import(PATH + 'vendor/oxigraph.js');
  const [, ttl] = await Promise.all([ox.default({ module_or_path: PATH + 'vendor/oxigraph_bg.wasm' }), fetch(PATH + 'data/all.ttl').then(r => { if (!r.ok) throw new Error('データを読み込めません（' + r.status + '）'); return r.text(); })]);
  const s = new ox.Store(); s.load(ttl, { format: 'text/turtle' });
  return store = s;
}
const esc = s => s.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
function cell(t) {
  if (!t) return '';
  const v = t.value;
  if (t.termType === 'NamedNode') return `<a href="${esc(v.startsWith(BASE) ? PATH + v.slice(BASE.length) : v)}">${esc(v.replace(BASE, ''))}</a>`;
  return (/^#[0-9a-f]{6}$/.test(v) ? `<i class="sw" style="background:${v}"></i>` : '') + esc(v);
}
$('run').onclick = async () => {
  $('run').disabled = true; $('state').textContent = store ? '検索しています' : 'データを読み込んでいます'; $('out').innerHTML = '';
  try {
    const s = await open(), r = s.query($('q').value);
    if (typeof r === 'boolean') { $('state').textContent = r ? 'あてはまります' : 'あてはまりません'; return; }
    if (!r.length) { $('state').textContent = '0件でした。条件をゆるめてください。'; return; }
    if (!(r[0] instanceof Map)) { $('state').textContent = `${r.length}件`; $('out').innerHTML = '<table class="data"><tbody>' + r.slice(0, 500).map(q => `<tr><td>${cell(q.subject)}<td>${cell(q.predicate)}<td>${cell(q.object)}`).join('') + '</table>'; return; }
    const cols = [...new Set(r.flatMap(m => [...m.keys()]))];
    $('state').textContent = r.length > 500 ? `${r.length}件のうち500件を表示` : `${r.length}件`;
    $('out').innerHTML = `<table class="data"><thead><tr>${cols.map(c => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead><tbody>${r.slice(0, 500).map(m => '<tr>' + cols.map(c => `<td>${cell(m.get(c))}`).join('')).join('')}</tbody></table>`;
  } catch (e) { $('state').textContent = '実行できませんでした。' + (e.message || e); }
  finally { $('run').disabled = false; }
};
