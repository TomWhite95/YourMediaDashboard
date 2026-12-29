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

// ---- programs that play more than one game: emulators, collections, and names so plain that many games share them.
// There the program's name says nothing, so its window title is remembered with each walkthrough.
// many: the game can change while the program stays open. own: what it calls itself, which says nothing about the game either.
const stem = exe => exeName(exe).replace(/\.exe$/, '');
// Each line is one program: the names its file and its title bar go by.
const EMULATORS = ['pcsx2', 'dolphin dolphinemu', 'retroarch', 'xemu xqemu', 'xenia', 'cemu', 'rpcs3', 'ryujinx ryubing', 'yuzu suyu sudachi citron eden', 'citra lime3ds azahar', 'ppsspp', 'duckstation', 'epsxe pcsx pcsxr xebra', 'mednafen mednaffe', 'mame hbmame groovymame',
  'fbneo fbalpha finalburn', 'project64 simple64 mupen64plus rmg rosaliesmupengui', 'snes9x bsnes higan ares zsnes zsnesw', 'fceux nestopia mesen jnes', 'mgba visualboyadvance vbam vba sameboy bgb', 'desmume melonds', 'vita3k', 'shadps4', 'flycast redream demul nulldc', 'kronos yabause yabasanshiro ssf bizhawk emuhawk',
  'gens kega fusion blastem picodrive', 'winuae fsuae fs-uae vice x64sc openmsx stella hatari', 'dosbox', 'scummvm', 'teknoparrot teknoparrotui supermodel'].map(l => { const names = l.split(' '); return [new RegExp(`^(${names.join('|')})(?=$|[-_. (]|\\d|qt|sdl|gtk|win|x64|x86)`), ...names.map(squash)]; });
const COLLECTIONS = [[/^mcc(-|winstore|$)/, 'halomasterchiefcollection', 'halomcc'], [/^crashbandicootnsanetrilogy/, 'crashbandicootnsanetrilogy'], [/^spyro-win64-shipping$/, 'spyroreignitedtrilogy', 'spyro'], [/^sonicorigins/, 'sonicorigins'], [/^rarereplay/, 'rarereplay']];
const PLAIN = new Set(['game', 'games', 'main', 'start', 'play', 'run', 'app', 'application', 'client', 'launcher', 'launch', 'program', 'project', 'default', 'engine', 'player', 'build', 'demo', 'test', 'java', 'javaw', 'python', 'pythonw', 'nw', 'electron', 'love', 'lovec', 'godot',
  'renpy', 'rpg_rt', 'hl2', 'gzdoom', 'zdoom', 'unrealgame', 'ue4game', 'ue5game', 'flashplayer', 'wine', 'proton', 'mygame', 'newgame']);
function known(exe) {
  const name = stem(exe).replace(/[-_. ]?(win(32|64)|x(86|64)|(32|64)bit|(32|64))?([-_. ]?shipping)?$/, '') || stem(exe);
  for (const list of [EMULATORS, COLLECTIONS]) for (const [is, ...own] of list) if (is.test(stem(exe))) return { many: true, own };
  return PLAIN.has(name) || PLAIN.has(stem(exe)) ? { many: false, own: [] } : null;
}
const NOTHING = new Set(['', 'game', 'games', 'launcher', 'loading', 'window', 'main', 'java', 'openjdkplatform', 'javaplatformse', 'untitled', 'gamemaker', 'unity', 'godot', 'player', 'menu', 'mainmenu', 'settings', 'setup', 'error', 'fullscreen', 'app', 'application',
  'python', 'opengl', 'directx', 'newproject', 'emulator', 'singleplayer', 'multiplayer', 'paused', 'debug', 'nogame', 'nogamerunning', 'startup']);
const NOISE = [/[[({<][^\])}>]*[\])}>]/g, /\b[A-Z]{4}[-_ ]?\d{3}[.]?\d{2}\b/g, /\b(fps|vps|speed|volume|cpu|gpu|frame ?time)\s*[:=]?\s*\d+([.,]\d+)?\s*(%|ms|fps)?/gi, /\b\d+([.,]\d+)?\s*(fps|vps|%|ms)(?![a-z])/gi, /\bv?\d+(\.\d+)+[-+\w.]*/gi, /\bv\d+\b/gi, /\b\d{3,5}\s?[x×]\s?\d{3,5}\b/g,
  /\b(vulkan|opengl( ?es)?|direct3d ?\d*|d3d\d*|dx ?\d+|directx ?\d*|metal|software renderer|jit(arm)?\d* ?(dc|sc)?|hle|lle|interpreter|recompiler|llvm|(32|64)[- ]?bit|not responding|third-party server|3rd-party server|singleplayer|multiplayer|paused|running)\b/gi];
