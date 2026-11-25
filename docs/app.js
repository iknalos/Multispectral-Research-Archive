'use strict';
/* Multispectral Research Archive — static client. Data lives in docs/data (rebuilt daily by GitHub Actions). */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = n => (n ?? 0).toLocaleString('en-US');
const store = {
  get(k, d) { try { const v = localStorage.getItem('msa_' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('msa_' + k, JSON.stringify(v)); } catch (e) { } },
};
const REPO = 'https://github.com/iknalos/Multispectral-Research-Archive';
const PL = { s: 'Satellite', a: 'Airborne', u: 'Drone', c: 'Close-range', m: 'Microscope', p: 'Smartphone' };
const KIND = { m: 'Multispectral', h: 'Hyperspectral', t: 'RGB-thermal' };
const SR = { u: 'UV', v: 'VIS', n: 'NIR', s: 'SWIR', t: 'Thermal' };
const STATUS = { todo: 'To test', doing: 'Testing', done: 'Tested', no: 'Not possible' };
// white reference, read from the abstract: f = reference-free, i = light handled automatically, u = uses a reference
const REF = { f: 'Reference-free', i: 'Light handled automatically', u: 'Uses a reference' };
const REF_TIP = {
  f: 'Nothing to set up by hand: the abstract says the data were used raw or uncalibrated, or that no white/dark reference, panel or calibration was needed. An onboard light sensor is allowed.',
  i: 'No reference stated. The light is handled by software (illumination-invariant features, light estimated from the image) or by an onboard light sensor such as a DLS.',
  u: 'The abstract says it used something you have to capture: white, grey or dark reference, panel, Spectralon, PTFE, paraffin, flat-field, empirical-line targets, an ambient-light frame or a separate sunlight measurement',
};
const REF_FILTER = { f: 'Reference-free only', fi: 'Reference-free + light handled automatically', nu: 'Hide papers that use a reference', u: 'Only papers that use a reference' };
function refMatch(r, want) {
  const v = r.rf || '';
  if (!want) return true;
  if (want === 'f') return v === 'f';
  if (want === 'fi') return v === 'f' || v === 'i';
  if (want === 'nu') return v !== 'u';
  if (want === 'u') return v === 'u';
  return true;
}
let countryName = c => c;
try { const dn = new Intl.DisplayNames(['en'], { type: 'region' }); countryName = c => { try { return dn.of(c) || c; } catch (e) { return c; } }; } catch (e) { }

let M = null;           // manifest
let INST = {};          // instrument key -> meta
const cache = {};
function getJSON(path) {
  if (!cache[path]) {
    const v = M ? '?v=' + encodeURIComponent(M.updated) : '?t=' + Date.now();
    cache[path] = fetch('data/' + path + v).then(r => { if (!r.ok) throw new Error(r.status + ' ' + path); return r.json(); })
      .catch(e => { delete cache[path]; throw e; });
  }
  return cache[path];
}
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove('show'), 2200); }
const area = i => M.areas[i];
const areaBySlug = s => M.areas.find(a => a.slug === s);

/* ---------------- camera fit (camera range is stored only in this browser) ---------------- */
function camRange() { return store.get('cam', null); }
function fit(r) {
  const cam = camRange();
  if (!cam) return null;
  if (r.pl && /^[sa]+$/.test(r.pl)) return 'out';
  if (r.nm && r.nm.length) {
    let span = 0, inside = 0;
    for (const [lo, hi0] of r.nm) {
      const hi = Math.max(hi0, lo + 10);
      span += hi - lo;
      inside += Math.max(0, Math.min(hi, cam.hi) - Math.max(lo, cam.lo));
    }
    const f = inside / span;
    return f >= 0.5 ? 'yes' : f >= 0.2 ? 'part' : 'out';
  }
  if (r.sr && /[st]/.test(r.sr)) return /[vn]/.test(r.sr) ? 'part' : 'out';
  return 'unk';
}

/* ---------------- test list ---------------- */
function tests() { return store.get('tests', {}); }
function setTests(t) { store.set('tests', t); updateTestCount(); }
function updateTestCount() { const n = Object.keys(tests()).length; $('#testCount').textContent = n || ''; }
function toggleTest(r) {
  const t = tests();
  if (t[r.i]) { delete t[r.i]; toast('Removed from test list'); }
  else { t[r.i] = { t: r.t, u: r.u, d: r.d, v: r.v, a: r.a, nm: r.nm || null, A: r.A || [], added: new Date().toISOString().slice(0, 10), status: 'todo', note: '' }; toast('Added to your test list'); }
  setTests(t);
}

/* ---------------- small charts ---------------- */
function spark(years, w = 120, h = 28, from = 2005) {
  const now = new Date().getFullYear();
  const ys = []; for (let y = from; y <= now; y++) ys.push(years[y] || 0);
  const max = Math.max(1, ...ys);
  const bw = w / ys.length;
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${ys.map((v, i) =>
    `<rect x="${(i * bw + .5).toFixed(1)}" y="${(h - (v / max) * h).toFixed(1)}" width="${Math.max(1, bw - 1).toFixed(1)}" height="${((v / max) * h).toFixed(1)}" rx="1" fill="var(--accent)" opacity="${i === ys.length - 1 ? .35 : .75}"/>`).join('')}</svg>`;
}
function yearBars(rows, st, onPick) {
  const now = new Date().getFullYear();
  const c = {}; for (const r of rows) { const y = +((r.d || '').slice(0, 4)); if (y) c[y] = (c[y] || 0) + 1; }
  const keys = Object.keys(c).map(Number).filter(y => y >= 1995 && y <= now + 1);
  if (!keys.length) return '';
  const from = Math.max(1995, Math.min(...keys)), to = Math.max(...keys);
  const max = Math.max(1, ...keys.map(y => c[y]));
  let html = '<div class="yearbars">';
  for (let y = from; y <= to; y++) html += `<button title="${y}: ${fmt(c[y] || 0)} papers" data-year="${y}" class="${st.y0 === y && st.y1 === y ? 'on' : ''}" style="height:${Math.max(2, (c[y] || 0) / max * 100)}%"></button>`;
  html += `</div><div class="yearaxis"><span>${from}</span><span>click a bar to filter by year</span><span>${to}</span></div>`;
  return html;
}

/* ---------------- paper rendering ---------------- */
function nmText(nm) {
  if (!nm || !nm.length) return '';
  const ranges = nm.filter(([a, b]) => b > a).slice(0, 2).map(([a, b]) => `${a}–${b} nm`);
  const singles = nm.filter(([a, b]) => a === b).map(([a]) => a);
  if (singles.length) ranges.push(singles.slice(0, 4).join(', ') + (singles.length > 4 ? '…' : '') + ' nm');
  return ranges.join(' · ');
}
function paperHTML(r, o = {}) {
  const tags = [];
  const f = fit(r);
  if (f === 'yes') tags.push('<span class="badge fit-y" title="Stated wavelengths fall inside your camera range">Fits my camera</span>');
  else if (f === 'part') tags.push('<span class="badge fit-p" title="Part of the stated wavelengths is inside your camera range">Partly fits</span>');
  if (r.pl) for (const c of r.pl) tags.push(`<span class="badge">${PL[c]}</span>`);
  if (r.k) for (const c of r.k) tags.push(`<span class="badge${c === 't' ? ' warn' : ''}">${KIND[c]}</span>`);
  const nm = nmText(r.nm); if (nm) tags.push(`<span class="badge acc" title="Wavelengths mentioned in the abstract">${nm}</span>`);
  else if (r.sr) tags.push(`<span class="badge acc">${[...r.sr].map(c => SR[c]).join(' + ')}</span>`);
  if (r.cam) for (const k of r.cam.slice(0, 3)) if (INST[k]) tags.push(`<a class="badge" href="#/inst/${k}">${esc(INST[k].name)}</a>`);
  if (r.e) tags.push('<span class="badge vio">RGB comparison</span>');
  if (r.rf) tags.push(`<span class="badge ref-${r.rf}" title="${esc(REF_TIP[r.rf])}">${REF[r.rf]}</span>`);
  if (r.pre) tags.push('<span class="badge">Preprint</span>');
  if (r.rev) tags.push('<span class="badge">Review</span>');
  if (o.areas && r.A) for (const i of r.A.slice(0, 3)) tags.push(`<a class="badge" href="#/area/${area(i).slug}">${esc(area(i).name)}</a>`);
  const saved = !!tests()[r.i];
  const by = [r.a ? esc(r.a) : '', r.v ? `<span class="v">${esc(r.v)}</span>` : ''].filter(Boolean).join(' · ');
  const date = (r.d || '').slice(0, 10);
  return `<article class="paper" data-id="${esc(r.i)}">
    <a class="tt" href="${esc(r.u)}" target="_blank" rel="noopener">${esc(r.t)}</a>
    <div class="side"><span>${o.newsDate ? esc(r.nd || date) : esc(date)}</span>${r.c ? `<span title="Citations (OpenAlex)">${fmt(r.c)} cited</span>` : ''}</div>
    ${by ? `<div class="by">${by}</div>` : ''}
    ${tags.length ? `<div class="tags">${tags.join('')}</div>` : ''}
    ${o.ev && r.ev ? `<div class="ev">“${esc(r.ev)}”</div>` : ''}
    ${r.rs && (r.rf === 'f' || o.refq) ? `<div class="ev rf rf-${r.rf}"><b>${REF[r.rf]}:</b> “${esc(r.rs)}”</div>` : ''}
    ${o.snip && r.s ? `<div class="snip">${esc(r.s)}${r.s.length >= 300 ? '…' : ''}</div>` : ''}
    <div class="acts">
      ${r.o || r.s ? '<button class="btn" data-act="abs">Abstract</button>' : ''}
      ${r.p ? `<a class="btn" href="${esc(r.p)}" target="_blank" rel="noopener">PDF</a>` : ''}
      <button class="btn${saved ? ' on' : ''}" data-act="test">${saved ? '✓ In test list' : '+ Test on my camera'}</button>
    </div>
  </article>`;
}
const ROWS = new Map(); // id -> row, for button handlers
async function showAbstract(art, r) {
  const ex = $('.abs', art);
  if (ex) { ex.remove(); return; }
  const box = document.createElement('div'); box.className = 'abs'; box.textContent = 'Loading abstract…';
  $('.acts', art).before(box);
  try {
    if (!r.o) throw 0;
    const w = await fetch(`https://api.openalex.org/works/${r.o}?select=abstract_inverted_index`).then(x => x.json());
    const inv = w.abstract_inverted_index; if (!inv) throw 0;
    const pos = []; for (const [word, idx] of Object.entries(inv)) for (const i of idx) pos[i] = word;
    box.textContent = pos.filter(Boolean).join(' ');
  } catch (e) {
    box.textContent = r.s ? r.s + '…' : 'No abstract available here. Open the paper to read it.';
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return;
  const art = b.closest('.paper'); if (!art) return;
  const r = ROWS.get(art.dataset.id); if (!r) return;
  if (b.dataset.act === 'abs') showAbstract(art, r);
  if (b.dataset.act === 'test') { toggleTest(r); const s = !!tests()[r.i]; b.classList.toggle('on', s); b.textContent = s ? '✓ In test list' : '+ Test on my camera'; }
});

