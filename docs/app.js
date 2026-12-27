// 国の配信タイルを、画素を読み取らずにSVGフィルターだけで塗り替える。
// 標準配色の6色は緑(G)の値がすべて違うので、Gの値だけで浸水深の区分が決まる。
const D = JSON.parse(document.getElementById('data').textContent);
const $ = id => document.getElementById(id);
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const STD = D.palettes['mlit-standard6'].colors.map(rgb);
const PLACES = { '愛媛県大洲市': [33.507, 132.545], '東京都江東区': [35.70, 139.85], '岡山県倉敷市真備町': [34.632, 133.695] };
const S = { vision: 'normal', right: 'proposal-a', place: '愛媛県大洲市', z: 13, x: 0, y: 0 };

function recolor(id, colors) {
  const near = [...Array(256)].map((_, g) => STD.reduce((b, c, k) => Math.abs(c[1] - g) < Math.abs(STD[b][1] - g) ? k : b, 0));
  const f = i => `type="discrete" tableValues="${near.map(k => (colors[k][i] / 255).toFixed(4)).join(' ')}"`;
  return `<filter id="${id}" x="0" y="0" width="1" height="1" color-interpolation-filters="sRGB"><feColorMatrix values="0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 0 0 1 0"/><feComponentTransfer><feFuncR ${f(0)}/><feFuncG ${f(1)}/><feFuncB ${f(2)}/></feComponentTransfer></filter>`;
}
function simulate(v) {
  const y = '0.2126 0.7152 0.0722'.split(' ');
  const m = v.id === 'grayscale' ? [...y, ...y, ...y] : v.matrix.split(' ');
  if (m.length < 9) return '';
  return `<filter id="v-${v.id}" color-interpolation-filters="linearRGB"><feColorMatrix values="${[0, 3, 6].map(i => m.slice(i, i + 3).join(' ') + ' 0 0').join(' ')} 0 0 0 1 0"/></filter>`;
}
$('defs').innerHTML = ['proposal-a', 'proposal-b'].map(p => recolor('p-' + p, D.palettes[p].colors.map(rgb))).join('') + D.visions.map(simulate).join('');

const project = ([lat, lon], z) => { const n = 256 * 2 ** z, r = lat * Math.PI / 180; return [(lon + 180) / 360 * n, (1 - Math.asinh(Math.tan(r)) / Math.PI) / 2 * n]; };
function go(name) { S.place = name; S.z = 13; [S.x, S.y] = project(PLACES[name], 13); }

const maps = [$('mapL'), $('mapR')];
function drawMaps() {
  maps.forEach((el, side) => {
    const w = el.clientWidth, h = el.clientHeight, x0 = S.x - w / 2, y0 = S.y - h / 2, need = new Map();
    for (let tx = Math.floor(x0 / 256); tx * 256 < x0 + w; tx++) for (let ty = Math.floor(y0 / 256); ty * 256 < y0 + h; ty++) {
      need.set(`b/${S.z}/${tx}/${ty}`, [tx, ty, `https://cyberjapandata.gsi.go.jp/xyz/pale/${S.z}/${tx}/${ty}.png`]);
      need.set(`h/${S.z}/${tx}/${ty}`, [tx, ty, D.tiles.replace('{z}', S.z).replace('{x}', tx).replace('{y}', ty)]);
    }
    el._t ??= new Map();
    for (const [k, i] of el._t) if (!need.has(k)) { i.remove(); el._t.delete(k); }
    for (const [k, [tx, ty, src]] of need) {
      let i = el._t.get(k);
      if (!i) {
        i = new Image(); i.alt = ''; i.draggable = false; i.src = src; i.className = k[0] === 'h' ? 'hz' : 'bg'; i.style.zIndex = k[0] === 'h' ? 1 : 0;
        i.onerror = () => { i.style.visibility = 'hidden'; if (k[0] === 'b') fail(el); };
        i.onload = () => el.querySelector('.msg')?.remove();
        el.append(i); el._t.set(k, i);
      }
      i.style.transform = `translate(${Math.round(tx * 256 - x0)}px,${Math.round(ty * 256 - y0)}px)`;
      if (k[0] === 'h') i.style.filter = side ? `url(#p-${S.right})` : '';
    }
    el.style.filter = S.vision === 'normal' ? '' : `url(#v-${S.vision})`;
  });
}
function fail(el) {
  if (el.querySelector('.msg') || [...el._t.values()].some(i => i.naturalWidth)) return;
  const p = document.createElement('p'); p.className = 'msg'; p.style.zIndex = 2; p.textContent = '地図を読み込めません。通信を確認して、場所を選び直してください。'; el.append(p);
}