// What a window title says about the game: { key, text, parts }. key is '' when it says nothing: only the program's own name, a version or a frame rate.
function meaning(exe, title) {
  const own = (known(exe) || { own: [] }).own; let t = String(title || '').slice(0, 300);
  if (/^dosbox/.test(stem(exe))) t = (t.match(/program:\s*([^,]+)/i) || [, ''])[1];
  for (const x of NOISE.slice(0, 1)) t = t.replace(x, ' ');
  const parts = t.split(/\s*\|\s*|\s+[-–—•:]\s+|^\s*[-–—•:]\s+|\s+[-–—•:]\s*$/).map(p => { for (const x of NOISE.slice(1)) p = p.replace(x, ' '); return p.replace(/\s+/g, ' ').trim(); })
    .filter(p => { const k = squash(p); return !NOTHING.has(k) && !/^\d+$/.test(k) && !own.some(o => k.startsWith(o)); });
  return { key: squash(parts.join(' ')).slice(0, 200), text: parts.join(' '), parts };
}
const linkOf = (cfg, exe) => { exe = exeName(exe); return has(cfg.gameLinks, exe) ? cfg.gameLinks[exe] : null; };
const shared = (cfg, exe) => { const l = linkOf(cfg, exe); return !!(l && l.games) || !!known(exe); };
const linked = (cfg, exe) => { const l = linkOf(cfg, exe); return !l ? [] : l.games || [{ item: l.item, title: l.title, windows: [] }]; };
// Can another game start without the program being closed? A plain name belongs to one game at a time, until you say otherwise.
const mayChange = (cfg, exe) => { const k = known(exe); return k ? k.many || linked(cfg, exe).length > 1 : linked(cfg, exe).length > 1; };

// Remembers a walkthrough for a program. Where a program plays several games it joins the others, with the window title it had.
function link(cfg, exe, game, { title = '', add = false } = {}) {
  exe = exeName(exe); const old = linkOf(cfg, exe), one = { item: game.id, title: game.title };
  if (!shared(cfg, exe) && !(add && old && old.item !== game.id)) { cfg.gameLinks[exe] = one; return; }
  const key = meaning(exe, title).key, all = linked(cfg, exe).map(g => ({ ...g, windows: g.windows.filter(w => w !== key) })), had = all.find(g => g.item === game.id);
  const now = { ...one, windows: [...(key ? [key] : []), ...(had ? had.windows : [])].slice(0, 12) };
  cfg.gameLinks[exe] = { ...one, games: [now, ...all.filter(g => g.item !== game.id)].slice(0, 60), ...(old && old.how ? { how: old.how } : {}) };
}
// Forgets a program, or only one of its walkthroughs. One that is left over in an ordinary program is an ordinary link again.
function unlink(cfg, exe, item) {
  exe = exeName(exe); const l = linkOf(cfg, exe); if (!l) return;
  const rest = item && l.games ? l.games.filter(g => g.item !== item) : [];
  if (!rest.length) { delete cfg.gameLinks[exe]; return; }
  const first = { item: rest[0].item, title: rest[0].title };
  cfg.gameLinks[exe] = rest.length === 1 && !known(exe) ? first : { ...first, games: rest, ...(l.how ? { how: l.how } : {}) };
}
// Walkthroughs that were deleted go; one that was made again under the same title is found by it.
function refresh(cfg, exe, list) {
  const was = JSON.stringify(linkOf(cfg, exe)); let here = linked(cfg, exe).slice();
  for (const g of here) {
    if (list.some(x => x.id === g.item)) continue;
    const again = list.find(x => x.title === g.title);
    if (again && !here.some(h => h !== g && h.item === again.id)) { const l = linkOf(cfg, exe); if (l.item === g.item) l.item = again.id; g.item = again.id; } else unlinkOne(cfg, exe, g.item);
  }
  return JSON.stringify(linkOf(cfg, exe)) !== was;
}
const unlinkOne = (cfg, exe, item) => { const l = linkOf(cfg, exe); if (l && !l.games) { if (l.item === item) unlink(cfg, exe); } else unlink(cfg, exe, item); };