/* ---------------- search query: words AND, "exact phrase", -exclude, a OR b ---------------- */
function parseQuery(q) {
  const out = { all: [], none: [], any: [] };
  const toks = [];
  (q || '').toLowerCase().replace(/(-?)"([^"]+)"|(\S+)/g, (m, neg, phrase, word) => { toks.push(phrase ? (neg ? '-' : '') + '"' + phrase : word); return ''; });
  for (let i = 0; i < toks.length; i++) {
    let t = toks[i];
    if (t === 'or') continue;
    const neg = t.startsWith('-') && t.length > 1;
    if (neg) t = t.slice(1);
    t = t.replace(/^"/, '');
    if (!t) continue;
    if (!neg && (toks[i + 1] === 'or' || toks[i - 1] === 'or')) { out.any.push(t); continue; }
    (neg ? out.none : out.all).push(t);
  }
  return out;
}
function matchQuery(text, pq) {
  if (pq.all.some(t => !text.includes(t))) return false;
  if (pq.none.some(t => text.includes(t))) return false;
  if (pq.any.length && !pq.any.some(t => text.includes(t))) return false;
  return true;
}

/* ---------------- filterable list (used by area, camera, search, evidence) ---------------- */
function listView(el, rows, opt = {}) {
  const st = Object.assign({ q: '', fld: 'all', y0: 0, y1: 0, pl: new Set(), k: '', cc: '', pdf: false, rgb: false, fit: false, ref: '', sort: opt.sort || 'new', area: '', shown: 60 }, opt.state || {});
  if (!REF_FILTER[st.ref]) st.ref = '';
  const refCount = { f: 0, i: 0, u: 0 }; for (const r of rows) if (r.rf) refCount[r.rf]++;
  const refN = { f: refCount.f, fi: refCount.f + refCount.i, nu: rows.length - refCount.u, u: refCount.u };
  for (const r of rows) ROWS.set(r.i, r);
  const cam = camRange();
  const now = new Date().getFullYear();
  const areaOpts = opt.areaSelect ? (() => {
    const c = {}; for (const r of rows) for (const i of (r.A || [])) c[i] = (c[i] || 0) + 1;
    return Object.entries(c).sort((a, b) => b[1] - a[1]).map(([i, n]) => `<option value="${i}">${esc(area(i).name)} (${fmt(n)})</option>`).join('');
  })() : '';
  const ccCount = {}; for (const r of rows) if (r.cc) for (const c of r.cc.split(',')) ccCount[c] = (ccCount[c] || 0) + 1;
  const ccOpts = Object.entries(ccCount).sort((a, b) => b[1] - a[1]).map(([c, n]) => `<option value="${c}">${esc(countryName(c))} (${fmt(n)})</option>`).join('');
  let yMin = now, yMax = 0;
  for (const r of rows) { const y = +(r.d || '').slice(0, 4); if (y >= 1960 && y <= now + 1) { if (y < yMin) yMin = y; if (y > yMax) yMax = y; } }
  if (!yMax) yMax = now;
  const yOpts = sel => { let h = ''; for (let y = yMax; y >= yMin; y--) h += `<option value="${y}"${sel === y ? ' selected' : ''}>${y}</option>`; return h; };
  el.innerHTML = `
    ${opt.bars !== false ? `<div class="bars"></div>` : ''}
    <div class="filters">
      <form class="sbox" role="search">
        <input type="search" class="f-q" placeholder="${esc(opt.placeholder || 'Search these papers, e.g. apple bruise')}" value="${esc(st.q)}" aria-label="Search words">
        <select class="f-fld" aria-label="Search in"><option value="all">All fields</option><option value="t">Title</option><option value="a">Authors</option><option value="v">Journal</option></select>
        <button type="submit" class="btn primary sbtn">Search</button>
      </form>
      <button type="button" class="btn f-adv" aria-expanded="false">More filters</button>
      <select class="f-sort" aria-label="Sort"><option value="new">Newest first</option><option value="old">Oldest first</option><option value="cited">Most cited</option><option value="trend">Most cited per year</option></select>
      <div class="adv">
        <div class="frow">
          ${opt.areaSelect ? `<label class="fl">Area <select class="f-area"><option value="">All areas</option>${areaOpts}</select></label>` : ''}
          <label class="fl">From <select class="f-y0"><option value="">any year</option>${yOpts(st.y0)}</select></label>
          <label class="fl">to <select class="f-y1"><option value="">any year</option>${yOpts(st.y1)}</select></label>
          ${ccOpts ? `<label class="fl">Country <select class="f-cc"><option value="">Any country</option>${ccOpts}</select></label>` : ''}
          <label class="fl">Type <select class="f-k"><option value="">Multi + hyperspectral</option><option value="m">Multispectral</option><option value="h">Hyperspectral</option><option value="t">RGB-thermal</option></select></label>
          <label class="fl" title="Read from the abstract. Reference-free: data used raw or uncalibrated, no white/dark reference, panel or separate sunlight measurement (onboard sensors are fine).">White reference <select class="f-ref"><option value="">Any</option>${Object.entries(REF_FILTER).map(([v, n]) => `<option value="${v}">${n} (${fmt(refN[v])})</option>`).join('')}</select></label>
        </div>
        <div class="frow">
          <div class="seg f-pl" title="Platform">${Object.entries(PL).map(([c, n]) => `<button type="button" data-v="${c}">${n}</button>`).join('')}</div>
          <label class="tog"><input type="checkbox" class="f-fit"> Fits my camera</label>
          <label class="tog"><input type="checkbox" class="f-rgb"> RGB comparison</label>
          ${opt.noPdf ? '' : '<label class="tog"><input type="checkbox" class="f-pdf"> Free PDF</label>'}
        </div>
        <div class="hint">White reference is read from the abstract only: “Reference-free” means the abstract says the data were used raw or uncalibrated, or that no white or dark reference, panel or separate sunlight measurement was needed (an onboard light sensor is fine). Most abstracts do not say, so check the paper.</div>
        <div class="hint">Search tips: every word must match · <code>"early detection"</code> exact phrase · <code>-satellite</code> leave a word out · <code>apple OR pear</code> either word</div>
      </div>
    </div>
    <div class="count-line"></div><div class="list"></div><div class="more"></div>`;
  const q = $('.f-q', el), sortSel = $('.f-sort', el), adv = $('.adv', el), advBtn = $('.f-adv', el);
  sortSel.value = st.sort; $('.f-fld', el).value = st.fld;
  if (st.k) $('.f-k', el).value = st.k;
  if (st.fit) $('.f-fit', el).checked = true;
  if (st.rgb) $('.f-rgb', el).checked = true;
  $('.f-ref', el).value = st.ref;
  const openAdv = o => { adv.classList.toggle('open', o); advBtn.setAttribute('aria-expanded', o); advBtn.classList.toggle('on', o); store.set('adv', o); };
  openAdv(!!store.get('adv', false) || !!(st.y0 || st.cc || st.k || st.pl.size || st.fit || st.rgb || st.pdf || st.ref));
  advBtn.onclick = () => openAdv(!adv.classList.contains('open'));
  for (const r of rows) if (r._s === undefined) { r._t = (r.t || '').toLowerCase(); r._a = (r.a || '').toLowerCase(); r._v = (r.v || '').toLowerCase(); r._s = r._t + ' ' + r._a + ' ' + r._v; }
  function filtered() {
    const pq = parseQuery(st.q);
    const hasQ = pq.all.length || pq.none.length || pq.any.length;
    const key = { all: '_s', t: '_t', a: '_a', v: '_v' }[st.fld] || '_s';
    const plv = [...st.pl];
    const out = rows.filter(r => {
      if (hasQ && !matchQuery(r[key], pq)) return false;
      if (st.y0 || st.y1) { const y = +(r.d || '').slice(0, 4); if ((st.y0 && y < st.y0) || (st.y1 && y > st.y1)) return false; }
      if (plv.length && !(r.pl && plv.some(c => r.pl.includes(c)))) return false;
      if (st.k && !(r.k || '').includes(st.k)) return false;
      if (st.cc && !(r.cc && r.cc.split(',').includes(st.cc))) return false;
      if (st.pdf && !r.p) return false;
      if (st.rgb && !r.e) return false;
      if (st.ref && !refMatch(r, st.ref)) return false;
      if (st.area !== '' && !(r.A || []).includes(+st.area)) return false;
      if (st.fit) { const f = fit(r); if (!(f === 'yes' || f === 'part')) return false; }
      return true;
    });
    const yr = r => +(r.d || '').slice(0, 4) || now;
    if (st.sort === 'cited') out.sort((a, b) => (b.c || 0) - (a.c || 0));
    else if (st.sort === 'trend') out.sort((a, b) => (b.c || 0) / (now - yr(b) + 1) - (a.c || 0) / (now - yr(a) + 1));
    else if (st.sort === 'old') out.sort((a, b) => (a.d || '9').localeCompare(b.d || '9'));
    else out.sort((a, b) => (b.d || '').localeCompare(a.d || ''));
    return out;
  }
  function render(resetShown) {
    if (resetShown) st.shown = 60;
    const out = filtered();
    if (opt.bars !== false) {
      $('.bars', el).innerHTML = yearBars(rows, st);
      $$('.yearbars button', el).forEach(b => b.onclick = () => {
        const y = +b.dataset.year;
        if (st.y0 === y && st.y1 === y) { st.y0 = st.y1 = 0; } else { st.y0 = st.y1 = y; }
        $('.f-y0', el).value = st.y0 || ''; $('.f-y1', el).value = st.y1 || ''; render(true);
      });
    }
    const yearTxt = st.y0 && st.y1 ? (st.y0 === st.y1 ? `${st.y0}` : `${st.y0}–${st.y1}`) : st.y0 ? `from ${st.y0}` : st.y1 ? `to ${st.y1}` : '';
    const fldTxt = { t: ' in titles', a: ' in authors', v: ' in journals' }[st.fld] || '';
    const filt = [st.q && `“${st.q}”${fldTxt}`, st.area !== '' && area(st.area).name, yearTxt, st.cc && countryName(st.cc), st.pl.size && [...st.pl].map(c => PL[c]).join('/'), st.k && KIND[st.k], st.fit && 'fits my camera', st.rgb && 'RGB comparison', st.ref && REF_FILTER[st.ref].toLowerCase(), st.pdf && 'free PDF'].filter(Boolean);
    $('.count-line', el).innerHTML = `<b>${fmt(out.length)}</b> of ${fmt(rows.length)} papers${filt.length ? ' · ' + esc(filt.join(' · ')) + ' · <a href="#" class="f-clear">clear all</a>' : ''}`;
    const fc = $('.f-clear', el); if (fc) fc.onclick = e => { e.preventDefault(); listView(el, rows, Object.assign({}, opt, { state: { sort: st.sort } })); };
    const po = Object.assign({}, opt, { refq: !!st.ref });
    $('.list', el).innerHTML = out.length ? out.slice(0, st.shown).map(r => paperHTML(r, po)).join('') : '<div class="empty">No papers match. Try fewer words, another field, or clear the filters.</div>';
    $('.more', el).innerHTML = out.length > st.shown ? `<button class="btn primary">Show ${fmt(Math.min(100, out.length - st.shown))} more</button>` : '';
    const mb = $('.more button', el); if (mb) mb.onclick = () => { st.shown += 100; render(false); };
  }
  // typing filters as you go; the Search button / Enter applies at once and jumps to the results
  let tq; q.oninput = () => { clearTimeout(tq); tq = setTimeout(() => { st.q = q.value.trim(); render(true); }, 300); };
  $('.sbox', el).onsubmit = e => {
    e.preventDefault(); clearTimeout(tq); st.q = q.value.trim(); st.fld = $('.f-fld', el).value; render(true);
    $('.count-line', el).scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };
  $('.f-fld', el).onchange = e => { st.fld = e.target.value; if (st.q) render(true); };
  $$('.f-pl button', el).forEach(b => b.onclick = () => { const v = b.dataset.v; st.pl.has(v) ? st.pl.delete(v) : st.pl.add(v); b.classList.toggle('on', st.pl.has(v)); render(true); });
  $('.f-k', el).onchange = e => { st.k = e.target.value; render(true); };
  $('.f-y0', el).onchange = e => { st.y0 = +e.target.value || 0; render(true); };
  $('.f-y1', el).onchange = e => { st.y1 = +e.target.value || 0; render(true); };
  const ccSel = $('.f-cc', el); if (ccSel) { ccSel.value = st.cc; ccSel.onchange = e => { st.cc = e.target.value; render(true); }; }
  const fitBox = $('.f-fit', el);
  fitBox.onchange = e => {
    if (!camRange()) { e.target.checked = false; toast('Set your camera range first (My test list page)'); location.hash = '#/tests'; return; }
    st.fit = e.target.checked; e.target.parentElement.classList.toggle('on', st.fit); render(true);
  };
  if (!cam) fitBox.parentElement.title = 'Set your camera wavelength range on the My test list page first';
  $('.f-rgb', el).onchange = e => { st.rgb = e.target.checked; e.target.parentElement.classList.toggle('on', st.rgb); render(true); };
  const pdfBox = $('.f-pdf', el); if (pdfBox) pdfBox.onchange = e => { st.pdf = e.target.checked; e.target.parentElement.classList.toggle('on', st.pdf); render(true); };
  $('.f-ref', el).onchange = e => { st.ref = e.target.value; render(true); };
  sortSel.onchange = e => { st.sort = e.target.value; render(true); };
  const as = $('.f-area', el); if (as) { as.value = st.area; as.onchange = e => { st.area = e.target.value; render(true); }; }
  render(true);
}

