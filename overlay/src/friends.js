'use strict';
// Friend pop-ups. Asks your own dashboard (signed in inside the overlay) for its Friends snapshots,
// /api/friends, and reports achievements your friends have newly earned. Nothing is sent anywhere: it only
// reads what your dashboard already shows on its Friends page, using the overlay's own sign-in.
const fs = require('fs');
const path = require('path');

const CATCH_UP_MS = 2 * 60 * 60 * 1000;   // unlocks from while the overlay was off still pop if under 2 hours old
const MAX_BATCH = 5;                        // a big sync only pops the latest five

function splitTitle(full) {
  full = String(full || '').trim(); const i = full.indexOf(' - ');
  return i > 0 ? { title: full.slice(0, i).trim(), desc: full.slice(i + 3).trim() } : { title: full, desc: '' };
}
const keyOf = a => `${a.id}|${a.achievement}|${a.date}`;
const listNames = names => names.length < 2 ? names.join('') : names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1];

function createFriends({ getSession, getCfg, storePath, withTimeout, onNew, onStatus }) {
  // seen: which unlocks each friend already had, so only news pops up. { origin, friends: { id: [keys] } }
  let seen = null, timer = null, busy = false, avatars = new Map(), cards = [];
  let status = { state: 'off', text: 'Off', name: null, checkedAt: null, http: null };
  try { seen = JSON.parse(fs.readFileSync(storePath, 'utf8')); if (!seen || typeof seen.friends !== 'object' || !seen.friends) seen = null; } catch (e) { seen = null; }
  const saveSeen = () => { try { fs.mkdirSync(path.dirname(storePath), { recursive: true }); fs.writeFileSync(storePath, JSON.stringify(seen)); } catch (e) {} };
  function setStatus(state, text, extra) {
    status = { ...status, state, text, checkedAt: new Date().toISOString(), ...(extra || {}) };
    onStatus(status);
  }
  const originOf = () => { try { const u = new URL(getCfg().url); return /^https?:$/.test(u.protocol) ? u.origin : null; } catch (e) { return null; } };
  const get = (url, type) => withTimeout(getSession().fetch(url, { credentials: 'include', cache: 'no-store', headers: { accept: type || '*/*' } }), 10000);

  // The friend's avatar: the same picture your dashboard shows on its Friends page.
  async function avatarFor(card) {
    const rel = card && card.avatar, origin = originOf();
    if (!origin || typeof rel !== 'string' || !rel.startsWith('/api/friends/')) return null;
    if (avatars.has(rel)) return avatars.get(rel);
    try {
      const r = await get(origin + rel, 'image/*');
      const type = (r.headers.get('content-type') || '').split(';')[0];
      if (r.ok && /^image\/(png|jpeg|webp|gif|svg\+xml)$/.test(type)) {
        const buf = Buffer.from(await r.arrayBuffer());
        if (buf.length < 6 * 1024 * 1024) { const src = `data:${type};base64,${buf.toString('base64')}`; avatars.set(rel, src); return src; }
      }
    } catch (e) {}
    return null;
  }

  async function snapshot(origin, id) {
    const res = await get(origin + '/api/friends' + (id ? '?friend=' + encodeURIComponent(id) : ''), 'application/json');
    return { res, json: res.ok ? await res.json().catch(() => null) : null };
  }

  async function poll() {
    if (!getCfg().friendEnabled) return setStatus('off', 'Off');
    const origin = originOf();
    if (!origin) return setStatus('nosite', 'Set your dashboard’s web address first.');
    if (busy) return; busy = true;
    try {
      let first;
      try { first = await snapshot(origin); }
      catch (e) { return setStatus('offline', 'Can’t reach your dashboard right now. Trying again shortly.'); }
      if (first.res.status === 401) return setStatus('signin', 'Opening your dashboard…', { http: 401 });
      if (!first.res.ok) return setStatus('error', `Your dashboard answered ${first.res.status}. Trying again shortly.`, { http: first.res.status });
      const j = first.json;
      if (!j || !j.enabled || !j.friend) return setStatus('unlinked', (j && j.reason) || 'No friends are linked on your dashboard.');
      cards = (Array.isArray(j.friends) ? j.friends : []).filter(f => f && f.linked && f.tracks_achievements);
      if (!seen || seen.origin !== origin) seen = { origin, friends: {} };
      const news = [], now = Date.now(); let changed = false;
      for (const card of cards) {
        let f = j.friend.id === card.id ? j.friend : null;
        if (!f) { try { const more = await snapshot(origin, card.id); if (more.json && more.json.friend && more.json.friend.id === card.id) f = more.json.friend; } catch (e) {} }
        if (!f) continue;
        const list = (Array.isArray(f.achievements) ? f.achievements : []).filter(a => a && a.achievement && a.date && Number.isFinite(Date.parse(a.date)));
        const keys = list.map(keyOf), before = seen.friends[card.id];
        if (before) {                                 // the first look is what they already had, not news
          const had = new Set(before);
          list.forEach((a, i) => { if (!had.has(keys[i]) && now - Date.parse(a.date) < CATCH_UP_MS) news.push({ a, card }); });
        }
        if (!before || before.length !== keys.length || keys.some((k, i) => k !== before[i])) { seen.friends[card.id] = keys.slice(0, 50000); changed = true; }
      }
      for (const id of Object.keys(seen.friends)) if (!cards.some(c => c.id === id)) { delete seen.friends[id]; changed = true; }
      if (changed) saveSeen();
      const names = cards.map(c => String(c.name).slice(0, 64));
      setStatus('ok', names.length ? `Linked with ${listNames(names)}. Their next unlock will pop up here.` : 'Your friends aren’t using achievements.', { name: names[0] || null, http: 200 });
      if (!news.length) return;
      news.sort((x, y) => Date.parse(x.a.date) - Date.parse(y.a.date));
      const out = [];
      for (const { a, card } of news.slice(-MAX_BATCH)) out.push({ who: String(card.name).slice(0, 64), avatar: await avatarFor(card), ...splitTitle(a.achievement), game: String(a.title || ''), points: typeof a.points === 'number' ? a.points : null, at: a.date });
      onNew(out);
    } finally { busy = false; }
  }
  function restart() {
    clearInterval(timer); timer = null;
    const cfg = getCfg();
    if (!cfg.friendEnabled) { setStatus('off', 'Off'); return; }
    const every = Math.max(5, Math.min(300, +cfg.friendPollSeconds || 15)) * 1000;
    timer = setInterval(() => poll().catch(() => {}), every);
    setTimeout(() => poll().catch(() => {}), 1500);
  }
  return {
    restart, poll,
    anyFriend: async () => cards[0] ? { name: String(cards[0].name).slice(0, 64), avatar: await avatarFor(cards[0]) } : null,
    status: () => status,
    forgetAvatars: () => { avatars = new Map(); },
    resetSeen: () => { seen = null; try { fs.unlinkSync(storePath); } catch (e) {} },
  };
}
module.exports = { createFriends, splitTitle };
