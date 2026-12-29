'use strict';
// Where the pop-ups and the G bar go in one game, when that isn't where they go in every other game. No Electron here, so it can be
// tested on its own. A game is known by its walkthrough in your library, so a new version or another folder changes nothing.
// Without one it's the program, and in a program that plays many games, the name in its window.
const { exeName, linked, shared, mayChange, meaning, squash } = require('./games');

const CORNERS = ['top-left', 'top-centre', 'top-right', 'bottom-left', 'bottom-centre', 'bottom-right'];
const SAYS = { 'top-left': 'top left', 'top-centre': 'top centre', 'top-right': 'top right', 'bottom-left': 'bottom left', 'bottom-centre': 'bottom centre', 'bottom-right': 'bottom right' };
const WHAT = ['toastCorner', 'friendCorner', 'bar'], BAR = { badgeCorner: 'corner', badgePos: 'pos', badgeDock: 'dock' };
const point = p => p && Number.isFinite(p.x) && Number.isFinite(p.y) ? { x: Math.round(p.x), y: Math.round(p.y) } : null;
const value = (what, v) => what !== 'bar' ? (CORNERS.includes(v) ? v : undefined) : v && CORNERS.includes(v.corner) ? { corner: v.corner, pos: point(v.pos), dock: v.dock === true && v.corner.startsWith('bottom') } : undefined;
const text = (s, n) => String(s || '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, n);

// The game in front: { exe, win, item, title }. opened: the walkthrough that was opened for it, when its window says nothing.
function gameOf(cfg, f) {
  const exe = exeName(f && f.exe); if (!exe) return null;
  const all = linked(cfg, exe), many = shared(cfg, exe), says = meaning(exe, f.title), win = many ? says.key : '', how = many && cfg.gameLinks && cfg.gameLinks[exe] && cfg.gameLinks[exe].how;
  let hit = null;
  if (!many) hit = all[0];
  else if (how === 'same') hit = all.find(g => g.item === cfg.gameLinks[exe].item) || all[0];
  else if (win) { const named = all.filter(g => squash(g.title) === win); hit = all.find(g => g.windows.includes(win)) || (named.length === 1 ? named[0] : null) || (mayChange(cfg, exe) ? null : all[0]); }
  else hit = all.find(g => g.item === f.opened) || (mayChange(cfg, exe) ? null : all[0]);
  return { exe, win, item: hit ? hit.item : null, title: text(hit ? hit.title : says.text, 60) || exe.replace(/\.exe$/, '') };
}
// Its own places, or null. A walkthrough that was made again has another number and the same title. One that was given a
// walkthrough later on brings along what was set for the program.
function own(cfg, g) {
  const list = cfg.gamePlaces || []; if (!g) return null;
  if (g.item != null) {
    const hit = list.find(p => p.item === g.item); if (hit) return hit;
    const still = new Set(Object.keys(cfg.gameLinks || {}).flatMap(e => linked(cfg, e).map(l => l.item))), again = list.filter(p => p.item != null && !still.has(p.item) && squash(p.title) === squash(g.title)); if (again.length === 1) return again[0];
    if (shared(cfg, g.exe) && !g.win) return null;
  }
  return list.find(p => p.item == null && p.exe === g.exe && p.win === g.win) || null;
}
const has = (cfg, g, what) => { const p = own(cfg, g); return !!p && p[what] !== undefined; };
// What counts for a setting now: this game's, or everybody's.
function of(cfg, g, k) {
  const p = own(cfg, g); if (!p) return cfg[k];
  if (k in BAR) return p.bar ? p.bar[BAR[k]] : cfg[k];
  return WHAT.includes(k) && p[k] !== undefined ? p[k] : cfg[k];
}
const now = (cfg, g, what) => what === 'bar' ? { corner: of(cfg, g, 'badgeCorner'), pos: of(cfg, g, 'badgePos'), dock: of(cfg, g, 'badgeDock') } : of(cfg, g, what);
// Gives this game a place of its own, or takes it away again (v is undefined). true when something changed.
function set(cfg, g, what, v) {
  if (!g || !WHAT.includes(what)) return false;
  const was = JSON.stringify(cfg.gamePlaces || []); let p = own(cfg, g); v = v === undefined ? undefined : value(what, v);
  if (!p) { if (v === undefined) return false; p = {}; cfg.gamePlaces = [...(cfg.gamePlaces || []), p].slice(-200); }
  Object.assign(p, { item: g.item, exe: g.exe, win: g.item == null ? g.win : '', title: g.title });
  if (v === undefined) delete p[what]; else p[what] = v;
  cfg.gamePlaces = cfg.gamePlaces.filter(x => WHAT.some(w => x[w] !== undefined));
  return JSON.stringify(cfg.gamePlaces) !== was;
}
const idOf = p => p.item != null ? 'i' + p.item : 'e' + p.exe + '|' + p.win;
const forget = (cfg, id) => { cfg.gamePlaces = (cfg.gamePlaces || []).filter(p => idOf(p) !== id); };
const says = p => { const t = [p.toastCorner && 'Pop-ups ' + SAYS[p.toastCorner], p.friendCorner && 'friends ' + SAYS[p.friendCorner], p.bar && 'G bar ' + (p.bar.pos ? 'where you dragged it' : SAYS[p.bar.corner])].filter(Boolean).join(', '); return t[0].toUpperCase() + t.slice(1); };
// What Settings lists, the game you're in first.
function rows(cfg, g) {
  const mine = own(cfg, g);
  return (cfg.gamePlaces || []).map(p => ({ id: idOf(p), title: p.title, says: says(p), now: p === mine })).sort((a, b) => b.now - a.now || a.title.localeCompare(b.title, 'en', { numeric: true }));
}
// The settings as they were saved, with anything odd left out.
function tidy(cfg) {
  const seen = new Set(), out = [];
  for (const p of Array.isArray(cfg.gamePlaces) ? cfg.gamePlaces.slice(-200) : []) {
    if (!p || typeof p !== 'object') continue;
    const one = { item: Number.isInteger(p.item) ? p.item : null, exe: exeName(p.exe), win: text(p.win, 200), title: text(p.title, 60) }; if (!one.exe) continue;
    for (const w of WHAT) { const v = value(w, p[w]); if (v !== undefined) one[w] = v; }
    if (one.item != null) one.win = ''; one.title = one.title || one.exe;
    if (seen.has(idOf(one)) || !WHAT.some(w => one[w] !== undefined)) continue;
    seen.add(idOf(one)); out.push(one);
  }
  cfg.gamePlaces = out; return cfg;
}
module.exports = { CORNERS, gameOf, own, has, of, now, set, forget, rows, tidy };