/* ---------------- pages ---------------- */
const app = () => $('#app');

function areaCard(a) {
  return `<a class="card" href="#/area/${a.slug}">
    <div class="top-row"><h3>${esc(a.name)}</h3><span class="n">${fmt(a.n)}</span></div>
    <p>${esc(a.desc)}</p>
    <div class="meta">${spark(a.y)}<span>${a.new30 ? `<span class="badge new">+${fmt(a.new30)} this month</span>` : ''}</span></div>
  </a>`;
}
function areaGrid() {
  return M.groups.map(([g, gname]) => {
    const as = M.areas.filter(a => a.g === g && a.n > 0).sort((a, b) => b.n - a.n);
    return as.length ? `<div class="group-h">${esc(gname)}</div><div class="grid">${as.map(areaCard).join('')}</div>` : '';
  }).join('');
}

async function home() {
  const recent = await getJSON('recent.json').catch(() => []);
  for (const r of recent) ROWS.set(r.i, r);
  const d7 = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
  const week = recent.filter(r => (r.nd || '') >= d7);
  const pick = (week.length ? week : recent).slice().sort((a, b) => (b.e || 0) - (a.e || 0) || ((b.pl || '').includes('c') - (a.pl || '').includes('c')) || (b.nd || '').localeCompare(a.nd || '')).slice(0, 6);
  app().innerHTML = `
    <section class="hero">
      <div>
        <h1>Multispectral and hyperspectral imaging research, sorted by what it is used for</h1>
        <p>Every day this archive pulls new papers from OpenAlex, arXiv, Europe PMC and Crossref. It tags each one by application, platform, wavelengths and camera, and keeps track of the labs doing the work. Use it to find what spectral cameras can do that RGB cameras cannot, and ideas worth testing on your own camera.</p>
      </div>
      <div class="stats">
        <a class="stat" href="#/areas"><b>${fmt(M.total)}</b><span>papers in ${M.areas.filter(a => a.n).length} areas</span></a>
        <a class="stat" href="#/new"><b>${fmt(M.new7)}</b><span>new in the last 7 days</span></a>
        <a class="stat" href="#/evidence"><b>${fmt(M.rgb)}</b><span>papers comparing RGB with spectral</span></a>
        <a class="stat" href="#/labs"><b>${fmt(M.labs)}</b><span>curated labs · ${fmt(M.institutions)} active institutions</span></a>
      </div>
    </section>
    ${M.ref ? `<a class="card refcard" href="#/reference"><span><b>${fmt(M.ref.f)} reference-free studies</b> worked straight from the camera data: no white or dark reference, panel or separate sunlight measurement to capture. ${fmt(M.ref.i)} more handle the light automatically.</span><span class="go">See them →</span></a>` : ''}
    <div class="section-h"><h2>New this week</h2><a href="#/new">All new papers →</a></div>
    <div class="list">${pick.length ? pick.map(r => paperHTML(r, { areas: true })).join('') : '<div class="empty">No new papers yet today.</div>'}</div>
    <div class="section-h"><h2>Application areas</h2><span class="muted">Papers per year since 2005 · click an area for the full list</span></div>
    ${areaGrid()}
    <div class="section-h"><h2>Spectral imaging papers per year</h2><span class="muted">all areas</span></div>
    <div class="card">${spark(M.years, 1100, 90, 1995).replace('width="1100"', 'width="100%" preserveAspectRatio="none"')}<div class="yearaxis"><span>1995</span><span>${new Date().getFullYear()}</span></div></div>`;
}

