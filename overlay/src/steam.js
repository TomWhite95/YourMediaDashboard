'use strict';
// Steam unlocks, for people who connected Steam in their dashboard. The dashboard asks Steam; this only asks your own
// dashboard what is new, so an unlock pops up even when that guide isn't open in the overlay.
function createSteam({ getSession, getCfg, withTimeout, guideKey, onNew }) {
  let last = -1, from = '', timer = null, busy = false;
  const originOf = () => { try { const u = new URL(getCfg().url); return /^https?:$/.test(u.protocol) ? u.origin : ''; } catch (e) { return ''; } };
  async function poll() {
    const origin = originOf(); if (!origin || busy) return;
    if (origin !== from) { from = origin; last = -1; }
    busy = true;
    try {
      const r = await withTimeout(getSession().fetch(`${origin}/api/steam/news?after=${last}`, { credentials: 'include', cache: 'no-store', headers: { accept: 'application/json' } }), 8000);
      if (!r.ok) return;
      const j = await r.json();
      if (!Number.isInteger(j.last) || !Array.isArray(j.news)) return;
      const first = last < 0, restarted = j.last < last;   // the first look is only to know where we are
      last = restarted ? 0 : j.last;
      if (first || restarted) return;
      for (const n of j.news) if (n && n.id && n.title) onNew({ ...n, key: guideKey(`${origin}/walkthrough/${n.item}`) });
    } catch (e) { /* not running, or signing in: the next round tries again */ } finally { busy = false; }
  }
  return { poll, start() { clearInterval(timer); timer = setInterval(poll, 4000); poll(); } };
}
module.exports = { createSteam };
