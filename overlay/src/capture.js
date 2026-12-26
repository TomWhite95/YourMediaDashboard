'use strict';
// Reads the Gamerscore contract v1 snapshot from each page/frame of your website.
// The listen-only hooks live in preload-site.js (installed before page scripts); the same code is reused
// here as a fallback for any frame where the preload didn't run.
const fs = require('fs');
const path = require('path');

const src = fs.readFileSync(path.join(__dirname, 'preload-site.js'), 'utf8');
const INSTALL = src.slice(src.indexOf('// <install>') + 12, src.indexOf('// </install>')).trim();

const INJECT = `(() => {
  ${INSTALL}
  gsInstall();
  const w = window, st = w.__gsOverlay;
  if (!st) return null;
  // Late hooks: a dashboard adapter may swap in its own localStorage object or API after load.
  try { const ls = w.localStorage; if (ls && Object.prototype.hasOwnProperty.call(ls, 'setItem')) ls.setItem = st.wrapFn(ls.setItem, (k, v) => st.take(String(k), v, true)); } catch (e) {}
  try { st.wrapApi(w.MediaDashboardGamerscore); } catch (e) {}
  // Fallback for pages that published before any hook was in place: read the stored snapshot
  // (standard key first; the longer key only if the standard one is absent).
  if (!st.own) {
    try {
      let v = w.localStorage.getItem('gamerscore');
      if (!v) v = w.localStorage.getItem('media-dashboard-gamerscore-v1');
      if (v && v !== st.raw) st.take('gamerscore', v, false);
    } catch (e) {}
  }
  // Achievement pop-ups the guide is showing right now (to copy their extra line, e.g. a flavour quote).
  const toasts = [];
  try {
    for (const el of document.querySelectorAll('.toast, [class*="toast" i] > *, [role=alert], [role=status] > *')) {
      if (toasts.length >= 8) break;
      const t = ((el.innerText || '').trim() || Array.from(el.children).map(c => (c.textContent || '').trim()).filter(Boolean).join(String.fromCharCode(10)));
      if (t && t.length < 700 && /achiev|unlock/i.test(t) && !toasts.includes(t)) toasts.push(t);
    }
  } catch (e) {}
  return { p: st.last, own: st.own, relay: st.relay, top: w === w.top, title: document.title || '', href: location.href.split('#')[0], toasts };
})()`;

// Last-resort fallback for the top page: the dashboard's own status line,
// e.g. "✓ v7.1 Gamerscore synchronised (gamerscore-contract): 66 / 1000 G", plus a guide name if one is shown.
const STATUS_LINE = String.raw`(() => {
  const txt = (document.body && document.body.innerText || '').slice(0, 300000);
  const m = txt.match(/Gamerscore\s+synchroni[sz]ed[^\n:]*:\s*([\d.,]+)\s*\/\s*([\d.,]+)\s*G/i);
  const n = s => parseFloat(String(s).replace(/,/g, ''));
  // "<game> · saved HTML guide" heading; only trusted when the page shows exactly one such name.
  const names = new Set();
  for (const t of txt.matchAll(/^[^\S\n]*(.+?)[^\S\n]*[·•|][^\S\n]*(?:saved|hosted|linked|embedded|uploaded)?[^\S\n]*(?:html[^\S\n]+)?guide\b/gim)) names.add(t[1].replace(/^[^\p{L}\p{N}]+/u, '').trim());
  names.delete('');
  return { earned: m ? n(m[1]) : null, total: m ? n(m[2]) : null, guide: names.size === 1 ? [...names][0] : '', title: document.title || '' };
})()`;

// Diagnostics: what each frame looks like to the overlay.
const DIAG = `(() => {
  const st = window.__gsOverlay; let ls = 'ok';
  try { window.localStorage.getItem('gamerscore'); } catch (e) { ls = 'blocked (' + e.name + ')'; }
  let stored = null; try { stored = !!(localStorage.getItem('gamerscore') || localStorage.getItem('media-dashboard-gamerscore-v1')); } catch (e) {}
  return { url: location.href.slice(0, 200), origin: String(location.origin), title: document.title || '', top: window === window.top,
    hooked: !!st, own: !!(st && st.own), score: st && st.last ? st.last.earned + ' / ' + st.last.total : null,
    relay: st && st.relay ? st.relay.earned + ' / ' + st.relay.total : null, storage: ls, storedCopy: stored,
    api: typeof window.MediaDashboardGamerscore === 'object' && !!window.MediaDashboardGamerscore };
})()`;