function areasPage() {
  const now = new Date().getFullYear(), ly = now - 1;
  const rows = M.areas.filter(a => a.n).map(a => {
    const recent = a.y[ly] || 0, before = a.y[ly - 3] || 0;
    return { ...a, ly: recent, growth: before >= 20 ? (recent / before - 1) : null, closeShare: a.n ? a.close / a.n : 0 };
  });
  let sort = 'n';
  const groupName = Object.fromEntries(M.groups);
  function draw() {
    const s = rows.slice().sort((a, b) => sort === 'name' ? a.name.localeCompare(b.name) : (b[sort] ?? -1e9) - (a[sort] ?? -1e9));
    $('#atab').innerHTML = `<table class="t"><thead><tr>
      <th data-s="name">Area</th><th data-s="g">Group</th><th data-s="n" class="num">Papers</th><th data-s="ly" class="num">${ly}</th>
      <th data-s="growth" class="num" title="${ly} vs ${ly - 3}">3-yr growth</th><th data-s="closeShare" class="num">Close-range</th><th data-s="rgb" class="num">RGB comparisons</th><th>Trend</th></tr></thead><tbody>
      ${s.map(a => `<tr><td><a href="#/area/${a.slug}">${esc(a.name)}</a></td><td class="muted">${esc(groupName[a.g])}</td><td class="num">${fmt(a.n)}</td><td class="num">${fmt(a.ly)}</td>
        <td class="num">${a.growth == null ? '–' : (a.growth >= 0 ? '+' : '') + Math.round(a.growth * 100) + '%'}</td><td class="num">${Math.round(a.closeShare * 100)}%</td><td class="num">${fmt(a.rgb)}</td><td>${spark(a.y, 90, 20, 2010)}</td></tr>`).join('')}
      </tbody></table>`;
    $$('#atab th[data-s]').forEach(th => th.onclick = () => { sort = th.dataset.s; draw(); });
  }
  app().innerHTML = `<div class="page-h"><h1>Application areas</h1><p>Every paper is tagged with up to six areas from its title, abstract and keywords. Click a column to sort; growth compares ${ly} with ${ly - 3}.</p></div><div id="atab"></div>
    <div class="section-h"><h2>Browse by group</h2></div>${areaGrid()}`;
  draw();
}

async function areaPage([slug]) {
  const a = areaBySlug(slug);
  if (!a) return notFound();
  app().innerHTML = `<div class="page-h"><div class="crumbs"><a href="#/areas">Areas</a> / ${esc(M.groups.find(g => g[0] === a.g)[1])}</div>
    <h1>${esc(a.name)}</h1><p>${esc(a.desc)}</p>
    <div class="kpis"><span class="kpi"><b>${fmt(a.n)}</b> papers</span><span class="kpi"><b>${fmt(a.new30)}</b> new this month</span>
    <span class="kpi"><b>${fmt(a.close)}</b> close-range / lab</span><span class="kpi"><b>${fmt(a.rgb)}</b> compare with RGB</span>
    ${a.rff || a.rfi ? `<span class="kpi"><b>${fmt(a.rff || 0)}</b> reference-free · <b>${fmt(a.rfi || 0)}</b> light handled automatically</span>` : ''}
    ${a.cams.length ? `<span class="kpi">Cameras: ${a.cams.map(([k, n]) => INST[k] ? `<a href="#/inst/${k}">${esc(INST[k].name)}</a> (${n})` : '').join(', ')}</span>` : ''}</div></div>
    <div id="lv"><div class="loading">Loading ${fmt(a.n)} papers…</div></div>`;
  const rows = await getJSON(`area/${slug}.json`);
  listView($('#lv'), rows, { ev: true, placeholder: `Search within ${a.name}` });
}

async function newsPage(_, params) {
  const recent = await getJSON('recent.json').catch(() => []);
  for (const r of recent) ROWS.set(r.i, r);
  let days = +(params.get('days') || 7), ar = params.get('area') || '', onlyFit = false;
  const counts = {}; for (const r of recent) for (const i of (r.A || [])) counts[i] = (counts[i] || 0) + 1;
  app().innerHTML = `<div class="page-h"><h1>What's new</h1><p>Papers published or added in the last 30 days, newest first. Tick “Fits my camera” to see what you could reproduce.</p></div>
    <div class="filters">
      <form class="sbox" id="nsf" role="search"><input type="search" id="nq" placeholder="Search new papers, e.g. disease OR infection" aria-label="Search new papers"><button type="submit" class="btn primary sbtn">Search</button></form>
      <div class="seg" id="nd"><button data-v="1">Today</button><button data-v="7">7 days</button><button data-v="30">30 days</button></div>
      <select id="na"><option value="">All areas</option>${Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([i, n]) => `<option value="${i}">${esc(area(i).name)} (${n})</option>`).join('')}</select>
      <select id="nr" aria-label="White reference"><option value="">White reference: any</option>${Object.entries(REF_FILTER).map(([v, n]) => `<option value="${v}">${n}</option>`).join('')}</select>
      <label class="tog"><input type="checkbox" id="nf"> Fits my camera</label>
      <label class="tog"><input type="checkbox" id="nc"> Close-range only</label>
    </div><div id="nl"></div>`;
  let close = false, nq = '', nr = REF_FILTER[params.get('ref')] ? params.get('ref') : '';
  for (const r of recent) r._n = [r.t, r.a, r.v, r.s].join(' ').toLowerCase();
  function draw() {
    $$('#nd button').forEach(b => b.classList.toggle('on', +b.dataset.v === days));
    const from = new Date(Date.now() - days * 864e5).toISOString().slice(0, 10);
    const pq = parseQuery(nq);
    const rows = recent.filter(r => (r.nd || '') >= from && (ar === '' || (r.A || []).includes(+ar)) && (!close || /[cmp]/.test(r.pl || '')) && (!onlyFit || ['yes', 'part'].includes(fit(r))) && refMatch(r, nr) && matchQuery(r._n, pq));
    let html = `<div class="count-line"><b>${fmt(rows.length)}</b> papers</div>`, last = '';
    for (const r of rows) {
      if (r.nd !== last) { last = r.nd; html += `<div class="group-h">${new Date(r.nd + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}</div>`; }
      html += paperHTML(r, { areas: true, snip: true, refq: !!nr });
    }
    $('#nl').innerHTML = rows.length ? `<div class="list">${html}</div>` : '<div class="empty">Nothing in this window yet.</div>';
  }
  $$('#nd button').forEach(b => b.onclick = () => { days = +b.dataset.v; draw(); });
  $('#na').value = ar; $('#na').onchange = e => { ar = e.target.value; draw(); };
  $('#nf').onchange = e => { if (!camRange()) { e.target.checked = false; toast('Set your camera range first'); location.hash = '#/tests'; return; } onlyFit = e.target.checked; draw(); };
  $('#nc').onchange = e => { close = e.target.checked; draw(); };
  $('#nr').value = nr; $('#nr').onchange = e => { nr = e.target.value; draw(); };
  let tn; $('#nq').oninput = e => { clearTimeout(tn); tn = setTimeout(() => { nq = e.target.value.trim(); draw(); }, 300); };
  $('#nsf').onsubmit = e => { e.preventDefault(); nq = $('#nq').value.trim(); draw(); };
  draw();
}

