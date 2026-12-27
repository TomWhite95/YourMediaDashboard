'use strict';
// Which walkthrough belongs to which program. Kept free of Electron so it can be tested on its own.
// Only the program's file name and its window's title are looked at, and neither leaves this PC.
const { isGame } = require('./setup');
const exeName = x => String(x || '').trim().toLowerCase().split(/[\\/]/).pop().slice(0, 120);
const has = (o, k) => !!o && Object.prototype.hasOwnProperty.call(o, k);
const squash = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/&/g, 'and').replace(/\b(the|a|an)\b/g, '').replace(/[^a-z0-9]+/g, '');
// "ShadowOfMordor-Win64-Shipping.exe" says as much as "shadowofmordor".
const plainExe = exe => squash(exeName(exe).replace(/\.exe$/, '').replace(/([-_. ]?(win(32|64)|x(86|64)|(32|64)bit|shipping|retail|final|release|launcher|dx1[0-2]|dx9|vulkan|steam|gog|epic|game|client))+$/g, ''));

// The games you could mean: those with a walkthrough of their own.
const choices = items => (Array.isArray(items) ? items : []).filter(i => i && i.type === 'games' && i.walkthrough_file === true && Number.isInteger(i.id) && i.title)
  .map(i => ({ id: i.id, title: String(i.title).slice(0, 200), playing: String(i.attrs && i.attrs.status || '') === 'In-Progress' }))
  .sort((a, b) => (b.playing - a.playing) || a.title.localeCompare(b.title, 'en', { numeric: true }));

// A game it is very likely to be, or null. It's only ever a suggestion: you confirm it.
function guess(f, games) {
  for (const seen of [squash(f && f.title), plainExe(f && f.exe)]) {
    if (seen.length < 4) continue;
    const all = games.map(g => ({ g, t: squash(g.title) })).filter(x => x.t.length >= 3), same = all.filter(x => x.t === seen);
    if (same.length) return same.length === 1 ? same[0].g : null;
    const part = seen.length < 6 ? [] : all.filter(x => x.t.length >= 6 && (x.t.includes(seen) || seen.includes(x.t)));
    if (part.length === 1) return part[0].g;   // two that fit is no answer at all
  }
  return null;
}

// What to do about the program in front: 'nothing', 'open' the walkthrough it is linked to, or 'ask'.
function decide(cfg, f) {
  if (!isGame(f, cfg.gameAllowed)) return 'nothing';
  const exe = exeName(f.exe);
  if (cfg.gameNever.includes(exe)) return 'nothing';
  return has(cfg.gameLinks, exe) ? 'open' : cfg.gameAsk ? 'ask' : 'nothing';
}

// Settings as they were saved, with anything odd left out.
function tidy(cfg) {
  const links = {};
  for (const [k, v] of Object.entries(cfg.gameLinks && typeof cfg.gameLinks === 'object' ? cfg.gameLinks : {}).slice(-300)) if (exeName(k) === k && k && k !== '__proto__' && v && Number.isInteger(v.item)) links[k] = { item: v.item, title: String(v.title || '').slice(0, 200) };
  return { gameLinks: links, gameAllowed: [...new Set((Array.isArray(cfg.gameAllowed) ? cfg.gameAllowed : []).map(exeName).filter(Boolean))].slice(-50), gameNever: [...new Set((Array.isArray(cfg.gameNever) ? cfg.gameNever : []).map(exeName).filter(Boolean))].slice(-300), gameAsk: cfg.gameAsk !== false, gameOpen: cfg.gameOpen === true };
}
module.exports = { choices, guess, decide, tidy, exeName, has };