function validPayload(p) {
  return !!p && typeof p === 'object' && typeof p.earned === 'number' && typeof p.total === 'number' &&
    Number.isFinite(p.earned) && Number.isFinite(p.total) && p.total > 0;
}

// "Middle-earth: Shadow of Mordor — Tracker" -> "Middle-earth: Shadow of Mordor"
function cleanTitle(title, href) {
  let t = String(title || '').trim();
  t = t.replace(/\s*[—–\-|:·•]\s*(saved\s+html\s+guide|tracker|guide|walkthrough|achievements?|checklist|100%.*)\s*$/i, '').trim();
  t = t.replace(/\s*[—–|·•]\s*[^—–|·•]*\bdashboard\b[^—–|·•]*$/i, '').trim();
  t = t.replace(/\s*[—–|·•:]\s*[^—–|·•:]*\b(walkthrough|guide|tracker|checklist|achievements?)\b[^—–|·•:]*$/i, '').trim(); // "· Custom Achievements Walkthrough" // "… | My Media Dashboard
  if (!t && href) { try { const u = new URL(href); t = decodeURIComponent(u.pathname.split('/').pop() || u.hostname).replace(/\.html?$/i, '').replace(/[-_]+/g, ' '); } catch (e) {} }
  return t || 'Current guide';
}

// Newest earned achievement (by earnedAt, else the last in the list).
function latestAchievement(list) {
  if (!Array.isArray(list) || !list.length) return null;
  const earned = list.filter(a => a && a.earned !== false && a.title);
  if (!earned.length) return null;
  let best = null, bestT = -Infinity;
  earned.forEach((a, i) => {
    const t = a.earnedAt ? Date.parse(a.earnedAt) : NaN;
    const score = Number.isFinite(t) ? t : -1e15 + i;
    if (score >= bestT) { bestT = score; best = a; }
  });
  return { title: String(best.title).split(' - ')[0], points: typeof best.points === 'number' ? best.points : null };
}

