'use strict';
// Runs in every page and frame of YOUR website, before the page's own scripts.
// It installs listen-only hooks so the overlay knows which guide published which Gamerscore snapshot.
// Nothing is exposed to the page and nothing is changed: the original setItem/publish calls still run as normal.
const { contextBridge } = require('electron');

// <install>
function gsInstall() {
  const w = window;
  if (w.__gsOverlay) return;
  try { w.__GSO_PAD__ = true; } catch (e) {} // tells pages with their own controller support that the overlay drives the pad
  // Guides can live at normal addresses or be embedded inline (about:srcdoc, blob:, data:). Only an empty about:blank is skipped.
  if (location.href === 'about:blank') return;
  const KEYS = ['gamerscore', 'media-dashboard-gamerscore-v1'];
  const valid = p => p && typeof p === 'object' && typeof p.earned === 'number' && typeof p.total === 'number' && isFinite(p.earned) && isFinite(p.total) && p.total > 0;
  const st = { last: null, raw: null, own: false, relay: null };
  Object.defineProperty(w, '__gsOverlay', { value: st, enumerable: false });
  st.take = (k, v, own) => {
    if (KEYS.indexOf(k) < 0) return;
    try {
      const p = typeof v === 'string' ? JSON.parse(v) : v;
      if (!valid(p)) return;
      if (st.own && !own) return; // the page's own publish beats a stored copy
      st.last = p; st.raw = typeof v === 'string' ? v : JSON.stringify(v); if (own) st.own = true;
    } catch (e) {}
  };
  const wrapFn = (orig, onCall) => { if (typeof orig !== 'function' || orig.__gsWrapped) return orig; const f = function () { const r = orig.apply(this, arguments); try { onCall.apply(null, arguments); } catch (e) {} return r; }; f.__gsWrapped = true; return f; };
  st.wrapFn = wrapFn;
  // Scores passed between frames by postMessage (e.g. a guide frame telling the dashboard its snapshot).
  const find = (d, depth) => {
    if (d == null || depth > 3) return null;
    if (typeof d === 'string') { if (d.length > 2000000 || d.indexOf('earned') < 0) return null; try { d = JSON.parse(d); } catch (e) { return null; } }
    if (typeof d !== 'object') return null;
    if (valid(d)) return d;
    const ks = Object.keys(d); for (let i = 0; i < ks.length && i < 40; i++) { const r = find(d[ks[i]], depth + 1); if (r) return r; }
    return null;
  };
  try { w.addEventListener('message', e => { try { const p = find(e.data, 0); if (p) st.relay = p; } catch (er) {} }, true); } catch (e) {}
  try { const P = w.Storage && w.Storage.prototype; if (P) P.setItem = wrapFn(P.setItem, (k, v) => st.take(String(k), v, true)); } catch (e) {}
  st.wrapApi = api => { try { if (api && typeof api.publish === 'function') api.publish = wrapFn(api.publish, p => st.take('gamerscore', p, true)); } catch (e) {} return api; };
  try {
    let cur = w.MediaDashboardGamerscore;
    const d = Object.getOwnPropertyDescriptor(w, 'MediaDashboardGamerscore');
    if (!d || d.configurable) {
      Object.defineProperty(w, 'MediaDashboardGamerscore', { configurable: true, enumerable: false, get() { return cur; }, set(v) { cur = st.wrapApi(v); } });
    }
    st.wrapApi(cur);
  } catch (e) {}
}
// </install>

try { contextBridge.executeInMainWorld({ func: gsInstall }); } catch (e) { /* the scan installs it later instead */ }
