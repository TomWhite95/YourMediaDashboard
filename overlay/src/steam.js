'use strict';
// Steam unlocks, for people who connected Steam in their dashboard. The dashboard asks Steam; this only asks your own
// dashboard what is new (which holds on until something is), so an unlock pops up even when that guide isn't open in the overlay.
function createSteam({ getSession, getCfg, withTimeout, guideKey, onNew, onSave, onNote, onBuilding, onDare }) {
  let last = -1, from = '', timer = null, busy = false, on = false;
  const originOf = () => { try { const u = new URL(getCfg().url); return /^https?:$/.test(u.protocol) ? u.origin : ''; } catch (e) { return ''; } };
  async function poll() {
    const origin = originOf(); if (!origin || busy) return false;
    if (origin !== from) { from = origin; last = -1; }
    busy = true;
    try {
      const r = await withTimeout(getSession().fetch(`${origin}/api/steam/news?after=${last}&wait=1`, { credentials: 'include', cache: 'no-store', headers: { accept: 'application/json' } }), 15000);
      if (!r.ok) return false;
      const j = await r.json();
      if (!Number.isInteger(j.last) || !Array.isArray(j.news)) return false;
      const first = last < 0, restarted = j.last < last;   // the first look is only to know where we are
      last = restarted ? 0 : j.last;
      if (onSave && Array.isArray(j.saves)) for (const s of j.saves) if (s && typeof s.key === 'string') onSave(s);   // a new save, and nobody has said whose it is
      if (onBuilding) onBuilding(Array.isArray(j.building) ? j.building : []);   // the games it's listening to, and how far each is
      if (onNote && Array.isArray(j.notes)) for (const n of j.notes) if (n && typeof n.key === 'string' && n.title) onNote(n);   // the guide builder has something to say
      if (first || restarted) return j.waits === true;
      if (onDare) for (const n of j.news) if (n && n.dare) onDare(n);   // a dare turned up, or it's time to ask about one
      for (const n of j.news) if (n && n.id && n.title) onNew({ ...n, key: guideKey(`${origin}/walkthrough/${n.item}`) });
      return j.waits === true;
    } catch (e) { return false; /* not running, or signing in: the next round tries again */ } finally { busy = false; }
  }
  // A dashboard that holds on is asked again right away. An older one answers at once, so that one is asked every 4 seconds.
  async function round() { const held = await poll(); if (on) timer = setTimeout(round, held ? 250 : 4000); }
  return { poll, start() { clearTimeout(timer); on = true; round(); } };
}
module.exports = { createSteam };