function pct(s) {
  if (s == null) return null;
  const m = String(s).match(/-?\d+(?:\.\d+)?/); if (!m) return null;
  let v = parseFloat(m[0]);
  if (!/%/.test(s) && v <= 1) v *= 100;
  return v >= 0 && v <= 100 ? v : null;
}
function evCard(e) {
  const a = areaBySlug(e.area);
  const rv = pct(e.rgb_result), sv = pct(e.spectral_result);
  const lowerBetter = /lower is better|error|miss rate|acer|rmse|mae/i.test((e.metric || '') + ' ' + (e.task || ''));
  const bars = rv != null && sv != null && !lowerBetter ? `<div class="vs"><span>RGB</span><div class="bar rgb"><i style="width:${rv}%"></i></div><b>${esc(e.rgb_result)}</b>
      <span>Spectral</span><div class="bar spec"><i style="width:${sv}%"></i></div><b>${esc(e.spectral_result)}</b></div>`
    : `<div class="small">${e.rgb_result ? `RGB: <b>${esc(e.rgb_result)}</b> · ` : ''}Spectral: <b>${esc(e.spectral_result || '–')}</b></div>`;
  const p = e.paper || {};
  return `<div class="ev-card">
    <div class="tags">${a ? `<a class="badge" href="#/area/${a.slug}">${esc(a.name)}</a>` : ''}${e.in_vis_nir_400_1000 ? '<span class="badge fit-y">400–1000 nm</span>' : '<span class="badge warn">needs SWIR / thermal</span>'}${e.close_range ? '<span class="badge">Close-range</span>' : ''}${e.rgb_matched ? '<span class="badge warn">RGB matched</span>' : ''}</div>
    <div class="claim">${esc(e.claim)}</div>
    <div class="small muted">${esc(e.task || '')}${e.metric ? ' · ' + esc(e.metric) : ''}${e.wavelengths ? ' · ' + esc(e.wavelengths) : ''}</div>
    ${bars}
    ${e.quote ? `<blockquote>“${esc(e.quote)}”</blockquote>` : ''}
    <div class="src"><a href="${esc(p.url || (p.doi ? 'https://doi.org/' + p.doi : '#'))}" target="_blank" rel="noopener">${esc(p.title || 'paper')}</a> — ${esc(p.authors_short || '')} ${esc(p.venue || '')}${p.year && !String(p.venue || '').includes(String(p.year)) ? ' ' + esc(p.year) : ''}</div>
  </div>`;
}
async function evidencePage() {
  app().innerHTML = '<div class="loading">Loading…</div>';
  const ev = await getJSON('evidence.json');
  const cur = ev.curated || [];
  const wins = cur.filter(e => !e.rgb_matched), counter = cur.filter(e => e.rgb_matched);
  const vis = wins.filter(e => e.in_vis_nir_400_1000).length;
  app().innerHTML = `<div class="page-h"><h1>RGB vs spectral: the evidence</h1>
    <p>Published head-to-head comparisons where the same task was done with an RGB camera and with a multispectral or hyperspectral camera. The curated cards quote the paper's own numbers. Counter-examples where RGB was as good are kept on purpose, so the case stays honest.</p>
    <div class="kpis"><span class="kpi"><b>${wins.length}</b> curated findings</span><span class="kpi"><b>${vis}</b> use only 400–1000 nm</span><span class="kpi"><b>${counter.length}</b> counter-examples</span><span class="kpi"><b>${fmt(ev.auto.length)}</b> auto-detected comparison sentences</span></div></div>
    <div class="filters"><select id="evA"><option value="">All areas</option>${[...new Set(cur.map(e => e.area))].map(s => areaBySlug(s)).filter(Boolean).map(a => `<option value="${a.slug}">${esc(a.name)}</option>`).join('')}</select>
      <label class="tog"><input type="checkbox" id="evV"> 400–1000 nm only</label><label class="tog"><input type="checkbox" id="evC"> Close-range only</label></div>
    <div class="ev-grid" id="evg"></div>
    ${counter.length ? `<div class="section-h"><h2>Counter-examples: RGB was enough</h2></div><div class="ev-grid">${counter.map(evCard).join('')}</div>` : ''}
    <div class="section-h"><h2>All papers that compare with RGB</h2><span class="muted">sentence picked automatically from each abstract; check the paper before quoting</span></div>
    <div id="evl"></div>`;
  let fa = '', fv = false, fc = false;
  const draw = () => {
    const s = wins.filter(e => (!fa || e.area === fa) && (!fv || e.in_vis_nir_400_1000) && (!fc || e.close_range));
    $('#evg').innerHTML = s.length ? s.map(evCard).join('') : '<div class="empty">No curated findings for this filter yet.</div>';
  };
  $('#evA').onchange = e => { fa = e.target.value; draw(); };
  $('#evV').onchange = e => { fv = e.target.checked; draw(); };
  $('#evC').onchange = e => { fc = e.target.checked; draw(); };
  draw();
  listView($('#evl'), ev.auto, { ev: true, areas: true, areaSelect: true, bars: false });
}