// 深さの目盛り。0〜5mを広く、深い側は詰めて描く
function drawGauge() {
  const Y = [452, 408, 296, 222, 146, 76, 14], L = D.palettes['mlit-standard6'].colors, R = D.palettes[S.right].colors;
  const vf = S.vision === 'normal' ? '' : `filter="url(#v-${S.vision})"`;
  const mark = (p, x) => { const [, , , a, b] = D.least[p + '|' + S.vision]; const m = k => (Y[k - 1] + Y[k]) / 2; return `<path d="M${x} ${m(a)}h${x < 88 ? -9 : 9}V${m(b)}h${x < 88 ? 9 : -9}" fill="none" stroke="#10243f" stroke-width="2"/>`; };
  let s = `<g ${vf}>`;
  for (let k = 0; k < 6; k++) s += `<rect x="26" y="${Y[k + 1]}" width="34" height="${Y[k] - Y[k + 1]}" fill="${L[k]}"/><rect x="116" y="${Y[k + 1]}" width="34" height="${Y[k] - Y[k + 1]}" fill="${R[k]}"/>`;
  s += '</g>';
  ['0', '0.5', '3', '5', '10', '20'].forEach((t, k) => { s += `<path d="M26 ${Y[k]}h40M110 ${Y[k]}h40" stroke="#10243f" stroke-width="${t === '3' ? 2.5 : 1}"/><text x="88" y="${Y[k] + 4}" text-anchor="middle">${t}m</text>`; });
  s += `<path d="M26 14V452H60V14M116 14V452H150V14" fill="none" stroke="#10243f" stroke-width="1.5"/>`;
  s += `<text x="88" y="${(Y[1] + Y[2]) / 2 + 4}" text-anchor="middle">1階</text><text x="88" y="${(Y[2] + Y[3]) / 2 + 4}" text-anchor="middle">2階</text>`;
  $('gauge').innerHTML = s + mark('mlit-standard6', 24) + mark(S.right, 152);
}
function drawFinding() {
  const one = (p, name) => { const [d, a, b] = D.least[p + '|' + S.vision]; return `<div><p>${name}で最も見分けにくい組</p><p><b>${d.toFixed(1)}</b>${a}と${b}</p></div>`; };
  $('rightName').textContent = S.right === 'proposal-a' ? '提案配色A' : '提案配色B';
  $('finding').innerHTML = one('mlit-standard6', '国の標準配色') + one(S.right, S.right === 'proposal-a' ? '提案配色A' : '提案配色B');
}
function draw() { drawMaps(); drawGauge(); drawFinding(); }

function radios(id, items, key, then) {
  $(id).insertAdjacentHTML('beforeend', items.map(([v, t]) => `<label><input type="radio" name="${id}" value="${v}" ${S[key] === v ? 'checked' : ''}><span>${t}</span></label>`).join(''));
  $(id).addEventListener('change', e => { S[key] = e.target.value; then?.(e.target.value); draw(); });
}
radios('vision', D.visions.map(v => [v.id, v.label.replace('（2色覚）', '')]), 'vision');
radios('right', [['proposal-a', '提案A'], ['proposal-b', '提案B']], 'right');
radios('place', Object.keys(PLACES).map(p => [p, p]), 'place', go);

function zoom(d) { const z = Math.min(17, Math.max(9, S.z + d)), r = 2 ** (z - S.z); S.x *= r; S.y *= r; S.z = z; $('in').disabled = z === 17; $('outz').disabled = z === 9; drawMaps(); }
$('in').onclick = () => zoom(1); $('outz').onclick = () => zoom(-1);
maps.forEach(el => {
  let p = null;
  el.addEventListener('pointerdown', e => { p = [e.clientX, e.clientY]; el.setPointerCapture(e.pointerId); });
  el.addEventListener('pointermove', e => { if (!p) return; S.x -= e.clientX - p[0]; S.y -= e.clientY - p[1]; p = [e.clientX, e.clientY]; drawMaps(); });
  for (const t of ['pointerup', 'pointercancel']) el.addEventListener(t, () => { p = null; });
});
addEventListener('resize', drawMaps);
go(S.place); draw();