// For such a program: which walkthrough does this window want? { open } one, or { ask, guess, vague } with the likeliest.
function which(cfg, f, list) {
  const l = linkOf(cfg, f.exe), here = linked(cfg, f.exe).map(g => list.find(x => x.id === g.item)).filter(Boolean), m = meaning(f.exe, f.title), said = squash(f.title), how = l && l.how;
  if (how === 'same' && here.length) return { open: list.find(x => x.id === l.item) || here[0] };
  const same = key => { const all = list.filter(x => squash(x.title) === key); return all.length > 1 ? all.find(x => here.includes(x)) || null : all[0] || null; };
  const kept = m.key && linked(cfg, f.exe).find(g => g.windows.includes(m.key)), exact = m.key ? same(m.key) : null;
  const sure = kept ? here.find(x => x.id === kept.item) : exact && here.includes(exact) ? exact : null;
  if (sure && how !== 'ask') return { open: sure };
  if (!m.key && here.length === 1 && how !== 'ask' && (squash(here[0].title) === said || !cfg.gameAsk)) return { open: here[0] }; // a guide for the whole collection
  let hint = sure || exact || (m.key ? guess({ title: m.text }, list) : null);
  for (const p of m.parts) hint = hint || guess({ title: p }, list);
  return cfg.gameAsk || how === 'ask' ? { ask: true, guess: hint || null, vague: !m.key } : {};
}

// What to do about the program in front: 'nothing', 'open' the walkthrough it is linked to, look at its 'title', or 'ask'.
function decide(cfg, f) {
  if (!isGame(f, cfg.gameAllowed)) return 'nothing';
  const exe = exeName(f.exe);
  if (cfg.gameNever.includes(exe)) return 'nothing';
  if (shared(cfg, exe)) return cfg.gameAsk || has(cfg.gameLinks, exe) ? 'title' : 'nothing';
  return has(cfg.gameLinks, exe) ? 'open' : cfg.gameAsk ? 'ask' : 'nothing';
}

// Is a game in front right now? The same rule as the G badge: full screen, and not a browser, a film or anything you said isn't a game.
// A program you listed or linked to a walkthrough is a game in a window as well.
function inGame(f, cfg) {
  const exe = exeName(f && f.exe); if (!exe || (cfg.gameNever || []).includes(exe)) return false;
  if ((cfg.gameList || []).includes(exe) || has(cfg.gameLinks, exe)) return true;
  return cfg.badgeAutoHide !== 'games' && isGame(f, cfg.gameAllowed);
}
// Friends' pop-ups that came while you weren't in a game wait for the next one, but not for ever.
const stillNews = (list, now) => list.filter(t => t.bypass || now - t.born < 2 * 3600 * 1000);

// Settings as they were saved, with anything odd left out.
function tidy(cfg) {
  const links = {}, one = v => ({ item: v.item, title: String(v.title || '').slice(0, 200) });
  for (const [k, v] of Object.entries(cfg.gameLinks && typeof cfg.gameLinks === 'object' ? cfg.gameLinks : {}).slice(-300)) if (exeName(k) === k && k && k !== '__proto__' && v && Number.isInteger(v.item)) {
    links[k] = one(v); const seen = new Set();
    const all = (Array.isArray(v.games) ? v.games : []).filter(g => g && Number.isInteger(g.item) && !seen.has(g.item) && seen.add(g.item)).slice(0, 60)
      .map(g => ({ ...one(g), windows: [...new Set((Array.isArray(g.windows) ? g.windows : []).filter(w => typeof w === 'string' && w))].slice(0, 12) }));
    // A link from before 3.1 stays, as the first one of that program.
    if (known(k) || all.length > 1) { links[k].games = all.some(g => g.item === v.item) ? all : [{ ...one(v), windows: [] }, ...all]; if (v.how === 'ask' || v.how === 'same') links[k].how = v.how; }
  }
  return { gameLinks: links, gameAllowed: [...new Set((Array.isArray(cfg.gameAllowed) ? cfg.gameAllowed : []).map(exeName).filter(Boolean))].slice(-50), gameNever: [...new Set((Array.isArray(cfg.gameNever) ? cfg.gameNever : []).map(exeName).filter(Boolean))].slice(-300), gameAsk: cfg.gameAsk !== false, gameOpen: cfg.gameOpen === true };
}
module.exports = { squash, inGame, stillNews, choices, guess, decide, tidy, exeName, has, known, meaning, shared, linked, mayChange, link, unlink, refresh, which };