let leafletMap = null;
async function labsPage(_, params) {
  app().innerHTML = '<div class="loading">Loading labs…</div>';
  const L = await getJSON('labs.json');
  let tab = params.get('tab') || 'curated';
  app().innerHTML = `<div class="page-h"><h1>Labs and research groups</h1>
    <p>Curated groups were researched by hand from their own websites and recent papers (what they are working on now, which cameras they use, and an idea you could try). The two ranked lists are rebuilt every day from the archive itself: who published the most spectral imaging papers in the last two years.</p>
    <div class="kpis"><span class="kpi"><b>${L.curated.length}</b> curated labs</span><span class="kpi"><b>${fmt(L.institutions.length)}</b> ranked institutions</span><span class="kpi"><b>${fmt(L.researchers.length)}</b> ranked researchers</span><span class="kpi">Top countries (2 yrs): ${L.countries.slice(0, 6).map(([c, n]) => `${esc(countryName(c))} ${fmt(n)}`).join(' · ')}</span></div></div>
    <div id="map"></div>
    <div class="tabs" id="ltabs"><button data-t="curated">Curated labs</button><button data-t="inst">Most active institutions</button><button data-t="people">Most active researchers</button></div>
    <div id="lbody"></div>
    <p class="small muted">Know a group that should be here? <a href="${REPO}/issues/new?title=Suggest+a+lab" target="_blank" rel="noopener">Suggest a lab</a>.</p>`;
  drawMap(L);
  const show = t => { tab = t; $$('#ltabs button').forEach(b => b.classList.toggle('on', b.dataset.t === t)); ({ curated: curatedLabs, inst: instTable, people: peopleTable })[t]($('#lbody'), L); };
  $$('#ltabs button').forEach(b => b.onclick = () => show(b.dataset.t));
  show(tab);
}
function drawMap(L) {
  const box = $('#map');
  if (!window.L) { box.innerHTML = '<div class="empty">Map library did not load.</div>'; return; }
  if (leafletMap) { leafletMap.remove(); leafletMap = null; }
  leafletMap = window.L.map(box, { worldCopyJump: true, scrollWheelZoom: false }).setView([30, 10], 2);
  window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 12, attribution: '&copy; OpenStreetMap contributors' }).addTo(leafletMap);
  const css = getComputedStyle(document.documentElement);
  const acc = css.getPropertyValue('--accent').trim() || '#2f5bd3', vio = css.getPropertyValue('--vio').trim() || '#6d28d9';
  const max = Math.max(1, ...L.institutions.map(i => i.n2y));
  for (const i of L.institutions.slice(0, 400)) {
    if (i.lat == null) continue;
    window.L.circleMarker([i.lat, i.lng], { radius: 3 + 9 * Math.sqrt(i.n2y / max), color: acc, weight: 1, fillOpacity: .25 })
      .bindPopup(`<b>${esc(i.name)}</b><br>${esc(i.city || '')} ${esc(countryName(i.cc || ''))}<br>${fmt(i.n2y)} papers in 2 years<br>${i.areas.slice(0, 3).map(([s]) => esc((areaBySlug(s) || {}).name || s)).join(', ')}`).addTo(leafletMap);
  }
  for (const l of L.curated) {
    if (l.lat == null || l.lng == null) continue;
    window.L.circleMarker([l.lat, l.lng], { radius: 6, color: '#fff', weight: 1.5, fillColor: vio, fillOpacity: .95 })
      .bindPopup(`<b>${esc(l.name)}</b><br>${esc(l.institution)}<br>${esc((l.pis || []).join(', '))}<br><a href="${esc(l.url)}" target="_blank" rel="noopener">Lab website</a>`).addTo(leafletMap);
  }
}
function curatedLabs(el, L) {
  const cs = [...new Set(L.curated.map(l => l.country_name || countryName(l.country)))].sort();
  const as = [...new Set(L.curated.flatMap(l => l.areas || []))].map(areaBySlug).filter(Boolean).sort((a, b) => a.name.localeCompare(b.name));
  el.innerHTML = `<div class="filters"><form class="sbox" id="lsf" role="search"><input type="search" id="lq" placeholder="Search labs, people, topics, cameras" aria-label="Search labs"><button type="submit" class="btn primary sbtn">Search</button></form>
    <select id="la"><option value="">All areas</option>${as.map(a => `<option value="${a.slug}">${esc(a.name)}</option>`).join('')}</select>
    <select id="lc"><option value="">All countries</option>${cs.map(c => `<option>${esc(c)}</option>`).join('')}</select>
    <label class="tog"><input type="checkbox" id="lr"> Close-range work</label></div><div class="count-line" id="lcnt"></div><div class="lab-grid" id="lg"></div>`;
  let q = '', fa = '', fc = '', fr = false;
  const draw = () => {
    const s = L.curated.filter(l => {
      const txt = [l.name, l.institution, l.department, (l.pis || []).join(' '), l.focus, (l.current_work || []).map(w => w.what).join(' '), (l.hardware || []).join(' ')].join(' ').toLowerCase();
      return matchQuery(txt, parseQuery(q)) && (!fa || (l.areas || []).includes(fa)) && (!fc || (l.country_name || countryName(l.country)) === fc) && (!fr || l.close_range);
    });
    $('#lcnt').innerHTML = `<b>${s.length}</b> labs`;
    $('#lg').innerHTML = s.map(l => `<div class="lab">
      <div class="tags">${(l.areas || []).slice(0, 4).map(areaBySlug).filter(Boolean).map(a => `<a class="badge" href="#/area/${a.slug}">${esc(a.name)}</a>`).join('')}</div>
      <h3><a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.name)}</a></h3>
      <div class="where">${esc(l.institution)}${l.department ? ' · ' + esc(l.department) : ''}<br>${esc(l.city || '')}${l.city ? ', ' : ''}${esc(l.country_name || countryName(l.country))} · ${esc((l.pis || []).join(', '))}</div>
      <div class="small">${esc(l.focus)}</div>
      ${(l.current_work || []).length ? `<div class="small muted">Working on now</div><ul>${l.current_work.map(w => `<li>${esc(w.what)} <span class="muted">(${esc(w.year || '')}${w.evidence_url ? `, <a href="${esc(w.evidence_url)}" target="_blank" rel="noopener">source</a>` : ''})</span></li>`).join('')}</ul>` : ''}
      ${(l.hardware || []).length ? `<div class="tags">${l.hardware.map(h => `<span class="badge acc">${esc(h)}</span>`).join('')}</div>` : ''}
      ${l.idea_for_vis_nir_camera ? `<div class="idea"><b>Idea to try:</b> ${esc(l.idea_for_vis_nir_camera)}</div>` : ''}
      ${(l.archive_papers || []).length ? `<details><summary>Latest from this group in the archive (${l.archive_papers.length})</summary><ul>${l.archive_papers.map(p => `<li><a href="${esc(p.u)}" target="_blank" rel="noopener">${esc(p.t)}</a> <span class="muted">${esc((p.d || '').slice(0, 7))}</span></li>`).join('')}</ul></details>`
        : (l.recent_paper ? `<div class="small">Recent: <a href="${esc(l.recent_paper.url)}" target="_blank" rel="noopener">${esc(l.recent_paper.title)}</a> (${esc(l.recent_paper.year || '')})</div>` : '')}
    </div>`).join('') || '<div class="empty">No labs match.</div>';
  };
  $('#lq').oninput = e => { q = e.target.value.toLowerCase().trim(); draw(); };
  $('#lsf').onsubmit = e => { e.preventDefault(); q = $('#lq').value.toLowerCase().trim(); draw(); };
  $('#la').onchange = e => { fa = e.target.value; draw(); };
  $('#lc').onchange = e => { fc = e.target.value; draw(); };
  $('#lr').onchange = e => { fr = e.target.checked; draw(); };
  draw();
}
function rankTable(el, items, kind) {
  const cs = [...new Set(items.map(i => i.cc).filter(Boolean))].sort((a, b) => countryName(a).localeCompare(countryName(b)));
  const areaSet = [...new Set(items.flatMap(i => i.areas.map(a => a[0])))].map(areaBySlug).filter(Boolean).sort((a, b) => a.name.localeCompare(b.name));
  el.innerHTML = `<div class="filters"><form class="sbox" id="rsf" role="search"><input type="search" id="rq" placeholder="Search names, institutions, people" aria-label="Search"><button type="submit" class="btn primary sbtn">Search</button></form>
    <select id="rc"><option value="">All countries</option>${cs.map(c => `<option value="${c}">${esc(countryName(c))}</option>`).join('')}</select>
    <select id="ra"><option value="">Any area</option>${areaSet.map(a => `<option value="${a.slug}">${esc(a.name)}</option>`).join('')}</select></div>
    <div class="count-line" id="rcnt"></div><div id="rt"></div><div class="more" id="rm"></div>`;
  let q = '', fc = '', fa = '', shown = 100;
  const draw = () => {
    const pq = parseQuery(q);
    const s = items.filter(i => matchQuery((i.name + ' ' + (i.inst || '') + ' ' + (i.city || '') + ' ' + (i.people || []).join(' ')).toLowerCase(), pq) && (!fc || i.cc === fc) && (!fa || i.areas.some(a => a[0] === fa)));
    $('#rcnt').innerHTML = `<b>${fmt(s.length)}</b> ${kind === 'inst' ? 'institutions' : 'researchers'} · ranked by spectral imaging papers in the last 2 years`;
    const areaChips = i => i.areas.slice(0, 3).map(([sl, n]) => { const a = areaBySlug(sl); return a ? `<a class="badge" href="#/area/${sl}">${esc(a.name)} ${n}</a>` : ''; }).join(' ');
    const recent = r => r ? `<a href="${esc(r.u)}" target="_blank" rel="noopener">${esc(r.t)}</a> <span class="muted">${esc((r.d || '').slice(0, 7))}</span>` : '';
    $('#rt').innerHTML = kind === 'inst'
      ? `<table class="t"><thead><tr><th>#</th><th>Institution</th><th>Country</th><th class="num">2 yrs</th><th class="num">All</th><th>Main areas</th><th>Most active people</th><th>Latest paper</th></tr></thead><tbody>${s.slice(0, shown).map((i, k) => `<tr>
        <td class="num">${k + 1}</td><td>${i.home ? `<a href="${esc(i.home)}" target="_blank" rel="noopener">${esc(i.name)}</a>` : esc(i.name)}<div class="small muted">${esc(i.city || '')}</div></td><td>${esc(countryName(i.cc || ''))}</td>
        <td class="num">${fmt(i.n2y)}</td><td class="num">${fmt(i.n)}</td><td>${areaChips(i)}</td><td class="small">${esc((i.people || []).slice(0, 3).join(', '))}</td><td class="small">${recent((i.recent || [])[0])}</td></tr>`).join('')}</tbody></table>`
      : `<table class="t"><thead><tr><th>#</th><th>Researcher</th><th>Institution</th><th>Country</th><th class="num">2 yrs</th><th>Main areas</th><th>Latest paper</th></tr></thead><tbody>${s.slice(0, shown).map((i, k) => `<tr>
        <td class="num">${k + 1}</td><td><a href="https://openalex.org/${esc(i.id)}" target="_blank" rel="noopener">${esc(i.name)}</a></td><td class="small">${esc(i.inst)}</td><td>${esc(countryName(i.cc || ''))}</td>
        <td class="num">${fmt(i.n2y)}</td><td>${areaChips(i)}</td><td class="small">${recent(i.recent)}</td></tr>`).join('')}</tbody></table>`;
    $('#rm').innerHTML = s.length > shown ? '<button class="btn primary">Show more</button>' : '';
    const b = $('#rm button'); if (b) b.onclick = () => { shown += 200; draw(); };
  };
  $('#rq').oninput = e => { q = e.target.value.toLowerCase().trim(); shown = 100; draw(); };
  $('#rsf').onsubmit = e => { e.preventDefault(); q = $('#rq').value.toLowerCase().trim(); shown = 100; draw(); };
  $('#rc').onchange = e => { fc = e.target.value; shown = 100; draw(); };
  $('#ra').onchange = e => { fa = e.target.value; shown = 100; draw(); };
  draw();
}
const instTable = (el, L) => rankTable(el, L.institutions, 'inst');
const peopleTable = (el, L) => rankTable(el, L.researchers, 'people');