// The guide's own victory line for an achievement (the text its unlock toast shows under the description),
// read from the guide itself so it works even when the guide's on-page toast is off or already gone.
// 1) the usual global data lists; 2) any data written into the page's scripts (works however the guide
//    names its variables, even inside a closure): finds the achievement's entry by id or title and takes its
//    victory field, or failing a known field name, its longest sentence-like text that isn't the title/description.
function lookupInPage(want) {
  // Hard time budget so this can never hold up the page (it runs inside the guide).
  const t0 = (typeof performance !== 'undefined' ? performance : Date).now(), late = () => (typeof performance !== 'undefined' ? performance : Date).now() - t0 > 150;
  const FIELDS = ['vic', 'toast', 'victory', 'victoryLine', 'quote', 'quip', 'flavour', 'flavor', 'flair', 'unlockText', 'unlockMessage', 'unlockLine', 'toastText', 'popup', 'celebration', 'tagline', 'banter', 'line', 'message', 'msg'];
  const SKIP = new Set(['id', 'title', 'name', 'desc', 'description', 'family', 'group', 'kind', 'icon', 'img', 'image', 'category', 'cat', 'type', 'rarity', 'safe', 'region', 'district', 'area', 'note', 'notes', 'hint', 'how', 'req', 'requires', 'spoiler', 'secret', 'order', 'tier', 'section', 'tab', 'unlock', 'pred', 'predicate', 'rule', 'key', 'slug', 'tip', 'tips', 'guide', 'walkthrough', 'steps', 'step', 'location', 'where', 'method', 'route', 'car', 'track', 'class', 'series']);
  const norm = x => String(x || '').trim().toLowerCase();
  const sentence = (t, w) => { const n = norm(t); return t.length >= 12 && /\s/.test(t) && n !== norm(w.title) && n !== norm(w.desc) && !n.startsWith(norm(w.title) + ' - ') && !/^https?:|^data:|[<>{}]/.test(t) && !/^[\w-]+:[\w:-]+$/.test(t); };
  const pickFrom = (obj, w) => {
    if (Array.isArray(obj)) { // a tuple like [id, title, desc, points, category, key, rule, victory line]
      const strs = obj.filter(v => typeof v === 'string').map(v => v.trim());
      for (let i = strs.length - 1; i >= 0; i--) if (sentence(strs[i], w) && norm(strs[i]) !== norm(w.id)) return strs[i];
      return '';
    }
    if (!obj || typeof obj !== 'object') return '';
    for (const k of FIELDS) if (typeof obj[k] === 'string' && obj[k].trim() && norm(obj[k]) !== norm(w.title) && norm(obj[k]) !== norm(w.desc)) return obj[k].trim();
    let best = '';
    for (const [k, v] of Object.entries(obj)) {
      if (typeof v !== 'string' || SKIP.has(k) || /^(id|url|href|src|img|icon)/i.test(k)) continue;
      const t = v.trim();
      if (sentence(t, w) && t.length > best.length) best = t;
    }
    return best;
  };
  const sameTitle = (x, w) => norm(x) === norm(w.title) || norm(String(x || '').split(' - ')[0]) === norm(w.title);
  const matches = (a, w) => {
    if (Array.isArray(a)) return (w.id && a.some(v => v === w.id)) || (a.length < 30 && a.some(v => typeof v === 'string' && sameTitle(v, w)) && (!w.desc || a.some(v => typeof v === 'string' && norm(v) === norm(w.desc))));
    return !!a && typeof a === 'object' && ((w.id && String(a.id) === w.id) || (w.title && [a.title, a.name, a.label].some(x => sameTitle(x, w))));
  };
  // Depth-first search through a data structure for the achievement's entry.
  const find = (root, w) => {
    const stack = [root], seen = new Set(); let n = 0;
    const odd = v => { try { return ArrayBuffer.isView(v) || v instanceof ArrayBuffer || v instanceof Map || v instanceof Set || v instanceof WeakMap || v instanceof Promise || v instanceof RegExp || v instanceof Date || v === window || v === document || (typeof Node !== 'undefined' && v instanceof Node) || (typeof Window !== 'undefined' && v instanceof Window); } catch (e) { return true; } };
    while (stack.length && n++ < 60000) {
      if ((n & 1023) === 0 && late()) return '';
      const v = stack.pop();
      if (!v || typeof v !== 'object' || seen.has(v) || odd(v)) continue;
      seen.add(v);
      if (matches(v, w)) { const q = pickFrom(v, w); if (q) return q; }
      if (Array.isArray(v)) { for (let i = Math.min(v.length, 5000) - 1; i >= 0; i--) if (v[i] && typeof v[i] === 'object') stack.push(v[i]); }
      else { let keys; try { keys = Object.keys(v); } catch (e) { continue; } if (keys.length > 5000) continue;
        for (const k of keys) { const d = Object.getOwnPropertyDescriptor(v, k); if (!d || !('value' in d)) continue; const c = d.value; if (c && typeof c === 'object') stack.push(c); } } // never runs getters
    }
    return '';
  };
  const out = {};
  // 1) the guide's data in its globals (const/let at top level included)
  const roots = [];
  for (const k of ['ACH', 'ACH_BY', 'ACHIEVEMENTS', 'D', 'DATA', 'GUIDE', 'GUIDE_DATA']) { try { const v = (0, eval)(`typeof ${k} !== 'undefined' ? ${k} : null`); if (v && typeof v === 'object') roots.push(v); } catch (e) {} }
  try { for (const k of Object.keys(window)) { if (!/^_*[A-Z][A-Z0-9_]*_*$/.test(k) && !/^__[a-z0-9]+_*$/i.test(k) && !/^achievements$/i.test(k)) continue; if (/^__(REACT|VUE|NEXT|NUXT|APOLLO|REDUX|INITIAL|PRELOADED|SVELTE|zone|webpack)/i.test(k)) continue; const d = Object.getOwnPropertyDescriptor(window, k); if (!d || !('value' in d)) continue; const v = d.value; if (v && typeof v === 'object' && !(typeof Node !== 'undefined' && v instanceof Node)) roots.push(v); } } catch (e) {}
  // 2) data blocks in the page: <script type="application/json"> etc.
  for (const sc of Array.from(document.scripts)) {
    if (!/json/i.test(sc.type || '')) continue;
    try { const t = sc.textContent || ''; if (t.length < 4e6 && want.some(w => (w.id && t.includes(w.id)) || t.includes(w.title))) roots.push(JSON.parse(t)); } catch (e) {}
  }
  for (const w of want) for (const r of roots) { if (late()) break; const q = find(r, w); if (q) { out[w.uid] = q.slice(0, 300); break; } }
  // 3) data written as code in the page's scripts (inside closures or modules)
  const todo = want.filter(w => !out[w.uid]);
  if (todo.length) {
    const texts = Array.from(document.scripts).filter(sc => !/json/i.test(sc.type || '')).map(sc => sc.textContent || '').filter(t => t.length > 20 && t.length < 12e6);
    const enclosing = (t, at, open, close) => {
      let tries = 0;
      for (let i = t.lastIndexOf(open, at); i >= 0 && tries < 12 && at - i < 6000; i = t.lastIndexOf(open, i - 1), tries++) {
        let depth = 0, q = null;
        for (let j = i; j < t.length && j - i < 12000; j++) {
          const c = t[j];
          if (q) { if (c === '\\') j++; else if (c === q) q = null; continue; }
          if (c === '"' || c === "'" || c === '`') q = c;
          else if (c === open) depth++;
          else if (c === close) { depth--; if (depth === 0) { if (j > at) return t.slice(i, j + 1); break; } }
        }
      }
      return null;
    };
    const unq = v => { try { if (v[0] === '"') return JSON.parse(v); } catch (e) {} return v.slice(1, -1).replace(/\\(['"`\\])/g, '$1').replace(/\\n/g, ' '); };
    const parse = src => {
      try { return JSON.parse(src); } catch (e) {}
      try { return JSON.parse(src.replace(/'((?:[^'\\\n]|\\.)*)'/g, (m, x) => JSON.stringify(x.replace(/\\'/g, "'"))).replace(/([{,]\s*)([A-Za-z_$][\w$]*)\s*:/g, '$1"$2":')); } catch (e) {}
      const o = {}, re = /(["']?)([A-Za-z_$][\w$]*)\1\s*:\s*("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)/g;
      let d = 0, q = null, cur = '';
      for (let i = 0; i < src.length; i++) { const c = src[i];
        if (q) { cur += c; if (c === '\\') { cur += src[++i] || ''; } else if (c === q) q = null; continue; }
        if (c === '"' || c === "'" || c === '`') { q = c; cur += c; continue; }
        if (c === '{' || c === '[') { d++; if (d > 1) { cur += ' '; continue; } }
        else if (c === '}' || c === ']') { d--; if (d >= 1) { cur += ' '; continue; } }
        if (d <= 1) cur += c; }
      let m; while ((m = re.exec(cur))) o[m[2]] = unq(m[3]);
      return o;
    };
    for (const w of todo) {
      const needles = [];
      if (w.id) needles.push(JSON.stringify(w.id), "'" + w.id + "'");
      if (w.title) needles.push(JSON.stringify(w.title).slice(0, -1), "'" + w.title.replace(/'/g, "\\'"));
      found: for (const t of texts) for (const nd of needles) {
        if (late()) break found;
        let at = -1, n = 0;
        while ((at = t.indexOf(nd, at + 1)) >= 0 && n++ < 8) {
          for (const [o, c] of [['{', '}'], ['[', ']']]) {
            const src = enclosing(t, at, o, c);
            if (!src) continue;
            const v = parse(src);
            if (!matches(v, w)) continue;
            const q = pickFrom(v, w);
            if (q) { out[w.uid] = q.slice(0, 300); break found; }
          }
        }
      }
    }
  }
  // 4) the guide's own unlock pop-ups on screen right now (their text, for the overlay to match)
  const toasts = [];
  try {
    for (const el of document.querySelectorAll('.toast, [class*="toast" i] > *, [role=alert], [role=status] > *')) {
      if (toasts.length >= 8) break;
      const t = ((el.innerText || '').trim() || Array.from(el.children).map(c => (c.textContent || '').trim()).filter(Boolean).join(String.fromCharCode(10)));
      if (t && t.length < 700 && !toasts.includes(t)) toasts.push(t);
    }
  } catch (e) {}
  return { data: out, toasts };
}
const LOOKUP = items => `(${lookupInPage.toString()})(${JSON.stringify(items)})`;

module.exports = { INJECT, STATUS_LINE, DIAG, LOOKUP, validPayload, cleanTitle, latestAchievement };