function instPage() {
  const cats = [...new Set(M.instruments.map(i => i.cat))];
  app().innerHTML = `<div class="page-h"><h1>Cameras and instruments people use</h1>
    <p>How often each camera, spectrometer or satellite is named in titles and abstracts. Useful for seeing which hardware a field relies on, and how the market is moving. Counts only include papers that name the device.</p></div>
    ${cats.map(c => {
      const items = M.instruments.filter(i => i.cat === c && i.n).sort((a, b) => b.n2y - a.n2y || b.n - a.n);
      return items.length ? `<div class="group-h">${esc(c)}</div><div class="grid">${items.map(i => `<a class="card" href="#/inst/${i.key}">
        <div class="top-row"><h3>${esc(i.name)}</h3><span class="n">${fmt(i.n)}</span></div>
        <p>${fmt(i.n2y)} in the last 2 years · ${i.areas.slice(0, 3).map(([s]) => esc((areaBySlug(s) || {}).name || s)).join(', ')}</p>
        <div class="meta">${spark(i.y, 120, 26, 2010)}</div></a>`).join('')}</div>` : '';
    }).join('')}`;
}
async function instList([key]) {
  const i = INST[key]; if (!i) return notFound();
  app().innerHTML = `<div class="page-h"><div class="crumbs"><a href="#/instruments">Cameras</a> / ${esc(i.cat)}</div><h1>${esc(i.name)}</h1>
    <div class="kpis"><span class="kpi"><b>${fmt(i.n)}</b> papers</span><span class="kpi"><b>${fmt(i.n2y)}</b> in the last 2 years</span></div></div><div id="lv"><div class="loading">Loading…</div></div>`;
  const rows = await getJSON(`inst/${key}.json`);
  listView($('#lv'), rows, { areas: true, areaSelect: true, ev: true });
}

async function referencePage(_, params) {
  const R = M.ref || { f: 0, i: 0, u: 0 };
  app().innerHTML = `<div class="page-h"><h1>Reference-free spectral imaging</h1>
    <p>Studies where nobody had to go and capture a reference: no white, grey or dark reference, calibration panel, Spectralon, PTFE, paraffin, separate sunlight measurement or ambient-light frame. Onboard sensors that work by themselves (a drone's DLS or sunshine sensor) are fine. The tag is read from each abstract, and the sentence it was picked on is shown under the paper so you can judge it.</p>
    <div class="kpis"><span class="kpi"><b>${fmt(R.f)}</b> reference-free</span><span class="kpi"><b>${fmt(R.i)}</b> light handled automatically (no reference stated)</span><span class="kpi"><b>${fmt(R.u)}</b> say they use a reference</span><span class="kpi">the other ${fmt(M.total - R.f - R.i - R.u)} abstracts do not say</span></div></div>
    <div class="note"><b>What counts.</b> <b>Reference-free:</b> the abstract says the data were used raw or uncalibrated, or that no reference or radiometric calibration was needed; an onboard light sensor is allowed. Papers that test with and without a reference are kept, because they report the reference-free result.
      <b>Light handled automatically:</b> illumination-invariant features, the light estimated from the image itself, an onboard light sensor, or a method built to replace the reference, with no reference mentioned. <b>Uses a reference:</b> white, grey or dark reference, panel, tarp, Spectralon, PTFE, paraffin, flat-field, empirical-line targets, an ambient-light frame to subtract, or sunlight measured separately (for example with a ground spectrometer).
      Most papers only describe calibration in their methods section, so a paper that is not tagged may still have used a reference. The list grows as new papers arrive each day.</div>
    <div id="lv"><div class="loading">Loading…</div></div>`;
  const rows = await getJSON('reference.json');
  listView($('#lv'), rows, { state: { ref: REF_FILTER[params.get('ref')] ? params.get('ref') : 'f', sort: 'new' }, areas: true, areaSelect: true, bars: false, placeholder: 'Search these papers' });
}

let titles = null;
async function searchPage(_, params) {
  const q = (params.get('q') || '').trim();
  $('#gq').value = q;
  const ref = params.get('ref') || '';
  app().innerHTML = `<div class="page-h"><h1>Search the archive</h1><p>Search the titles, authors and journals of all ${fmt(M.total)} papers, then narrow down with More filters: area, years, country, platform, type, white reference and camera fit.</p></div><div id="lv"><div class="loading">Loading the title index (one-time download)…</div></div>`;
  if (!titles) {
    const raw = await getJSON('titles.json');
    titles = raw.map(([i, t, d, A, u, v, c, a, pl, k, cc, e, o, rf, rs]) => ({ i, t, d, A, u, v, c, a, pl, k, cc, e, o, rf, rs }));
  }
  listView($('#lv'), titles, { state: { q, fld: params.get('in') || 'all', ref }, areas: true, areaSelect: true, bars: true, noPdf: true, placeholder: 'Search all papers' });
}

function testsPage() {
  const cam = camRange() || { lo: '', hi: '' };
  const t = tests();
  const items = Object.entries(t).sort((a, b) => (b[1].added || '').localeCompare(a[1].added || ''));
  app().innerHTML = `<div class="page-h"><h1>My test list</h1><p>Papers you want to try on your own camera. This list, your notes and your camera range are saved only in this browser (nothing is sent anywhere). Use Export to keep a copy or move it to another computer.</p></div>
    <div class="settings"><b>My camera's wavelength range</b>
      <label>from <input type="number" id="clo" min="200" max="15000" value="${esc(cam.lo)}"> nm</label>
      <label>to <input type="number" id="chi" min="200" max="15000" value="${esc(cam.hi)}"> nm</label>
      <button class="btn primary" id="csave">Save</button>
      <span class="small muted">Used by the “Fits my camera” filter: a paper fits when at least half of the wavelengths stated in its abstract fall inside this range.</span></div>
    <div class="filters"><span class="count-line"><b>${items.length}</b> saved</span>
      <button class="btn" id="exj">Export JSON</button><button class="btn" id="exc">Export CSV</button>
      <label class="btn">Import JSON<input type="file" id="imp" accept=".json" hidden></label></div>
    <div style="display:grid;gap:10px" id="tl">${items.length ? items.map(([id, x]) => `<div class="test" data-id="${esc(id)}">
      <div><a class="tt" style="font-family:var(--serif);font-weight:600;font-size:15.5px" href="${esc(x.u)}" target="_blank" rel="noopener">${esc(x.t)}</a></div>
      <div class="small muted">${esc(x.a || '')}${x.v ? ' · ' + esc(x.v) : ''} · ${esc((x.d || '').slice(0, 10))}${x.nm ? ' · ' + esc(nmText(x.nm)) : ''} · saved ${esc(x.added)}</div>
      <div class="filters" style="position:static;border:0;padding:0"><select data-f="status">${Object.entries(STATUS).map(([k, v]) => `<option value="${k}"${x.status === k ? ' selected' : ''}>${v}</option>`).join('')}</select>
      <button class="btn" data-f="rm">Remove</button></div>
      <textarea data-f="note" placeholder="Notes: setup, lighting, bands used, result…">${esc(x.note || '')}</textarea></div>`).join('')
      : '<div class="empty">Nothing saved yet. Use “+ Test on my camera” on any paper.</div>'}</div>`;
  $('#csave').onclick = () => {
    const lo = +$('#clo').value, hi = +$('#chi').value;
    if (!(lo > 0 && hi > lo)) { toast('Enter a valid range, e.g. 450 to 950'); return; }
    store.set('cam', { lo, hi }); toast(`Camera range saved: ${lo}–${hi} nm`);
  };
  $$('#tl .test').forEach(card => {
    const id = card.dataset.id;
    $('[data-f=status]', card).onchange = e => { const t = tests(); if (t[id]) { t[id].status = e.target.value; setTests(t); } };
    let tn; $('[data-f=note]', card).oninput = e => { clearTimeout(tn); tn = setTimeout(() => { const t = tests(); if (t[id]) { t[id].note = e.target.value; setTests(t); } }, 300); };
    $('[data-f=rm]', card).onclick = () => { const t = tests(); delete t[id]; setTests(t); testsPage(); };
  });
  const dl = (name, text, type) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
  $('#exj').onclick = () => dl('spectral-test-list.json', JSON.stringify({ camera: camRange(), tests: tests() }, null, 1), 'application/json');
  $('#exc').onclick = () => {
    const rows = [['status', 'title', 'authors', 'venue', 'date', 'wavelengths', 'url', 'saved', 'note']];
    for (const [, x] of Object.entries(tests())) rows.push([STATUS[x.status] || x.status, x.t, x.a, x.v, x.d, nmText(x.nm), x.u, x.added, x.note]);
    dl('spectral-test-list.csv', rows.map(r => r.map(v => '"' + String(v ?? '').replace(/"/g, '""') + '"').join(',')).join('\n'), 'text/csv');
  };
  $('#imp').onchange = async e => {
    try { const j = JSON.parse(await e.target.files[0].text()); const t = Object.assign(tests(), j.tests || {}); setTests(t); if (j.camera) store.set('cam', j.camera); toast('Imported'); testsPage(); }
    catch (err) { toast('Could not read that file'); }
  };
}

function aboutPage() {
  const h = M.health || {};
  const srcRows = Object.entries(h).filter(([k, v]) => v && typeof v === 'object' && !Array.isArray(v));
  app().innerHTML = `<div class="prose"><h1>About this archive</h1>
    <p>This site keeps an up-to-date, browsable record of multispectral and hyperspectral imaging research, so you can see which applications are growing, which groups are active and which published results you could reproduce with your own camera.</p>
    <h2>How it updates</h2>
    <ul><li>A GitHub Action runs every day. It asks <a href="https://openalex.org" target="_blank" rel="noopener">OpenAlex</a> for papers published in the last 60 days, <a href="https://arxiv.org" target="_blank" rel="noopener">arXiv</a> for new preprints, <a href="https://europepmc.org" target="_blank" rel="noopener">Europe PMC</a> for medical, food and agricultural papers from the last two weeks, and <a href="https://www.crossref.org" target="_blank" rel="noopener">Crossref</a> for newly registered articles.</li>
    <li>Duplicates are merged by DOI, OpenAlex id, arXiv id, PubMed id and title. When a preprint is later published in a journal, the journal version replaces it.</li>
    <li>The archive goes back to the 1970s. It was seeded from OpenAlex keyword tags (multispectral, hyperspectral, spectral imaging). A slower full-text pass runs a little each day and adds papers that were not tagged.</li></ul>
    <h2>How papers are tagged</h2>
    <ul><li><b>Areas</b>: keyword rules on the title, abstract and keywords. A title match counts more than an abstract match. A paper can be in up to six areas.</li>
    <li><b>Platform</b> (satellite, airborne, drone, close-range, microscope, smartphone), <b>type</b> (multispectral, hyperspectral, RGB-thermal) and <b>wavelengths</b> are read from the abstract. “RGB-thermal” marks papers that call visible plus thermal cameras “multispectral”, which is common in pedestrian detection.</li>
    <li><b>RGB comparison</b>: the abstract has a sentence comparing an RGB or colour camera with the spectral result. The sentence is shown so you can judge it.</li>
    <li><b>Cameras</b>: matched by name (MicaSense, Specim, Headwall, Cubert, XIMEA, imec, Silios and so on).</li>
    <li><b>White reference</b>: <i>Reference-free</i> when the abstract says the data were used raw or uncalibrated, or that no white or dark reference, panel, Spectralon, PTFE, paraffin or radiometric calibration was needed (an onboard light sensor is allowed). <i>Light handled automatically</i> for illumination-invariant methods, light estimated from the image, onboard light sensors, or methods built to replace the reference. <i>Uses a reference</i> when it names a white, grey or dark reference, panel, tarp, flat-field, empirical-line targets, an ambient-light frame or a separate sunlight measurement. Only the abstract is read, so most papers are “not stated”, and the deciding sentence is shown so you can check it.</li>
    <li>This is automatic, so expect some wrong tags. Always read the paper before relying on it.</li></ul>
    <h2>Last update</h2>
    <p>${esc(M.updated.replace('T', ' ').replace('Z', ' UTC'))}. ${fmt(M.total)} papers.${h._gapfill_progress != null ? ` Full-text pass ${Math.round(h._gapfill_progress * 100)}% done.` : ''}</p>
    ${srcRows.length ? `<table class="t"><thead><tr><th>Source</th><th>Status</th><th class="num">Fetched</th><th class="num">New</th></tr></thead><tbody>${srcRows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v.ok ? 'ok' : 'failed: ' + esc(v.error || '')}</td><td class="num">${fmt(v.fetched)}</td><td class="num">${fmt(v.new)}</td></tr>`).join('')}</tbody></table>` : ''}
    <h2>Privacy</h2><p>Your test list, notes and camera range stay in this browser's local storage. The “Abstract” button asks OpenAlex for that one paper's abstract.</p>
    <h2>Source code and suggestions</h2><p><a href="${REPO}" target="_blank" rel="noopener">${REPO.replace('https://', '')}</a>. Suggest a lab, a camera or an area through <a href="${REPO}/issues" target="_blank" rel="noopener">issues</a>.</p></div>`;
}
function notFound() { app().innerHTML = '<div class="empty">Page not found. <a href="#/">Back to overview</a></div>'; }

/* ---------------- router ---------------- */
const routes = { '': home, areas: areasPage, area: areaPage, new: newsPage, evidence: evidencePage, reference: referencePage, labs: labsPage, instruments: instPage, inst: instList, tests: testsPage, search: searchPage, about: aboutPage };
const navKey = { '': 'home', area: 'areas', inst: 'instruments' };
async function route() {
  const h = location.hash.replace(/^#\/?/, '');
  const [path, qs] = h.split('?');
  const parts = path.split('/').map(decodeURIComponent);
  const name = routes[parts[0]] ? parts[0] : '';
  const nk = navKey[name] ?? name;
  $$('#nav a').forEach(a => a.classList.toggle('on', a.dataset.r === nk));
  $('#nav').classList.remove('open');
  window.scrollTo(0, 0);
  try { await routes[name](parts.slice(1), new URLSearchParams(qs || '')); }
  catch (e) { console.error(e); app().innerHTML = `<div class="empty">Could not load this page (${esc(e.message)}). Try reloading.</div>`; }
}

async function boot() {
  try {
    M = await fetch('data/manifest.json?t=' + Date.now()).then(r => r.json());
  } catch (e) { app().innerHTML = '<div class="empty">Could not load the archive data.</div>'; return; }
  INST = Object.fromEntries(M.instruments.map(i => [i.key, i]));
  $('#footInfo').innerHTML = `Updated ${esc(new Date(M.updated).toLocaleString('en-US', { dateStyle: 'medium', timeStyle: 'short' }))} · ${fmt(M.total)} papers · updates daily`;
  updateTestCount();
  $('#gsearch').onsubmit = e => { e.preventDefault(); const q = $('#gq').value.trim(); location.hash = '#/search?q=' + encodeURIComponent(q); };
  $('#themeBtn').onclick = () => {
    const dark = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.dataset.theme = dark ? 'light' : 'dark'; store.set('theme_x', 1);
    try { localStorage.setItem('msa_theme', document.documentElement.dataset.theme); } catch (e) { }
  };
  $('#menuBtn').onclick = () => $('#nav').classList.toggle('open');
  document.addEventListener('keydown', e => { if (e.key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) { e.preventDefault(); $('#gq').focus(); } });
  window.addEventListener('hashchange', route);
  route();
}
boot();
