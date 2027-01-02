'use strict';
const { app, BrowserWindow, WebContentsView, globalShortcut, ipcMain, Tray, Menu, screen, shell, nativeImage, nativeTheme, session, systemPreferences } = require('electron');
const { createFriends } = require('./friends');
const { createSteam } = require('./steam');
const pausing = require('./pausing');
const places = require('./places');
const colours = require('./colours');
const path = require('path');
const fs = require('fs');
const pad = require('./pad');
const firstTime = require('./setup'), { guideKey } = firstTime;
const fgMod = require('./foreground');
const games = require('./games');
let border = require('./borderless'), helper = require('./helper');
const keys = require('./keys');
const { createDares, withPad, PAD: DARE_PAD } = require('./dares');
const { NAV } = require('./nav');
const { INJECT, STATUS_LINE, DIAG, LOOKUP, cleanTitle, latestAchievement, validPayload } = require('./capture');

const TEST = process.env.GSO_TEST === '1';
if (process.env.GSO_KOFFI_CHECK === '1') { // packaging self-check: can the controller library load from the packaged app?
  try { const k = require('koffi'); console.log('KOFFI_OK', typeof k.load); } catch (e) { console.log('KOFFI_FAIL', e.message); }
  process.exit(0);
}
// Settings live in their own folder, so this never mixes with another overlay on the same PC.
const { moveOver, switchLayout, isNew, meets, createTurns } = require('./turns.js');
app.setPath('userData', process.env.GSO_USERDATA || path.join(app.getPath('appData'), 'Your Media Dashboard Overlay'));
// --quit asks the copy that is running to close (see second-instance below); this one never opens.
if (!TEST && (!app.requestSingleInstanceLock() || process.argv.includes('--quit'))) app.exit(0);

// ------------------------------------------------------------------ config
const DEFAULTS = {
  url: '',                       // your dashboard / guides home page
  opacity: 0.4,                  // overlay opacity: 0.4 = 60 % transparent
  solidOnHover: true,            // overlay turns almost solid while the mouse is over it
  hoverOpacity: 0.95,
  badgeVisible: true,
  badgeCorner: 'bottom-centre',  // the same choices as toastCorner
  badgePos: null,                // {x, y} once you drag the badge somewhere; null = use the corner
  keyHotkey: 'Control+Shift+G',  // show / hide overlay
  dismissHotkey: 'Control+Shift+X', // clear the pop-ups on screen
  dismissPadCombo: ['BACK', 'B'],   // View + B: the same
  padEnabled: true,
  padCombo: ['BACK', 'START'],   // View + Menu: show / hide overlay
  badgeHotkey: 'Control+Shift+B',// show / hide the G bar
  badgePadCombo: ['BACK', 'RB'], // View + RB: show / hide the G bar
  badgeAutoHide: 'fullscreen',     // earned (only when I earn something) | always | fullscreen (a game or full-screen app is in front) | games (only listed games)
  badgeDock: true,               // the G bar sits under the bottom of the screen, with only a lip showing, until you bring it out
  badgeTucked: true,             // where it is now: under the edge, or out
  barComes: false,               // it comes out by itself to count up, for points that came without a pop-up. Off: tucked is tucked
  barCalm: true,                 // that was switched off for everyone once, when the pop-up started to show the score
  barSeconds: 4,                 // how long it stays then, after it has counted
  takeTurns: true,               // the G bar and my pop-ups take turns when they share a spot. Off: pop-ups sit next to it
  gameList: [],                  // exe names for "games" mode, e.g. shadowofmordor.exe
  seenApps: [],                  // full-screen apps seen recently, offered in Settings
  returnFocus: true,             // when the overlay closes, put focus back on the game you were playing
  padNav: true,                  // drive the open overlay with the controller (LB/RB sections, D-pad, A, B, sticks)
  pauseGames: [],                // exe names that are paused while the overlay is open, so the controller can't reach them. You turn it on for each game
  pauseNever: [],                // found to have anti-cheat: these can't be turned on
  pauseNote: false,              // had pausing on for every game before 5.0.3: Settings says that it's for each game now
  gamePlaces: [],                // games where the pop-ups or the G bar go somewhere else: [{ item, exe, win, title, toastCorner, friendCorner, bar: { corner, pos, dock } }]
  toastEnabled: true,            // pop up a card over the game whenever an achievement unlocks
  toastCorner: 'bottom-centre',  // top-left | top-centre | top-right | bottom-left | bottom-centre | bottom-right
  toastSeconds: 8,               // over 10: how long each pop-up stays. Otherwise it's as long as reading it takes
  toastMany: false,              // up to three of my pop-ups at once. Off: one at a time
  toastHold: true,               // unlocks while you're in the overlay wait, and pop once you're back in the game
  friendEnabled: true,           // pop up your friend's unlocks (from your dashboard's Friends link)
  friendCorner: 'top-left',      // same choices as toastCorner
  friendSeconds: 8,              // how long each friend pop-up stays
  friendClear: 0.5,              // how see-through the background of friends' pop-ups is. 0 = solid
  friendInGame: true,            // only while a game is in front of you, like the G bar. The rest wait for your next game
  friendPollSeconds: 15,         // how often to ask your dashboard for news
  soundMine: true,               // short "ta-da" when one of your achievements pops
  soundFriend: true,             // a different, softer sound for your friend's
  soundVolume: 0.6,
  gameAsk: true,                 // when a new full-screen program starts: ask which walkthrough goes with it
  gameOpen: false,               // also open the overlay when a game with a walkthrough starts
  gameLinks: {},                 // { 'shadowofmordor.exe': { item, title } }: opened by itself from then on. One that plays several games also has games: [{ item, title, windows }]
  gameAllowed: [],               // browsers and video apps are left alone, except these
  gameNever: [],                 // programs that aren't games: never asked about, and no badge there
  names: {},                     // game name per guide page: { key: { name, rank } }; rank 9 = typed in Settings
  borderlessOn: false,           // experimental: games that hold the whole screen can be made borderless, so that pop-ups show over them
  borderlessAsk: true,           // try it once by itself when a game does that
  borderlessRemember: true,      // and do it by itself the next time that game starts
  colour: '',                    // the main colour of your dashboard, as far as it's known here
  ownColours: false,             // keep the overlay's own crimson, whatever your dashboard has
  savesTold: [],                 // new saves it has said something about already
  borderlessHotkey: 'Control+Shift+J', // only listened for while a game is in front
  borderlessPadCombo: ['BACK', 'LB'],  // View + LB: the same
  borderlessGames: {},           // { 'mohaa.exe': true }: these do it by themselves
  borderlessNever: [],           // and these are left alone
  screenKeeps: [],               // games that wouldn't let go of the screen: said once, then left alone until they're in a window
  borderlessHelpers: {},         // { 'game.exe': 'D:\\Games\\Old\\d3d9.dll' }: before 6.3 a file was put next to these. It's taken out
  borderlessLeaving: [],         // such files, to take out as soon as their game has closed
  borderlessTold: [],            // games whose question was shown again on the desktop
  padHoldMs: 500,
  startWithWindows: false,
  overlayBounds: null,
  last: null,                    // last active guide snapshot, shown at start-up
  setupDone: false,              // the first-time setup has been finished or skipped
  edge: 6,                       // how far the bar and the pop-ups are from the edge of the screen, in pixels. -1 = as before 4.1
  layout: 0,                     // 1 = kept from before 4.1 (moved over in 5.0), 3 = the new layout, or chosen since
  layoutNews: false,             // moved over just now: said once
  layoutBefore: null             // what "Use the new layout" replaced, to go back to
};
let cfg = { ...DEFAULTS };
const cfgPath = () => path.join(app.getPath('userData'), 'config.json');
function loadCfg() {
  let saved = null;
  try { saved = JSON.parse(fs.readFileSync(cfgPath(), 'utf8')); } catch (e) { /* nothing yet, or it can't be read */ }
  const kept = moveOver(saved && typeof saved === 'object' ? saved : null);
  cfg = { ...DEFAULTS, ...saved, ...kept, setupDone: (TEST && !process.env.GSO_FIRST) || firstTime.alreadyUsed(saved) };
  Object.assign(cfg, games.tidy(cfg)); pausing.tidy(cfg); places.tidy(cfg);
  cfg.borderlessHelpers = Object.fromEntries(Object.entries(cfg.borderlessHelpers || {}).filter(([, file]) => helper.whose(file) === 'ours')); // the game may be gone, or the file
  if (Object.keys(kept).length) writeCfg();
}
function writeCfg() {
  try { fs.mkdirSync(app.getPath('userData'), { recursive: true }); fs.writeFileSync(cfgPath(), JSON.stringify(cfg, null, 2)); } catch (e) {}
}
let saveTimer;
function saveCfg() { clearTimeout(saveTimer); saveTimer = setTimeout(writeCfg, 400); }

function normaliseUrl(u) {
  u = String(u || '').trim();
  if (!u) return '';
  if (!/^[a-z][a-z0-9+.-]*:/i.test(u)) u = 'https://' + u;
  try { const x = new URL(u); if (!['http:', 'https:', 'file:'].includes(x.protocol)) return ''; return x.href; } catch (e) { return ''; }
}
const sameSite = (a, b) => { try { return new URL(a).origin === new URL(b).origin; } catch (e) { return false; } };

// ------------------------------------------------------------------ state
let badge, overlay, site, settingsView, setupWin, cardWin, tray, padCtl;
let quitting = false, currentOpacity = 1, delta = null;
const uiSenders = new Set();
const state = () => ({
  last: cfg.last, nameManual: !!(cfg.last && cfg.names[cfg.last.href] && cfg.names[cfg.last.href].rank >= 9), delta, badgeCustom: !!spot('badgePos'), choose: choosing && { title: choosing.game.title }, badgeShown: badgeShownNow(), padNav: !!cfg.padNav && padStatus.connected.length > 0, fg: fgState, fgAvailable: !!(fgCtl && fgCtl.available), overlayVisible: !!(overlay && overlay.isVisible()), settingsOpen: !!settingsView,
  opacity: cfg.opacity, keyHotkey: cfg.keyHotkey, dismissHotkey: cfg.dismissHotkey, friend: friendStatus,
  padLabel: cfg.padEnabled ? pad.label(cfg.padCombo) : '', hasUrl: !!cfg.url,
  held: popupsHeld() ? toastQueue.filter(t => !t.bypass).map(t => t.title) : [],
  nav: site ? { url: site.webContents.getURL(), canBack: site.webContents.navigationHistory.canGoBack(), canFwd: site.webContents.navigationHistory.canGoForward() } : null
});
function pushState() {
  const s = state();
  if (badge && !badge.isDestroyed()) badge.webContents.send('gso:state', { ...s, ...barScore(), colour: barLook.colour || coat() || '' }); lookAtBar();
  if (overlay && !overlay.isDestroyed()) overlay.webContents.send('gso:state', s);
  toSettings('state', s);
  if (tray) tray.setToolTip(s.last ? `${s.last.title}: ${fmt(s.last.earned)} / ${fmt(s.last.total)} G` : 'Your Overlay');
}
const fmt = n => (Math.round(n * 1000) / 1000).toLocaleString('en-GB');
// Windows, Settings, Accessibility, Animation effects.
const still = () => { if (TEST && global.__still !== undefined) return global.__still; try { return systemPreferences.getAnimationSettings().prefersReducedMotion; } catch (e) { return false; } };

// The G bar's picture is the game's own cover, and its colour is the guide's. Both come from your own dashboard. No cover, or an older dashboard: a plain G.
let barLook = { href: '', cover: '', colour: '' }, barLookDue = 0;
const sendLook = () => toBar({ cover: barLook.cover });
async function lookAtBar() {
  const href = cfg.last ? String(cfg.last.href) : ''; if (href === barLook.href && Date.now() < barLookDue) return;
  const same = href === barLook.href; barLookDue = Date.now() + 600000; if (!same) { barLook = { href, cover: '', colour: '' }; sendLook(); } if (!href) return;
  const mine = () => cfg.last && String(cfg.last.href) === href && barLook.href === href;
  try {
    const m = /^(https?:\/\/[^/]+)\/walkthrough\/(\d+)/.exec(href); if (!m || m[1] !== new URL(cfg.url).origin) return;
    const get = (u, accept) => withTimeout(session.fromPartition('persist:site').fetch(u, { credentials: 'include', headers: { accept } }), 8000);
    const r = await get(`${m[1]}/api/items/${m[2]}/icon`, 'application/json'); if (!r.ok) throw new Error(String(r.status));
    const j = await r.json(); let cover = '';
    if (typeof j.cover === 'string' && j.cover.startsWith('/') && new URL(j.cover, m[1]).origin === m[1]) {
      const p = await get(new URL(j.cover, m[1]).href, 'image/*'), type = (p.headers.get('content-type') || '').split(';')[0];
      if (p.ok && /^image\/(png|jpeg|webp|gif)$/.test(type)) {
        const raw = Buffer.from(await p.arrayBuffer()); let small = null; try { small = nativeImage.createFromBuffer(raw); } catch (e) {}
        if (small && !small.isEmpty()) cover = small.resize({ width: Math.min(160, small.getSize().width), quality: 'best' }).toDataURL(); else if (raw.length < 4e6) cover = `data:${type};base64,${raw.toString('base64')}`;
      }
    }
    if (!mine()) return; barLook = { href, cover, colour: /^#[0-9a-f]{6}$/i.test(j.colour || '') && j.colour.toLowerCase() !== colours.OWN ? j.colour : '' }; sendLook(); pushState();
  } catch (e) { if (mine()) barLookDue = Date.now() + 30000; }   // not signed in yet, or the dashboard is off: again in a while
}
setInterval(lookAtBar, 15000).unref?.();

// ------------------------------------------------------------------ badge
const BADGE_W = 340, BADGE_H = 104;
function createBadge() {
  badge = new BrowserWindow({
    width: BADGE_W, height: BADGE_H, frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true, backgroundThrottling: false }
  });
  uiSenders.add(badge.webContents.id);
  badge.setAlwaysOnTop(true, 'screen-saver');
  badge.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  badge.setIgnoreMouseEvents(true, { forward: true });
  badge.loadFile(path.join(__dirname, 'ui', 'badge.html'));
  badge.webContents.on('did-finish-load', () => { badgeReady = true; dockMode = null; sendLook(); if (dockOn()) showDock(); }); // from here on it hears where it belongs
  badge.once('ready-to-show', () => { placeBadge(); updateBadgeVisibility(); pushState(); });
}
// ------------------------------------------------------------------ achievement pop-ups
// A separate window (it never takes focus, and clicks go past it to the game) that shows a card for every achievement the open
// guide unlocks: what you did, then the joke with the score. One after another, unless you want up to 3 at once.
const POP_W = 400, TOAST_W = 400, TOAST_H = 640, FRIEND_H = 420, TOAST_CORNERS = ['top-left', 'top-centre', 'top-right', 'bottom-left', 'bottom-centre', 'bottom-right'];
const PopCard = require('./ui/popcard.js'); // the card itself, which guides in the browser have too
let recentPopups = [], lastToastTexts = [];
let friendWin, friendLive = [], friendQueue = [], friendUid = 0, friendStatus = { state: 'off', text: 'Off' }, friends;
let toastWin = null, toastLive = [], toastQueue = [], toastUid = 0;
const achSeen = new Map(); // guide key -> Set of unlocked achievement ids
const popped = new Set();  // guide key + achievement: shown once, whether the guide or Steam says it first
function firstPop(key, id) { const k = key + '|' + id; if (popped.has(k)) return false; popped.add(k); if (popped.size > 3000) popped.delete(popped.values().next().value); setTimeout(() => popped.delete(k), 180000); return true; }
function steamNews(n) {
  if (!cfg.toastEnabled) return;
  const seen = achSeen.get(n.key);
  if (seen && seen.has(String(n.id)) || !firstPop(n.key, String(n.id))) return; // the open guide has already shown it
  const { title, desc } = splitAch(n), quote = String(n.toast || '').trim().slice(0, 300);
  const t = { uid: ++toastUid, id: String(n.id), title, desc, game: String(n.game || ''), points: typeof n.points === 'number' ? n.points : null, quote, quoteFrom: 'steam', born: Date.now(), key: n.key, needLine: !quote, tries: 0 };
  drawIcon(t); toastQueue.push(t); toastTick(); if (t.needLine) [0, 900, 2500].forEach(ms => setTimeout(fillLines, ms));
}
// The icon the guide has drawn for this achievement, from your own dashboard. The pop-up never waits for it: until it's there, or when there is none, it shows the points.
const ICON = /^data:image\/(?:svg\+xml|png|webp);base64,[A-Za-z0-9+/=]{20,90000}$/;
async function drawIcon(t) {
  try {
    const m = /^(https?:\/\/[^/]+)\/walkthrough\/(\d+)/.exec(String(t.key || '')); if (!m || m[1] !== new URL(cfg.url).origin) return;
    const r = await withTimeout(session.fromPartition('persist:site').fetch(`${m[1]}/api/items/${m[2]}/icon?a=${encodeURIComponent(t.id)}`, { credentials: 'include', cache: 'no-store', headers: { accept: 'application/json' } }), 4000);
    const j = r.ok ? await r.json() : null; if (!j) return; // an older dashboard only has the icon, and a guide can be without one
    if (typeof j.icon === 'string' && ICON.test(j.icon)) t.icon = j.icon; if (/^#[0-9a-f]{6}$/i.test(j.colour || '') && j.colour.toLowerCase() !== colours.OWN) t.colour = j.colour;
    if ((t.icon || t.colour) && toastLive.includes(t)) sendToasts();
  } catch (e) { /* the points will do */ }
}
// The guide's own page asks what a new save is. This only says that it does, once for each save, and never takes the controller from the game.
function newSave(s) {
  const key = `${s.item}:${s.key}`.slice(0, 80); if (!cfg.toastEnabled || cfg.savesTold.includes(key)) return;
  cfg.savesTold = [...cfg.savesTold, key].slice(-60); saveCfg();
  toastQueue.push({ uid: ++toastUid, note: 'New save found', sign: '?', id: 'save', title: 'What is it?', desc: 'Nothing is ticked from it until you say. Open the guide in Your Overlay, now or later.', game: String(s.game || '').slice(0, 150), points: null, quote: '', stay: 10, born: Date.now() }); toastTick();
}
// What the dashboard's guide builder has to say: the game saved, or there's enough for the AI. Once each, and like the one above it only shows.
function builderNote(n) {
  const key = `${n.item}:${n.key}`.slice(0, 80), text = (v, most) => String(v || '').slice(0, most); if (!cfg.toastEnabled || cfg.savesTold.includes(key)) return;
  cfg.savesTold = [...cfg.savesTold, key].slice(-60); saveCfg();
  if (n.soon && overlay && !overlay.isDestroyed() && overlay.isVisible()) return; // you're looking at it already
  const b = builds(); if (b && b.item === n.item && inPlay()) return hudAlert(n);
  toastQueue.push({ uid: ++toastUid, note: text(n.head, 40) || 'Guide builder', sign: text(n.sign, 2) || '✓', id: 'builder', title: text(n.title, 80), desc: text(n.desc, 200), game: text(n.game, 150), points: null, quote: '', stay: Math.max(4, Math.min(12, Number(n.stay) || 7)), born: Date.now() }); toastTick();
}
// ------------------------------------------------------------------ guide builder mode, over a game
// Its own look: how far it is top left, an alert top right when the game has saved, and the guide builder's own page when you open the overlay.
// The G bar stays away for that game. Both windows only show, and never take focus or the controller.
let building = [], hud = {}, hudLast = '', alertTimer = null;
const HUD = { status: [300, 72], alert: [330, 84] };
const siteItem = () => { try { const m = /^\/(?:builder|walkthrough)\/(\d+)/.exec(new URL(site.webContents.getURL()).pathname); return m ? Number(m[1]) : 0; } catch (e) { return 0; } };
// The one for the game you're in: what the program is linked to, or else the page that's open.
function builds() {
  if (!building.length) return null;
  const own = nowGame && fgState && games.exeName(fgState.exe) === nowGame.exe ? nowGame : null, link = own && games.has(cfg.gameLinks, own.exe) && !games.shared(cfg, own.exe) ? cfg.gameLinks[own.exe].item : own && own.opened || 0, id = link || siteItem();
  return building.find(b => b.item === id) || null;
}
const pageFor = id => `${new URL(cfg.url).origin}/${building.some(b => b.item === id) ? 'builder/' + id : 'walkthrough/' + id}`;
const openKeys = () => [cfg.keyHotkey ? cfg.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ') : '', cfg.padEnabled && padStatus.connected.length ? pad.label(cfg.padCombo) : ''].filter(Boolean).join(', or ');
function hudWin(kind) {
  if (hud[kind] && !hud[kind].isDestroyed()) return hud[kind];
  const w = hud[kind] = new BrowserWindow({
    width: HUD[kind][0], height: HUD[kind][1], frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  uiSenders.add(w.webContents.id); w.setAlwaysOnTop(true, 'screen-saver', 1); w.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true }); w.setIgnoreMouseEvents(true);
  w.ready = new Promise(ok => w.webContents.once('did-finish-load', ok)); w.loadFile(path.join(__dirname, 'ui', 'hud.html'), { query: { kind } });
  return w;
}
function hudBounds(kind) { const d = area(), [width, height] = HUD[kind]; return { x: kind === 'alert' ? d.x + d.width - width - 14 : d.x + 14, y: d.y + 14, width, height }; }
async function hudShow(kind, data) {
  const w = hudWin(kind); w.want = true; await w.ready; if (w.isDestroyed() || !w.want) return;
  w.last = data; w.setBounds(hudBounds(kind)); if (!w.isVisible()) w.showInactive(); w.setAlwaysOnTop(true, 'screen-saver', 1); w.moveTop();
  w.webContents.send('gso:hud', { ...data, on: true, still: still() });
}
function hudHide(kind) { const w = hud[kind]; if (!w || w.isDestroyed()) return; w.want = false; if (w.isVisible()) w.hide(); w.webContents.send('gso:hud', { on: false, still: true }); }
function hudLook() {
  const b = builds(), show = !!b && inPlay() && !(overlay && overlay.isVisible()) && !quiet, key = show ? JSON.stringify([b, hudBounds('status')]) : '';
  if (key !== hudLast) { hudLast = key; if (show) hudShow('status', { dot: b.dot, title: b.title, sub: b.sub }); else hudHide('status'); updateBadgeVisibility(); }
  if (!show && hud.alert) hudHide('alert');
}
setInterval(() => { try { if (site && overlay && !overlay.isDestroyed()) hudLook(); } catch (e) {} }, 500);
function buildingNews(list) {
  building = list.filter(b => b && Number.isInteger(b.item) && b.title).slice(0, 40).map(b => ({ item: b.item, dot: ['can', 'ready', 'stop'].includes(b.dot) ? b.dot : 'not', title: String(b.title).slice(0, 60), sub: String(b.sub || '').slice(0, 80) }));
  if (!site || !overlay || overlay.isDestroyed()) return; hudLook();
  const b = builds(); if (b && !overlay.isVisible() && inPlay() && /^\/walkthrough\//.test(new URL(site.webContents.getURL() || 'about:blank').pathname) && siteItem() === b.item) site.webContents.loadURL(pageFor(b.item)).catch(() => {}); // ready before you press anything
}
function hudAlert(n) {
  clearTimeout(alertTimer); const keys = openKeys();
  hudShow('alert', { title: String(n.title).slice(0, 60), sub: n.ask ? keys && `Press ${keys}` : String(n.desc || '').slice(0, 90) });
  alertTimer = setTimeout(() => hudHide('alert'), Math.max(4, Math.min(12, Number(n.stay) || 7)) * 1000);
}
const onBuilder = id => { try { return new URL(site.webContents.getURL()).pathname === `/builder/${id}`; } catch (e) { return false; } };
function makePopWin(kind) {
  const w = new BrowserWindow({
    width: TOAST_W, height: kind === 'friend' ? FRIEND_H : TOAST_H, frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true, autoplayPolicy: 'no-user-gesture-required' }
  });
  uiSenders.add(w.webContents.id);
  w.setAlwaysOnTop(true, 'screen-saver', 2);
  w.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  w.setIgnoreMouseEvents(true, { forward: true }); // clicks reach the game, except on a card's own × (see toast-hover)
  w.loadFile(path.join(__dirname, 'ui', 'toast.html'), { query: { kind } });
  return w;
}
function createToastWin() { toastWin = makePopWin('mine'); friendWin = makePopWin('friend'); }
function cornerBox(c, h) {
  const d = area(), m = popGap();
  return { x: c.endsWith('right') ? d.x + d.width - TOAST_W - m : c.endsWith('left') ? d.x + m : Math.round(d.x + (d.width - TOAST_W) / 2), y: c.startsWith('bottom') ? d.y + d.height - h - m : d.y + m, width: TOAST_W, height: h };
}
// Mine: flush with the edge it's at, so that the card can slide out from under it. The room around the card is in the page (mineRoom).
const mineRoom = c => { const gap = popGap() + 8; return { gap, left: c.endsWith('left') ? gap : 20, right: c.endsWith('right') ? gap : 20 }; };
function mineBox(c, h) {
  const d = area(), r = mineRoom(c), w = Math.min(d.width, POP_W + r.left + r.right); h = Math.min(d.height, h + r.gap);
  return { x: c.endsWith('right') ? d.x + d.width - w : c.endsWith('left') ? d.x : Math.round(d.x + (d.width - w) / 2), y: c.startsWith('bottom') ? d.y + d.height - h : d.y, width: w, height: h };
}
function placeInTurns() {
  const mine = mineBox(spot('toastCorner'), mineH()), theirs = cornerBox(spot('friendCorner'), FRIEND_H), bottom = spot('friendCorner').startsWith('bottom');
  if (toastWin && !toastWin.isDestroyed()) toastWin.setBounds(mine);
  // Friends keep clear of the bar, also while it is away, and of my own pop-up.
  const past = r => { theirs.y = bottom ? Math.min(theirs.y, r.y - FRIEND_H + 4) : Math.max(theirs.y, r.y + r.height - 4); };
  if (cfg.badgeVisible && meets(theirs, barBox())) past(barBox());
  if (spot('friendCorner') === spot('toastCorner')) past(mine);
  if (friendWin && !friendWin.isDestroyed()) friendWin.setBounds(theirs);
}
function popBounds(c, h, mine) {
  const d = area(), m = popGap();
  let x = c.endsWith('right') ? d.x + d.width - TOAST_W - m : c.endsWith('left') ? d.x + m : Math.round(d.x + (d.width - TOAST_W) / 2);
  let y = c.startsWith('bottom') ? d.y + d.height - h - m : d.y + m, w = TOAST_W; if (mine) ({ x, y, width: w, height: h } = mineBox(c, h));
  // Keep clear of the G bar if it's in the way.
  if (badge && !badge.isDestroyed() && badge.isVisible()) {
    const b = badge.getBounds();
    if (x < b.x + b.width && x + w > b.x && y < b.y + b.height && y + h > b.y)
      y = c.startsWith('bottom') ? b.y - h + 4 : b.y + b.height - 4;
  }
  return { x, y, width: w, height: h };
}
function placeToasts() {
  if (turnsOn()) return placeInTurns();
  if (toastWin && !toastWin.isDestroyed()) toastWin.setBounds(popBounds(spot('toastCorner'), mineH(), true));
  if (friendWin && !friendWin.isDestroyed()) {
    const r = popBounds(spot('friendCorner'), FRIEND_H);
    // Sharing a corner with your own pop-ups: your friend's go underneath (or above, at the bottom).
    if (spot('friendCorner') === spot('toastCorner')) r.y += spot('friendCorner').startsWith('bottom') ? -(mineH() - 100) : (mineH() - 100);
    friendWin.setBounds(r);
  }
}
function showPopWin(w, items, corner, extra) {
  if (!w || w.isDestroyed()) return;
  w.webContents.send('gso:toasts', { corner, items, volume: cfg.soundVolume, still: still(), ...(extra || {}) });
  if (items.length) {
    if (!w.isVisible()) { placeToasts(); w.showInactive(); }
    w.setAlwaysOnTop(true, 'screen-saver', 2); w.moveTop();
  } else if (w.isVisible()) setTimeout(() => { if (w && !w.isDestroyed() && !(w === toastWin ? toastLive : friendLive).length) w.hide(); }, 600);
}
// One card (its ×), or everything on screen and waiting (the shortcut).
function dismissPopups(kind, uid) {
  if (kind === undefined) dares.ignore();
  const keep = t => uid !== undefined && t.uid !== uid;
  if (kind !== 'friend' && turnsOn()) {
    if (uid === undefined) { toastQueue = []; turns.drop(); }
    else if (toastLive.length > 1) { toastLive = toastLive.filter(keep); sendToasts(); }          // the others that came with it stay
    else if (!toastLive.some(keep)) turns.drop(turns.live ? turns.live.uid : uid);
  }
  else if (kind !== 'friend') { toastLive = toastLive.filter(keep); if (uid === undefined) toastQueue = []; sendToasts(); }
  if (kind !== 'mine') { friendLive = friendLive.filter(keep); if (uid === undefined) friendQueue = []; sendFriendToasts(); }
  for (const w of [toastWin, friendWin]) if (w && !w.isDestroyed()) w.setIgnoreMouseEvents(true, { forward: true });
  pushState(); toastTick();
}
// What the ring and the number show. The last one ends on the score as it is now, and the ones before it that much lower.
// Steam can be quicker than the guide: then the points aren't in the score yet, and they come on top of it.
const owed = new Map(); // guide key + achievement -> { key, points, at }: shown already, before the guide had counted it
function scoreOf(t) {
  if (t.note) return null; const r = v => Math.max(0, Math.round(v * 1000) / 1000), pts = Number.isFinite(t.points) ? t.points : 0;
  if (t.test) return { before: t.test.from.earned, after: t.test.to.earned, total: t.test.to.total };
  const L = cfg.last; if (!L || !t.key || L.href !== t.key || !(L.total > 0)) return null;
  const seen = achSeen.get(t.key), counted = x => !!seen && seen.has(x.id), later = [...toastLive.slice(toastLive.indexOf(t) + 1), ...toastQueue].filter(x => !x.note && x.key === t.key && counted(x)).reduce((n, x) => n + (x.points || 0), 0);
  if (counted(t)) { const after = Math.min(L.total, r(L.earned - later)); return { before: r(after - pts), after, total: L.total }; }
  return { before: r(L.earned), after: Math.min(L.total, r(L.earned + pts)), total: L.total, early: true };
}
// How long it stays is the card's own business: what you did, then the joke. Yours is only a longer time.
function plan(t) { t.until = t.shownAt + (t.late || 0) + (t.note ? (t.stay || 6) * 1000 : Math.max(PopCard.time({ joke: t.quote }), cfg.toastSeconds > 10 ? cfg.toastSeconds * 1000 : 0)); }
function sendToasts() {
  toastMore = behind(); const coat_ = coat();
  const items = toastLive.map(t => { const score = scoreOf(t); if (score) { t.told = true; if (score.early) owed.set(t.key + '|' + t.id, { key: t.key, points: t.points || 0, at: Date.now() }); } if (t.shownAt) plan(t); return { ...t, mates: null, log: null, colour: t.colour || coat_ || '', score }; });
  showPopWin(toastWin, items, spot('toastCorner'), { ...mineRoom(spot('toastCorner')), clicks: !gameInFront(), more: toastMore, fit: fit() });
}
// Over a game there's nothing to press. At the desktop, or with the overlay open, there's an × to click.
const gameInFront = () => !!(fgCtl && fgCtl.available) && !(overlay && !overlay.isDestroyed() && overlay.isVisible()) && games.inGame(fgState, cfg);
function sendFriendToasts() { showPopWin(friendWin, friendLive, spot('friendCorner'), { kind: 'friend', clear: cfg.friendClear }); }
// While you're using the overlay (and the game is paused behind it), new unlocks wait. They pop when you
// close it, just after the game is back, each with its full time on screen.
let popupsReleaseAt = 0;
function popupsHeld() {
  if (quiet) return true;
  return !!(cfg.toastHold && overlay && !overlay.isDestroyed() && (overlay.isVisible() || hiding));
}
function releasePopups(delay) { popupsReleaseAt = Date.now() + delay; setTimeout(toastTick, delay + 10); }
const popupsWait = () => popupsHeld() || Date.now() < popupsReleaseAt;
function toastTick() {
  if (quitting) return;
  const now = Date.now();
  const hold = popupsHeld() || now < popupsReleaseAt;
  if (turnsOn()) {
    const waiting = toastQueue.length; turns.kick(); friendTick(hold); if (dockOn()) showDock(true);
    if (toastLive.length && behind() !== toastMore) sendToasts();
    if (toastQueue.length !== waiting || (hold && waiting && !toastHeldShown)) { toastHeldShown = hold && toastQueue.length > 0; pushState(); }
    return;
  }
  const before = toastLive.length;
  toastLive = toastLive.filter(t => t.until > now);
  let changed = toastLive.length !== before || (toastLive.length > 0 && behind() !== toastMore);
  const heldBefore = toastQueue.length;
  let rang = false;
  while (toastLive.length < (cfg.toastMany ? 3 : 1) && toastQueue.length) {
    const i = hold ? toastQueue.findIndex(t => t.bypass) : 0;
    if (i < 0) break;
    const t = toastQueue.splice(i, 1)[0];
    t.shownAt = Date.now(); t.late = !cfg.toastMany && before ? PopCard.OUT : 0; plan(t); toastLive.push(t); changed = true;
    t.sound = t.ring && cfg.soundMine ? t.ring : !t.note && !rang && cfg.soundMine ? 'mine' : null; if (!t.note) rang = true;
    recentPopups.push(t.log = { title: t.title, victoryLine: t.quote ? t.quoteFrom || 'its own' : 'still looking', at: new Date().toISOString() }); recentPopups = recentPopups.slice(-6); }
  if (changed) sendToasts();
  friendTick(hold);
  if (toastQueue.length !== heldBefore || (hold && toastQueue.length && !toastHeldShown)) { toastHeldShown = hold && toastQueue.length > 0; pushState(); }
}
let toastHeldShown = false;
setInterval(toastTick, 200);
function splitAch(a) {
  const full = String(a.title || '').trim(), i = full.indexOf(' - ');
  return { title: i > 0 ? full.slice(0, i).trim() : full, desc: i > 0 ? full.slice(i + 3).trim() : String(a.description || '').trim() };
}
// The guide's own pop-up often has an extra line (a quote or hint): copy it if we can see it on the page.
function quoteFrom(texts, t) {
  const low = t.title.toLowerCase();
  const hit = texts.find(x => x.toLowerCase().includes(low));
  if (!hit) return null;
  const lines = hit.split(/\n+/).map(x => x.trim()).filter(x => x.length > 1 &&
    !/achievement|unlocked/i.test(x) && !/^(×|x|dismiss|close|ok)$/i.test(x) && !/^\+?\d[\d.,]*\s*G$/i.test(x) &&
    x.toLowerCase() !== low && x.toLowerCase() !== t.desc.toLowerCase() && x.toLowerCase() !== String(t.game || '').toLowerCase() &&
    !x.toLowerCase().includes(low));
  return lines.length ? lines.join(' ').slice(0, 240) : '';
}
function detectUnlocks(key, list, game, texts) {
  const earned = list.filter(a => a && a.title && a.earned !== false && a.earnedAt !== null && a.earnedAt !== false);
  const ids = earned.map(a => String(a.id || a.title));
  const seen = achSeen.get(key);
  achSeen.set(key, new Set(ids));
  if (achSeen.size > 100) achSeen.delete(achSeen.keys().next().value);
  if (!seen || !cfg.toastEnabled) return; // first look at a guide: that's what you already had, not new unlocks
  let fresh = earned.filter((a, i) => !seen.has(ids[i]));
  if (!fresh.length) return;
  const at = a => { const t = Date.parse(a.earnedAt); return Number.isFinite(t) ? t : 0; };
  fresh = fresh.sort((a, b) => at(a) - at(b)).slice(-5); // a big batch (restore/sync) only pops the latest five
  for (const a of fresh) {
    if (!firstPop(key, String(a.id || a.title))) continue;
    const { title, desc } = splitAch(a);
    const t = { uid: ++toastUid, id: String(a.id || a.title), title, desc, game, points: typeof a.points === 'number' ? a.points : null, quote: '', born: Date.now(), key, needLine: true, tries: 0 };
    drawIcon(t); toastQueue.push(t);
  }
  toastTick();                        // the pop-up goes up straight away…
  [0, 900, 2500].forEach(ms => setTimeout(fillLines, ms)); // …and its joke is there by the time it's needed
}
// Victory lines: looked up after the pop-up is already showing, so a slow or unusual page can never hold it back.
// Best source is the guide's own achievement data; failing that, the text of the guide's own on-page pop-up.
let filling = false, lastLookup = null;
async function fillLines() {
  if (filling || !site) return;
  const items = toastLive.concat(toastQueue).filter(t => t.needLine && t.tries < 3);
  if (!items.length) return;
  filling = true;
  const t0 = Date.now(), want = items.map(t => ({ uid: t.uid, id: t.id, title: t.title, desc: t.desc }));
  const found = {}, texts = lastToastTexts.slice(), frameLog = [];
  try {
    let frames = []; try { frames = site.webContents.mainFrame.framesInSubtree.filter(f => !(f.isDestroyed && f.isDestroyed())); } catch (e) {}
    // The guide's own frames: everything but the dashboard page itself, unless the guide is the page.
    const targets = frames.length > 1 ? frames.filter(f => f !== site.webContents.mainFrame) : frames;
    for (const f of targets.slice(0, 8)) {
      const f0 = Date.now();
      try {
        const got = await withTimeout(f.executeJavaScript(LOOKUP(want)), 700);
        if (got && typeof got === 'object') {
          for (const [k, v] of Object.entries(got.data || {})) if (!found[k] && typeof v === 'string' && v) found[k] = v;
          for (const x of got.toasts || []) if (typeof x === 'string') texts.push(x);
        }
        frameLog.push({ url: String(f.url || '').slice(0, 60), ms: Date.now() - f0, found: got && got.data ? Object.keys(got.data).length : 0 });
      } catch (e) { frameLog.push({ url: String(f.url || '').slice(0, 60), ms: Date.now() - f0, error: String(e && e.message || e).slice(0, 80) }); }
    }
  } finally { filling = false; }
  let changed = false;
  for (const t of items) {
    t.tries++;
    let q = found[t.uid], from = 'data';
    if (!q) { const p = quoteFrom(texts, t); if (p) { q = p; from = 'page'; } }
    if (q) { t.quote = q; t.quoteFrom = from; if (t.shownAt) plan(t); t.needLine = false; changed = true; if (t.log) t.log.victoryLine = from; }
    else if (t.tries >= 3) { t.needLine = false; if (t.log) t.log.victoryLine = 'not found'; }
  }
  lastLookup = { at: new Date().toISOString(), ms: Date.now() - t0, frames: frameLog };
  if (changed && toastLive.length) sendToasts();
}
function testToast() {
  const g = cfg.last ? cfg.last.title : 'Your game';
  if (turnsOn()) { // the whole sequence. The score is made up from the real one, which stays as it is
    const a = cfg.last && cfg.last.total >= cfg.last.earned + 2 ? cfg.last : { ...(cfg.last || { title: g, href: '', objTotal: 40, completed: 9 }), earned: cfg.last ? Math.max(0, cfg.last.total - 2) : 240, total: cfg.last ? cfg.last.total : 1000 };
    const more = a.completed != null && a.objTotal && a.completed < a.objTotal ? 1 : 0;
    toastQueue = toastQueue.filter(t => !t.test);
    toastQueue.push({ uid: ++toastUid, bypass: true, id: 'test', title: 'Pop-up check', desc: 'This is how an unlock will look over your game.', game: g, points: 2, quote: 'And this is where the joke goes. Your real score doesn’t change.', test: { from: a, to: { ...a, earned: Math.round((a.earned + 2) * 1000) / 1000, completed: a.completed == null ? null : a.completed + more, latest: { title: 'Pop-up check', points: 2 } } } });
    return toastTick();
  }
  toastQueue.push({ uid: ++toastUid, bypass: true, id: 'test', title: 'Pop-up check', desc: 'This is how an unlock will look over your game.', game: g, points: 20, quote: 'Move it under Settings → Achievement pop-ups.' });
  toastTick();
}
// ------------------------------------------------------------------ friend pop-ups (their own corner, own sound)
// Friends' pop-ups only come while you're in a game yourself. Where that can't be told, they come as they always did.
const friendsWait = () => cfg.friendInGame !== false && !!(fgCtl && fgCtl.available) && !games.inGame(fgState, cfg);
function friendTick(hold) {
  const now = Date.now(), before = friendLive.length;
  const wait = friendsWait();
  friendLive = friendLive.filter(t => t.until > now && !(wait && !t.bypass)); // out of the game: off the screen
  friendQueue = games.stillNews(friendQueue, now);
  let changed = friendLive.length !== before, rang = false;
  while (friendLive.length < 3 && friendQueue.length) {
    const i = hold || wait ? friendQueue.findIndex(t => t.bypass) : 0;
    if (i < 0) break;
    const t = friendQueue.splice(i, 1)[0];
    t.shownAt = now; t.until = now + cfg.friendSeconds * 1000; friendLive.push(t); changed = true;
    t.sound = !rang && cfg.soundFriend ? 'friend' : null; rang = true;
  }
  if (changed) sendFriendToasts();
}
function friendNews(items) {
  if (!cfg.friendEnabled) return;
  for (const it of items) friendQueue.push({ uid: ++friendUid, kind: 'friend', born: Date.now(), ...it });
  if (friendQueue.length > 12) friendQueue = friendQueue.slice(-12);
  toastTick();
}
async function friendTest() {
  const known = friends ? await friends.anyFriend() : null;
  const name = known ? known.name : 'Your friend', avatar = known ? known.avatar : null;
  friendQueue.push({ uid: ++friendUid, kind: 'friend', bypass: true, who: name, avatar, title: 'Pop-up check', desc: 'This is how your friend’s unlocks will look.', game: cfg.last ? cfg.last.title : 'Their game', points: 15 });
  toastTick();
}
function startFriends() {
  friends = createFriends({
    getSession: () => session.fromPartition('persist:site'), getCfg: () => cfg, withTimeout,
    storePath: path.join(app.getPath('userData'), 'friend-seen.json'),
    onNew: friendNews, onStatus: s => { const was = friendStatus.state; friendStatus = s; if (s.state !== was) pushState(); },
  });
  friends.restart();
  createSteam({ getSession: () => session.fromPartition('persist:site'), getCfg: () => cfg, withTimeout, guideKey, onNew: steamNews, onSave: newSave, onNote: builderNote, onBuilding: buildingNews, onDare: n => { if (cfg.toastEnabled) dares.add(n); } }).start();
}

const MARGIN = 14, SNAP = 24;
// A full-screen game covers the taskbar, so there the edge is the screen's own. Otherwise things stay above the taskbar.
const oldEdge = () => cfg.edge < 0, inFull = () => !oldEdge() && !!(fgState && fgState.fullscreen);
// In a windowed game the edges are the edges of that window. gameBox: the part the game draws in, or null.
let gameBox = null;
const MIN_BOX = { width: TOAST_W + 20, height: 360 };
const touches = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
function boxOf(f) {
  if (!f || !f.h || f.exe === 'desktop' || !knownGame(f)) return null;
  let b = border.inside(f.h); if (!b || b.width < 50) return null; if (process.platform === 'win32') b = screen.screenToDipRect(null, b);
  const d = screen.getDisplayMatching(b).bounds, x = Math.max(b.x, d.x), y = Math.max(b.y, d.y), right = Math.min(b.x + b.width, d.x + d.width), bottom = Math.min(b.y + b.height, d.y + d.height);
  if (right - x >= d.width - 4 && bottom - y >= d.height - 4 && d.x === screen.getPrimaryDisplay().bounds.x && d.y === screen.getPrimaryDisplay().bounds.y) return null; // the whole screen: as always
  return right - x < MIN_BOX.width || bottom - y < MIN_BOX.height ? null : { x, y, width: right - x, height: bottom - y };
}
function boxTick() {
  if (!fgCtl || !fgCtl.available || blBusy) return;
  for (const [w, n] of [[toastWin, toastLive.length], [friendWin, friendLive.length], [askWin, 1]]) if (n && w && !w.isDestroyed() && w.isVisible()) w.moveTop();
  const f = fgCtl.foreground(); keyFront = !!f && !ownPids().includes(f.pid) && surelyGame(f); if (!f || ownPids().includes(f.pid)) return; // the overlay itself is in front: the game is still where it was
  const now = boxOf(f), windowed = !f.fullscreen && isPlayed(f) && knownGame(f);
  if (fgState && games.exeName(fgState.exe) === games.exeName(f.exe) && !!fgState.windowed !== windowed) { fgState.windowed = windowed; noticeGame(); updateBadgeVisibility(); pushState(); }
  if (JSON.stringify(now) === JSON.stringify(gameBox)) return;
  gameBox = now; if (!drag) placeBadge(); placeToasts(); if (askWin && !askWin.isDestroyed()) askWin.setBounds(askPlace(askWin.getBounds().height));
}
setInterval(() => { try { boxTick(); } catch (e) {} }, 400);
const playing = f => !!(f && (f.fullscreen || f.windowed));
// An old game can put the screen in a lower resolution, and then everything over it is drawn bigger. This is how much smaller the cards have to be to look the same
// as on the desktop. The biggest the screen has been is taken for its own size.
let deskSize = 0;
const sizeNow = () => { const b = TEST && global.__screen || screen.getPrimaryDisplay().bounds; return Math.min(b.width, b.height); };
const fit = () => { try { const now = sizeNow(); deskSize = Math.max(deskSize, now); return Math.max(.5, Math.round(now / deskSize * 100) / 100); } catch (e) { return 1; } };
setInterval(() => { if (app.isReady()) fit(); }, 3000).unref?.();
const area = d => { if (!d && gameBox) return gameBox; d = d || screen.getPrimaryDisplay(); const w = TEST && global.__taskbar ? { ...d.bounds, height: d.bounds.height - global.__taskbar } : d.workArea; return inFull() ? d.bounds : w; };
const barGap = () => oldEdge() ? MARGIN : cfg.edge - 6;  // the window is 6 px bigger than the bar on every side
const popGap = () => oldEdge() ? MARGIN - 8 : cfg.edge - 8; // and 8 px bigger than a pop-up
// ------------------------------------------------------------------ the pop-up and the G bar, in turns (the order is in turns.js)
// Every position is asked for here: the game in front of you can have places of its own (places.js).
let placed = null; // that game, or null at the desktop
const spot = k => places.of(cfg, placed, k);
const SPOTS = ['toastCorner', 'friendCorner', 'badgeCorner', 'badgePos', 'badgeDock'];
function gameHere() {
  if (!playing(fgState)) return null;
  const exe = games.exeName(fgState.exe), n = nowGame && nowGame.exe === exe ? nowGame : null;
  if (cfg.gameNever.includes(exe) || (!cfg.gameList.includes(exe) && firstTime.leftAlone(exe, cfg.gameAllowed))) return null;
  return places.gameOf(cfg, { exe, title: n && n.title || fgState.title, opened: n && n.opened });
}
// Runs whatever may change the places, then moves what has to move. A pop-up that's on screen comes along, or comes back.
function rearrange(change) {
  const sig = () => JSON.stringify(SPOTS.map(spot)), was = sig(), docked = dockOn(), turned = turnsOn(), before = placed && JSON.stringify(placed);
  change();
  if (sig() !== was) {
    if (turnsOn() !== turned || dockOn() !== docked) { if (toastLive.length && turned) toastQueue.unshift(...toastLive.filter(t => !t.test && !t.note)); startTurns(); }
    if (!drag) placeBadge();
    placeToasts(); if (toastLive.length) sendToasts(); if (friendLive.length) sendFriendToasts();
    buildTrayMenu(); pushState();
  }
  if (sig() !== was || (placed && JSON.stringify(placed)) !== before) tellPlaces();
}
function lookPlaces() { rearrange(() => { placed = gameHere(); }); if (choosing && (!placed || placed.title !== choosing.game.title)) chosen(); }
const placesInfo = () => ({ game: placed && { title: placed.title }, own: { toastCorner: places.has(cfg, placed, 'toastCorner'), friendCorner: places.has(cfg, placed, 'friendCorner'), bar: places.has(cfg, placed, 'bar') },
  now: Object.fromEntries(SPOTS.map(k => [k, spot(k)])), rows: places.rows(cfg, placed) });
function tellPlaces() { toSettings('places', placesInfo()); }
function setPlace(what, v) { rearrange(() => { places.set(cfg, placed, what, v); }); saveCfg(); tellPlaces(); return placesInfo(); }
// After dragging the G bar in a game: is that for every game, or only for this one? It's for every game until you say otherwise.
let choosing = null;
function chosen(which) {
  const c = choosing; if (!c) return; clearTimeout(c.timer); choosing = null;
  if (which === 'game') rearrange(() => { cfg.badgePos = c.before; places.set(cfg, placed, 'bar', { corner: cfg.badgeCorner, pos: c.pos, dock: cfg.badgeDock }); });
  saveCfg(); buildTrayMenu(); pushState(); tellPlaces();
}
const mineH = () => cfg.toastMany ? TOAST_H : 330; // room for three pop-ups, or for one
let barView = null, barHide = null;
// Tucked under the bottom of the screen: the window ends where the screen does, and the bar slides down inside it until only a lip is left.
const LIP = 10, BAR = BADGE_H - 12, ARROW = 30, SLIDE = 280;
const dockOn = () => !!spot('badgeDock') && cfg.badgeAutoHide !== 'earned' && !spot('badgePos') && spot('badgeCorner').startsWith('bottom');
const dockGap = () => barGap() + 6;
let dareUp = false;            // a dare has the bar's spot
let dockMode = 'gone', lipAway = false, barHover = false, badgeReady = false;
function dockBounds() { const d = area(), h = BAR + ARROW + dockGap(); return { x: cornerPos().x, y: d.y + d.height - h, width: BADGE_W, height: h }; }
const toBar = d => { if (badge && !badge.isDestroyed()) badge.webContents.send('gso:bar', d); };
function showDock(quiet) {   // quiet: nothing is going on with a pop-up, as far as the caller knows
  if (!badge || badge.isDestroyed() || !badgeReady) return;
  if (turns.barOn || (quiet && ['rest', 'stay', 'bar', 'leave'].includes(turns.step))) lipAway = false;
  const mode = turns.barOn ? 'out' : badgeShownNow() && !lipAway && !dareUp ? 'lip' : 'gone';
  if (mode === dockMode) return;
  dockMode = mode; clearTimeout(barHide); barHide = null;
  const ms = still() ? 0 : SLIDE, tell = () => toBar({ dock: mode, gap: dockGap(), lip: LIP, ms });
  if (mode === 'gone') { tell(); hoverBar(false); barHide = setTimeout(() => { if (dockMode === 'gone' && dockOn() && !badge.isDestroyed()) badge.hide(); }, ms ? ms + 40 : 0); return; }
  if (!badge.isVisible()) { placeBadge(); toBar({ dock: 'gone', gap: dockGap(), lip: LIP, ms: 0 }); badge.showInactive(); badge.setAlwaysOnTop(true, 'screen-saver'); setTimeout(() => { if (dockMode === mode) tell(); }, 30); } else tell();
  if (overlay && overlay.isVisible()) badge.moveTop();
}
// Is the mouse on the bar, or on its lip? Then its arrow shows. Only looked at while there is a bar.
function hoverBar(on) { if (on !== barHover) { barHover = on; toBar({ hover: on }); if (!on && !drag) badge.setIgnoreMouseEvents(true, { forward: true }); } }
setInterval(() => {
  if (!badge || badge.isDestroyed() || !dockOn() || dockMode === 'gone') return barHover && hoverBar(false);
  const b = dockBounds(), c = cursorPoint(), bottom = b.y + b.height, up = dockMode === 'out' ? BAR + dockGap() + (barHover ? ARROW : 0) : barHover ? LIP + ARROW : LIP + 4;
  hoverBar(c.x >= b.x + 6 && c.x < b.x + b.width - 6 && c.y >= bottom - up && c.y <= bottom + 2);
}, 120).unref?.();
function bringBar(out) {
  cfg.badgeTucked = !out; if (out) cfg.badgeVisible = true; saveCfg();
  if (!out && turns.barOn && turns.step !== 'rest') turns.hide();
  updateBadgeVisibility(); buildTrayMenu(); pushState();
}
const turnsOn = () => !!cfg.takeTurns || cfg.badgeAutoHide === 'earned' || dockOn();
const barBox = () => { const p = spot('badgePos') && onSomeScreen(spot('badgePos')) ? spot('badgePos') : cornerPos(); return { x: p.x, y: p.y, width: BADGE_W, height: BADGE_H }; };
const barScore = () => !turnsOn() || !barView ? { still: still() } : { last: barView.score, delta: null, count: barView.count, still: still() };
const turns = createTurns({
  next() { const i = popupsWait() ? toastQueue.findIndex(t => t.bypass) : 0; if (i < 0 || !toastQueue.length) return null;
    const t = toastQueue.splice(i, 1)[0]; t.mates = [];                                           // the ones that come up together with it
    while (cfg.toastMany && !t.note && !t.bypass && t.mates.length < 2 && toastQueue.length && !toastQueue[0].note && !toastQueue[0].bypass) t.mates.push(toastQueue.shift());
    return t; },
  waiting: () => toastQueue.length, held: popupsWait, shared: () => meets(mineBox(spot('toastCorner'), mineH()), barBox()),
  kept: () => badgeShownNow() && !dareUp && !(dockOn() && cfg.badgeTucked), allowed: () => !!cfg.badgeVisible && !(inPlay() && builds()) && (!dockOn() || !cfg.badgeTucked || !!cfg.barComes), still,
  away() { if (!dockOn()) return false; const was = dockMode === 'lip'; lipAway = true; if (was) showDock(); return was; }, real: () => cfg.last,
  left: t => t.until - Date.now(), told: t => !!t.told, gap: () => still() ? 0 : PopCard.OUT + 90,
  stays: () => cfg.barSeconds,
  pop(t) { const late = toastLive.length ? PopCard.OUT : 0; toastLive = t ? [t, ...(t.mates || [])] : []; toastLive.forEach(x => { x.late = late; startPop(x); }); sendToasts(); pushState(); },
  bar: showBar,
  draw(score, how) { barView = { score, count: how.count || how.plus ? { at: Date.now() + Math.random(), animate: !!how.count, plus: how.plus || 0 } : barView && barView.count }; pushState(); },
});
let toastMore = 0;
const behind = () => (!turnsOn() && cfg.toastMany) || popupsWait() ? 0 : toastQueue.filter(t => !t.note).length;
function startPop(t) {
  t.shownAt = Date.now(); plan(t); t.sound = t.ring && cfg.soundMine ? t.ring : !t.note && cfg.soundMine ? 'mine' : null;
  recentPopups.push(t.log = { title: t.title, victoryLine: t.quote ? t.quoteFrom || 'its own' : 'still looking', at: new Date().toISOString() }); recentPopups = recentPopups.slice(-6);
}
// Fades the bar in or out. It never takes focus: showInactive, on a window that can't be focused.
function showBar(on, ms) {
  if (!badge || badge.isDestroyed()) return;
  if (dockOn()) return showDock();
  clearTimeout(barHide); barHide = null;
  if (on) {
    if (!badge.isVisible()) { placeBadge(); badge.webContents.send('gso:bar', { on: false, ms: 0 }); badge.showInactive(); badge.setAlwaysOnTop(true, 'screen-saver'); }
    if (overlay && overlay.isVisible()) badge.moveTop();
    setTimeout(() => { if (!badge.isDestroyed()) badge.webContents.send('gso:bar', { on: turns.barOn || !turnsOn(), ms }); }, 20);
  } else {
    badge.webContents.send('gso:bar', { on: false, ms });
    if (!ms) badge.hide(); else barHide = setTimeout(() => { if (!badge.isDestroyed() && !turns.barOn) badge.hide(); }, ms + 40);
  }
}
function cornerPos() {
  const d = area(), m = barGap(), c = spot('badgeCorner');
  return {
    x: c.endsWith('right') ? d.x + d.width - BADGE_W - m : c.endsWith('left') ? d.x + m : Math.round(d.x + (d.width - BADGE_W) / 2),
    y: c.startsWith('bottom') ? d.y + d.height - BADGE_H - m : d.y + m
  };
}
// Keep the badge fully on the monitor it's on, and snap it to the edges when it's close.
function settle(x, y) {
  const disp = screen.getDisplayNearestPoint({ x: Math.round(x + BADGE_W / 2), y: Math.round(y + BADGE_H / 2) });
  const b = disp.bounds;
  x = Math.min(Math.max(x, b.x), b.x + b.width - BADGE_W);
  y = Math.min(Math.max(y, b.y), b.y + b.height - BADGE_H);
  const m = barGap(), L = b.x + m, R = b.x + b.width - BADGE_W - m, T = b.y + m, B = b.y + b.height - BADGE_H - m;
  if (Math.abs(x - L) < SNAP) x = L; else if (Math.abs(x - R) < SNAP) x = R;
  if (Math.abs(y - T) < SNAP) y = T; else if (Math.abs(y - B) < SNAP) y = B;
  return { x: Math.round(x), y: Math.round(y) };
}
function onSomeScreen(p) {
  return screen.getAllDisplays().some(d => p.x >= d.bounds.x - 20 && p.y >= d.bounds.y - 20 &&
    p.x + BADGE_W <= d.bounds.x + d.bounds.width + 20 && p.y + BADGE_H <= d.bounds.y + d.bounds.height + 20);
}
function placeBadge() {
  if (!badge) return;
  if (dockOn()) return badge.setBounds(dockBounds());
  const p = spot('badgePos') && onSomeScreen(spot('badgePos')) ? spot('badgePos') : cornerPos(); // a monitor that's gone falls back to the corner
  badge.setBounds({ x: p.x, y: p.y, width: BADGE_W, height: BADGE_H });
}
// Dragging: the badge's grip reports press/release; while held, the badge follows the cursor.
let drag = null;
const cursorPoint = () => (TEST && global.__fakeCursor) || screen.getCursorScreenPoint();
function dragStart(ox, oy) {
  if (dockOn()) return; // under the edge it has no grip
  dragEnd(false);
  badge.setIgnoreMouseEvents(false);
  drag = { ox: +ox || 0, oy: +oy || 0, timer: setInterval(() => {
    const c = cursorPoint();
    badge.setBounds({ x: Math.round(c.x - drag.ox), y: Math.round(c.y - drag.oy), width: BADGE_W, height: BADGE_H });
  }, 16), safety: setTimeout(() => dragEnd(true), 30000) };
}
function dragEnd(keep = true) {
  if (!drag) return;
  clearInterval(drag.timer); clearTimeout(drag.safety); drag = null;
  if (!keep) return;
  const b = badge.getBounds(), p = settle(b.x, b.y);
  badge.setBounds({ ...p, width: BADGE_W, height: BADGE_H });
  if (places.has(cfg, placed, 'bar')) places.set(cfg, placed, 'bar', { ...places.now(cfg, placed, 'bar'), pos: p });
  else {
    const before = choosing ? choosing.before : cfg.badgePos; cfg.badgePos = p;
    if (placed) { if (choosing) clearTimeout(choosing.timer); choosing = { game: placed, before, pos: p, timer: setTimeout(() => chosen(), 12000) }; }
  }
  saveCfg(); buildTrayMenu(); pushState();
  toSettings('state', state()); tellPlaces();
}
function resetBadgePosition() {
  dragEnd(false); if (choosing) { clearTimeout(choosing.timer); choosing = null; }
  rearrange(() => { if (places.has(cfg, placed, 'bar')) places.set(cfg, placed, 'bar', { ...places.now(cfg, placed, 'bar'), pos: null }); else cfg.badgePos = null; });
  saveCfg(); placeBadge(); buildTrayMenu(); pushState(); tellPlaces();
}
// ------------------------------------------------------------------ when the badge shows
// Shown = your on/off switch AND (overlay open OR "always" OR a game is in front), with a hotkey override
// for "show it now" outside a game. The override clears when you go in or out of a game.
let fgCtl = null, fgState = null, override = null, lastAllow = null;
function autoAllows() { return cfg.badgeAutoHide === 'earned' ? false : inPlay(); } // earned: by itself never, only when it's its turn
function inPlay() {
  if (quiet) return false; // it has the screen to itself, and showing something over it only makes it flicker
  if (cfg.badgeAutoHide === 'earned') return playing(fgState);
  if (overlay && !overlay.isDestroyed() && overlay.isVisible()) return true;
  if (cfg.badgeAutoHide === 'always' || !fgCtl || !fgCtl.available) return true; // no detection: just show
  const f = fgState || {};
  if (cfg.gameNever.includes(games.exeName(f.exe)) || (f.fullscreen && firstTime.leftAlone(f.exe, cfg.gameAllowed))) return false; // you said it isn't a game, or it's a browser or a film
  if (cfg.badgeAutoHide === 'games') return !!f.exe && (cfg.gameList.includes(f.exe) || games.has(cfg.gameLinks, f.exe));
  return playing(f);
}
function badgeShownNow() { if (inPlay() && builds()) return false; return !!cfg.badgeVisible && (override === 'shown' || autoAllows()); }
function updateBadgeVisibility() {
  if (!badge || badge.isDestroyed()) return;
  const allow = inPlay();
  if (lastAllow !== null && allow !== lastAllow) override = null;
  lastAllow = allow;
  if (turnsOn()) { turns.look(); if (dockOn()) showDock(true); return; }
  const show = badgeShownNow();
  if (show && !badge.isVisible()) { placeBadge(); badge.showInactive(); badge.setAlwaysOnTop(true, 'screen-saver'); }
  else if (!show && badge.isVisible()) badge.hide();
}
function setBadgeVisible(v) {
  cfg.badgeVisible = !!v; override = null; saveCfg();
  if (!v && turnsOn() && turns.barOn) turns.hide();
  updateBadgeVisibility(); buildTrayMenu(); pushState();
}
// Hotkey: hide it if it's showing; show it if it's hidden (even outside a game, until you next go in/out of one).
function toggleBadge() {
  if (inPlay() && builds()) return; // the status top left is there instead
  if (dockOn()) { // out from under the edge, and back
    if (!badgeShownNow()) { cfg.badgeVisible = true; if (!badgeShownNow()) override = 'shown'; return bringBar(true); }
    return bringBar(!turns.barOn);
  }
  if (turnsOn() && cfg.badgeAutoHide === 'earned') { // it stays switched on, for the next achievement
    if (turns.barOn || override === 'shown') { override = null; turns.hide(); } else { cfg.badgeVisible = true; override = 'shown'; saveCfg(); updateBadgeVisibility(); }
    buildTrayMenu(); return pushState();
  }
  if (badgeShownNow()) { cfg.badgeVisible = false; override = null; }
  else { cfg.badgeVisible = true; override = autoAllows() ? null : 'shown'; }
  saveCfg(); updateBadgeVisibility(); buildTrayMenu(); pushState();
}
function onForeground(f) {
  const wasFull = inFull();
  fgState = { fullscreen: !!f.fullscreen, exe: f.exe || '', pid: f.pid || 0, title: f.title || '', windowed: !f.fullscreen && isPlayed(f) && knownGame(f) };
  noticeGame();
  if (f.fullscreen && f.exe && !['desktop', 'explorer.exe'].includes(f.exe)) {
    const seen = [f.exe, ...cfg.seenApps.filter(x => x !== f.exe)].slice(0, 12);
    if (seen.join() !== cfg.seenApps.join()) { cfg.seenApps = seen; saveCfg(); }
    if (f.pid) antiCheat(f.pid, f.exe); // so that Settings already knows which can't be paused
  }
  if (firstTime.shouldOffer({ done: cfg.setupDone, later: setupLater, f, allowed: cfg.gameAllowed })) showCard();
  else if (cardWin && !f.fullscreen) closeCard(); // back at the desktop: it comes back with the next game
  lookPlaces();
  if (inFull() !== wasFull) { if (!drag) placeBadge(); placeToasts(); }
  updateBadgeVisibility(); pushState();
}
const ownPids = () => { try { return [process.pid, ...app.getAppMetrics().map(m => m.pid)]; } catch (e) { return [process.pid]; } };

// ------------------------------------------------------------------ clearing
function clearBadge() {
  // Also forget the automatic game name for the open guide (a name you typed in Settings is kept).
  if (cfg.last && cfg.names[cfg.last.href] && cfg.names[cfg.last.href].rank < 9) delete cfg.names[cfg.last.href];
  if (cfg.last) nameSources.delete(cfg.last.href);
  cfg.last = null; delta = null; turns.score(null, null, 0); frameSeen.clear(); prevKeys = new Set(); saveCfg(); pushState();
  setTimeout(scanFrames, 200); // pick the open guide up again straight away
}
async function clearCache() {
  // Safe clear: HTTP cache, cache storage, service workers and shader cache. Cookies (your sign-in) and
  // local storage (guide progress) are kept.
  if (!site) return;
  const ses = site.webContents.session;
  try { await ses.clearCache(); } catch (e) {}
  try { await ses.clearStorageData({ storages: ['cachestorage', 'serviceworkers', 'shadercache'] }); } catch (e) {}
  frameSeen.clear(); prevKeys = new Set(); delta = null;
  if (friends) { friends.forgetAvatars(); friends.poll().catch(() => {}); }
  site.webContents.reloadIgnoringCache();
  pushState();
}

// ------------------------------------------------------------------ overlay
const BAR_H = 44;
function defaultBounds() {
  const d = screen.getPrimaryDisplay().workArea;
  const w = Math.min(760, Math.round(d.width * 0.42)), h = Math.round(d.height * 0.86);
  return { x: d.x + d.width - w - 24, y: d.y + Math.round((d.height - h) / 2), width: w, height: h };
}
function createOverlay() {
  const b = cfg.overlayBounds || defaultBounds();
  overlay = new BrowserWindow({
    ...b, frame: false, show: false, alwaysOnTop: true, skipTaskbar: true, minWidth: 420, minHeight: 320,
    backgroundColor: '#14181c', title: 'Your Overlay', fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  uiSenders.add(overlay.webContents.id);
  overlay.setAlwaysOnTop(true, 'screen-saver');
  overlay.loadFile(path.join(__dirname, 'ui', 'toolbar.html'));
  site = new WebContentsView({
    webPreferences: { preload: path.join(__dirname, 'preload-site.js'), nodeIntegrationInSubFrames: true, contextIsolation: true,
      sandbox: true, nodeIntegration: false, backgroundThrottling: false, partition: 'persist:site' }
  });
  overlay.contentView.addChildView(site);
  const layout = layoutOverlay = () => { const [w, h] = overlay.getContentSize(), below = { x: 0, y: BAR_H, width: w, height: Math.max(0, h - BAR_H) }; site.setBounds(below); if (settingsView) settingsView.setBounds(below); };
  layout();
  overlay.on('resize', layout);
  const keepBounds = () => { if (!overlay.isDestroyed()) { cfg.overlayBounds = overlay.getBounds(); saveCfg(); } };
  overlay.on('moved', keepBounds); overlay.on('resized', keepBounds);
  overlay.on('close', e => { if (!quitting) { e.preventDefault(); hideOverlay(); } });

  const wc = site.webContents;
  wc.setWindowOpenHandler(({ url }) => {
    if (cfg.url && sameSite(url, cfg.url)) wc.loadURL(url); else shell.openExternal(url);
    return { action: 'deny' };
  });
  for (const ev of ['did-navigate', 'did-navigate-in-page', 'did-finish-load']) wc.on(ev, () => pushState());
  wc.on('did-frame-finish-load', () => setTimeout(scanFrames, 250));
  // A new page means a fresh start: forget what earlier pages reported.
  wc.on('did-start-navigation', (d) => { if (d && d.isMainFrame && !d.isSameDocument) { frameSeen.clear(); prevKeys = new Set(); } });
  wc.on('did-fail-load', (_e, code, desc, url, isMain) => { if (isMain && code !== -3) overlay.webContents.send('gso:error', `Couldn't load ${url} (${desc}).`); });
  if (cfg.url) wc.loadURL(cfg.url);
}
function applyOpacity(v) {
  v = Math.max(0.1, Math.min(1, v));
  if (Math.abs(v - currentOpacity) > 0.001) { currentOpacity = v; overlay.setOpacity(v); }
}
// Focus hand-back: remember the window you were in (the game) when the overlay opens, and switch
// straight back to it when the overlay closes, so you don't have to click the game again.
let returnTo = null;
function captureReturnTarget() {
  if (!fgCtl || !fgCtl.foreground) return;
  const cur = fgCtl.foreground();
  if (cur && cur.h && !ownPids().includes(cur.pid) && cur.exe !== 'desktop') returnTo = cur.h;
  else { const ext = fgCtl.lastExternal && fgCtl.lastExternal(); returnTo = ext ? ext.h : null; }
}
function returnFocusToGame() {
  if (!cfg.returnFocus || !returnTo || !fgCtl || !fgCtl.focusWindow) return false;
  const cur = fgCtl.foreground && fgCtl.foreground();
  // The window actually in front decides (on Windows); our own focus state is only a fallback.
  const oursInFront = cur && cur.pid ? ownPids().includes(cur.pid)
    : (overlay && overlay.isFocused());
  if (!oursInFront) return false; // you've already clicked back into something else: leave it alone
  return fgCtl.focusWindow(returnTo);
}
// ---- Pause the game while the overlay is open.
// Windows lets every program read the controller, so a game in the background still sees your presses.
// The reliable fix is to suspend the game process while you use the overlay and resume it when you close it
// (the same thing "pause any game" tools do). Only the game you came from is ever paused, and only if you turned it on for that game.
const NEVER_FREEZE = new Set(['explorer.exe', 'desktop', 'dwm.exe', 'csrss.exe', 'winlogon.exe', 'svchost.exe', 'taskmgr.exe', 'lsass.exe', 'system', 'steam.exe', 'steamwebhelper.exe', 'gamebar.exe', 'gamebarftserver.exe', 'discord.exe']);
let frozen = null, freezeLog = [], lastPadFrame = null;
const frozenPath = () => path.join(app.getPath('userData'), 'frozen.json');
function freezeCandidate() {
  if (!fgCtl || !fgCtl.suspend || !fgCtl.foreground) return null;
  const cur = fgCtl.foreground();
  const last = fgCtl.lastExternal && fgCtl.lastExternal(), pick = cur && cur.pid && !ownPids().includes(cur.pid) ? cur : cur && cur.pid && last && last.exe && playing(fgState) && fgState.exe === last.exe ? last : null;
  if (!pick || !pick.exe || NEVER_FREEZE.has(pick.exe) || firstTime.leftAlone(pick.exe, cfg.gameAllowed) || cfg.gameNever.includes(pick.exe)) return null;
  // Only something you were playing: full screen, or on your games list.
  if (!(pick.fullscreen || (playing(fgState) && fgState.exe === pick.exe) || cfg.gameList.includes(pick.exe))) return null;
  return { pid: pick.pid, exe: pick.exe };
}
// Anti-cheat next to the game, or a game that's known to have it. When its folder can't be seen, that's a no as well.
const checkedPause = new Map();
function antiCheat(pid, exe) {
  const id = pid + '|' + exe; if (checkedPause.has(id)) return checkedPause.get(id);
  let folder = ''; try { const a = border.load(); folder = TEST ? (global.__folders || {})[exe] || 'C:\\Games\\Some game' : a ? a.folderOf(pid) : ''; } catch (e) {}
  const link = games.has(cfg.gameLinks, exe) && cfg.gameLinks[exe], title = link && !(link.games && link.games.length > 1) ? link.title : '';
  const found = folder && (require('./borderless').guarded(folder) || helper.listed(folder)) || !!title && helper.listed(title);
  if (found && pausing.never(cfg, exe)) { saveCfg(); tellPausing(); }
  const no = found ? 'anticheat' : folder ? '' : 'unknown'; if (checkedPause.size > 300) checkedPause.clear(); if (no !== 'unknown') checkedPause.set(id, no); return no;
}
const pauseNow = () => overlay && overlay.isVisible() ? pendingFreeze : playing(fgState) ? { pid: fgState.pid, exe: fgState.exe } : null;
const pauseRows = () => ({ note: cfg.pauseNote, rows: pausing.rows(cfg, (pauseNow() || {}).exe, x => NEVER_FREEZE.has(x) || firstTime.leftAlone(x, cfg.gameAllowed) || cfg.gameNever.includes(x)) });
function tellPausing() { toSettings('pausing', pauseRows()); }
function freezeGame(target) {
  if (frozen || !target || !pausing.on(cfg, target.exe) || antiCheat(target.pid, target.exe)) return false;
  const ok = !!fgCtl.suspend(target.pid);
  freezeLog.push({ op: 'freeze', pid: target.pid, exe: target.exe, ok, at: Date.now() }); freezeLog = freezeLog.slice(-20);
  if (ok) { frozen = target; try { fs.writeFileSync(frozenPath(), JSON.stringify(target)); } catch (e) {} }
  return ok;
}
function unfreezeGame(why) {
  if (!frozen) return false;
  const t = frozen; frozen = null;
  let ok = false; try { ok = !!(fgCtl && fgCtl.resume && fgCtl.resume(t.pid)); } catch (e) {}
  freezeLog.push({ op: 'resume', pid: t.pid, exe: t.exe, ok, why, at: Date.now() }); freezeLog = freezeLog.slice(-20);
  try { fs.unlinkSync(frozenPath()); } catch (e) {}
  return ok;
}
// Wait (briefly) until every button is let go, so the game doesn't wake up to a held B or Menu press.
function padReleased() {
  const f = lastPadFrame;
  if (!f || Date.now() - f.seen > 300) return true; // no controller reporting
  const D = 9000;
  return f.mask === 0 && Math.abs(f.lx) < D && Math.abs(f.ly) < D && Math.abs(f.rx) < D && Math.abs(f.ry) < D;
}
function whenPadReleased(maxMs) {
  return new Promise(res => { const until = Date.now() + maxMs; (function poll() { if (padReleased() || Date.now() > until) res(); else setTimeout(poll, 25); })(); });
}
// A crash or force-quit while a game was paused would leave it paused: resume it at the next start.
function resumeLeftovers() {
  try {
    const t = JSON.parse(fs.readFileSync(frozenPath(), 'utf8'));
    if (t && t.pid) { const ok = TEST ? true : fgMod.resumeOnce(t.pid); freezeLog.push({ op: 'resume', pid: t.pid, exe: t.exe, ok, why: 'left over from last run', at: Date.now() }); }
  } catch (e) {}
  try { fs.unlinkSync(frozenPath()); } catch (e) {}
}
function safetyResume() { try { unfreezeGame('quit'); } catch (e) {} }
process.on('exit', safetyResume);
process.on('uncaughtException', e => { safetyResume(); console.error(e); });

// Windows doesn't let a program step in front of a game just like that. Asked before the game is paused: a paused one can't let go.
function takeFront(w) {
  if (!fgCtl || !fgCtl.front || !w || w.isDestroyed()) return;
  const cur = fgCtl.foreground(); if (cur && cur.pid && ownPids().includes(cur.pid)) return;
  try { fgCtl.front(w.getNativeWindowHandle().readBigUInt64LE(0)); } catch (e) {}
}
const picking_ = () => !!pickWin && !pickWin.isDestroyed();
function showOverlay() {
  askLook();
  if (!overlay) return;
  letIn();
  const b_ = !overlay.isVisible() && inPlay() && builds(); if (b_ && !onBuilder(b_.item) && siteItem() === b_.item) site.webContents.loadURL(pageFor(b_.item)).catch(() => {});
  hudHide('status'); hudHide('alert'); hudLast = '';
  if (site) site.webContents.executeJavaScript('window.builderOpened && window.builderOpened()').catch(() => {}); // a new save's question is at the top
  if (!overlay.isVisible()) { captureReturnTarget(); pendingFreeze = freezeCandidate(); openLinked().catch(() => {}); }
  applyOpacity(cfg.opacity);
  overlay.show();
  updateBadgeVisibility();
  overlay.setAlwaysOnTop(true, 'screen-saver');
  overlay.moveTop();
  overlay.focus(); takeFront(overlay);
  if (pendingFreeze) freezeGame(pendingFreeze);
  pushState();
}
let pendingFreeze = null, hiding = false;
async function hideOverlay() {
  if (!overlay || overlay.isDestroyed() || !overlay.isVisible() || hiding) return;
  if (frozen) { hiding = true; try { await whenPadReleased(1200); } finally { hiding = false; } unfreezeGame('closed'); }
  if (overlay.isDestroyed() || !overlay.isVisible()) return;
  lastFocusReturn = returnFocusToGame(); // switch to the game first, then hide, so Windows doesn't pick another window
  if (toastQueue.length || turns.due) releasePopups(450);
  overlay.hide(); closeSettings(); updateBadgeVisibility(); pushState();
  if (toastQueue.length) releasePopups(450); // the game is back first, then they pop
}
let lastFocusReturn = null;
function toggleOverlay() {
  if (setupWin && !setupWin.isDestroyed() && setupWin.isVisible()) { setupWin.webContents.send('gso:pressed', true); return; } // trying the shortcut out during setup
  if (overlay && overlay.isVisible()) return hideOverlay();
  if (pickWin && !pickWin.isDestroyed()) { pickWin.focus(); takeFront(pickWin); return; }
  if (askWin) return pickGame(); // the card is up: a keyboard or controller answers it this way
  if (!cfg.setupDone) return openSetup();
  showOverlay();
}
// Hover: nearly solid while the mouse is over the overlay .
setInterval(() => {
  if (!overlay || overlay.isDestroyed() || !overlay.isVisible()) return;
  const p = screen.getCursorScreenPoint(), b = overlay.getBounds();
  const inside = p.x >= b.x && p.x < b.x + b.width && p.y >= b.y && p.y < b.y + b.height;
  applyOpacity(settingsView ? 1 : inside && cfg.solidOnHover ? cfg.hoverOpacity : cfg.opacity);
}, 120);
// Re-assert top-most every few seconds; some games push themselves above other windows.
setInterval(() => {
  if (!quiet) for (const w of [badge, overlay]) if (w && !w.isDestroyed() && w.isVisible()) w.setAlwaysOnTop(true, 'screen-saver');
  if (frozen && (!overlay || overlay.isDestroyed() || !overlay.isVisible()) && !hiding && !picking_()) unfreezeGame('watchdog'); // never leave a game paused
}, 4000);

// ------------------------------------------------------------------ score capture from your guides
const frameSeen = new Map();
// A frame that is mid-navigation can leave executeJavaScript pending forever; never let one block the scan.
const withTimeout = (pr, ms) => Promise.race([pr, new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms))]);
let scanning = false;
async function scanFrames() {
  if (!site || scanning) return;
  scanning = true;
  try {
    let frames = [];
    try { frames = site.webContents.mainFrame.framesInSubtree; } catch (e) { frames = []; }
    const topUrl = (site.webContents.getURL() || '').split('#')[0];
    const all = [];
    for (const f of frames) {
      try { if (f.isDestroyed && f.isDestroyed()) continue; const r = await withTimeout(f.executeJavaScript(INJECT), 1500); if (r) { Object.defineProperty(r, 'frame', { value: f, enumerable: false }); all.push(r); } } catch (e) { /* skip this frame */ }
    }
    // Name of the open guide: the first embedded frame with a title, else the top page's.
    const guideFrame = all.find(r => !r.top && r.title);
    const guideTitle = (guideFrame && guideFrame.title) || ((all.find(r => r.top) || {}).title) || '';
    const scored = all.filter(r => validPayload(r.p));
    const embedded = all.some(r => !r.top);
    // Sources, best first: 1 a guide's own live publish, 2 a score passed between frames by message,
    // 3 a stored copy, 4 the dashboard's "Gamerscore synchronised: X / Y G" status line.
    let picks = scored.filter(r => r.own);
    if (!picks.length) {
      const relays = all.filter(r => validPayload(r.relay));
      if (relays.length) picks = relays.map(r => ({ p: r.relay, title: guideTitle, href: topUrl, via: 'message' }));
    }
    if (!picks.length) picks = scored.filter(r => !(r.top && (embedded || frames.length > 1)));
    // The dashboard page itself: its "<game> · saved HTML guide" heading, title and status line.
    let line = lastHeading && lastHeading.url === topUrl ? lastHeading.line : null;
    if (!picks.length || Date.now() - lastHeadingAt > 3000 || !lastHeading || lastHeading.url !== topUrl) {
      try { line = await withTimeout(site.webContents.mainFrame.executeJavaScript(STATUS_LINE), 1500); } catch (e) { line = null; }
      lastHeadingAt = Date.now(); lastHeading = { url: topUrl, line };
    }
    if (!picks.length && line && validPayload(line)) picks = [{ p: { earned: line.earned, total: line.total }, href: topUrl, via: 'status' }];
    const topTitle = ((all.find(r => r.top) || {}).title) || (line && line.title) || '';
    // The frame the controller drives: the guide that reported, else the embedded guide frame, else the page.
    const pickFrame = picks.find(r => r.frame) ;
    navFrame = (pickFrame && pickFrame.frame) || (guideFrame && guideFrame.frame) || null;
    lastScan = { at: new Date().toISOString(), frames: all.length, source: picks.length ? (picks[0].via || (picks[0].own ? 'publish' : 'stored')) : 'none' };
    const keysNow = new Set();
    const toastTexts = all.flatMap(r => Array.isArray(r.toasts) ? r.toasts.filter(x => typeof x === 'string') : []);
    for (const r of picks) {
      // Inline guides (srcdoc/blob) have no address of their own, so the dashboard page address identifies them.
      const inline = !/^(https?|file):/i.test(r.href || '');
      const key = guideKey(inline ? topUrl : r.href);
      const sig = JSON.stringify([r.p.earned, r.p.total, r.p.objectives || null, (r.p.achievements || []).length]);
      const prev = frameSeen.get(key);
      frameSeen.set(key, { sig });
      keysNow.add(key);
      const reappeared = !prevKeys.has(key), news = !!prev && !reappeared && (!Array.isArray((r.p || {}).achievements) || achSeen.has(key));
      const p = r.p || {};
      const name = resolveName(key, [
        { src: 'payload', rank: 6, value: typeof (p.game || p.gameTitle || p.gameName) === 'string' ? (p.game || p.gameTitle || p.gameName) : '' },
        { src: 'heading', rank: 5, value: (line && line.guide) || '' },
        { src: 'frame', rank: 3, value: r.frame && !r.top ? r.title : '' },
        { src: 'guideframe', rank: 2, value: guideFrame ? guideFrame.title : '' },
        { src: 'page', rank: 1, value: topTitle }
      ], p);
      if (Array.isArray(p.achievements)) detectUnlocks(key, p.achievements, name, toastTexts);
      if (!prev || prev.sig !== sig || (reappeared && (!cfg.last || cfg.last.href !== key))) setActive({ ...r, href: key, title: name, news });
      else if (cfg.last && cfg.last.href === key && cfg.last.title !== name) { cfg.last.title = name; if (barView && barView.score && barView.score.href === key) barView.score.title = name; saveCfg(); pushState(); }
    }
    prevKeys = keysNow;
    lastToastTexts = toastTexts;
  } finally { scanning = false; }
}
let lastScan = null, prevKeys = new Set(), navFrame = null;

// ------------------------------------------------------------------ the game name on the badge
// Page titles can change as you use a guide (some show the last thing you ticked), so the name is picked
// from the most reliable source available and then kept for that guide page:
//   9 the name you typed in Settings   6 a game name in the score itself   5 the dashboard's "<game> · saved HTML guide" heading
//   3 the reporting guide's page title  2 the embedded guide's title         1 the dashboard page title
// Each source only counts with the first text it showed on that page (later changes are ignored), a name is
// only replaced by a better-ranked source, and anything matching one of the guide's achievement names is skipped.
const nameSources = new Map(); // key -> { src: first text seen }
function nameIsBad(n, p) {
  const v = String(n || '').trim().toLowerCase();
  if (!v || v === 'current guide' || v.length > 90) return true;
  if (/^(achievement|unlocked|ticked|completed|done|saved|synced|synchroni[sz]ed|\+?\d[\d.,]*\s*g\b)/i.test(v)) return true;
  const ach = Array.isArray(p && p.achievements) ? p.achievements : [];
  return ach.some(a => { const t = String(a && a.title || '').toLowerCase(); return t && (t === v || t.split(' - ')[0].trim() === v); });
}
function resolveName(key, cands, p) {
  let first = nameSources.get(key);
  if (!first) { first = {}; nameSources.set(key, first); if (nameSources.size > 100) nameSources.delete(nameSources.keys().next().value); }
  const usable = [];
  for (const c of cands) {
    if (!c.value) continue;
    if (!(c.src in first)) first[c.src] = cleanTitle(c.value, '');
    const v = first[c.src];
    if (!nameIsBad(v, p)) usable.push({ name: v, rank: c.rank, src: c.src });
  }
  usable.sort((a, b) => b.rank - a.rank);
  let kept = cfg.names[key];
  if (kept && kept.rank < 9 && nameIsBad(kept.name, p)) kept = null;
  if (usable[0] && (!kept || usable[0].rank > kept.rank)) kept = usable[0];
  if (kept) {
    const was = cfg.names[key];
    if (!was || was.name !== kept.name || was.rank !== kept.rank) {
      cfg.names[key] = kept; const ks = Object.keys(cfg.names); if (ks.length > 300) delete cfg.names[ks[0]]; saveCfg();
    }
    return kept.name;
  }
  delete cfg.names[key];
  return cleanTitle('', /^(https?|file):/i.test(key) ? key : '');
}
function renameCurrent(name) {
  if (!cfg.last) return;
  const key = cfg.last.href, n = String(name || '').trim().slice(0, 80);
  if (n) cfg.names[key] = { name: n, rank: 9, src: 'manual' };
  else { delete cfg.names[key]; nameSources.delete(key); }
  cfg.last.title = n || cleanTitle('', key); if (barView && barView.score && barView.score.href === key) barView.score.title = cfg.last.title;
  clearTimeout(saveTimer); writeCfg(); pushState();
  if (!n) { frameSeen.delete(key); setTimeout(scanFrames, 100); }
}
let lastHeadingAt = 0, lastHeading = null;

// ------------------------------------------------------------------ controller navigation inside the overlay
let navPrev = 0, navRep = { dir: null, next: 0 }, scrollAcc = 0, lastScrollAt = 0, navQueue = Promise.resolve(), lastNav = null;
const navOn = () => cfg.padNav && overlay && overlay.isVisible() && !settingsView;
function targetFrame() {
  try { if (navFrame && !navFrame.isDestroyed() && site.webContents.mainFrame.framesInSubtree.includes(navFrame)) return navFrame; } catch (e) {}
  return site.webContents.mainFrame;
}
function navCmd(cmd, arg) {
  navQueue = navQueue.then(async () => {
    if (!navOn()) return;
    if (!overlay.isFocused()) overlay.focus();
    site.webContents.focus();
    const f = targetFrame();
    let res = null;
    try { res = await withTimeout(f.executeJavaScript(`${NAV};window.__gsNav.${cmd}(${JSON.stringify(arg === undefined ? null : arg)})`), 1500); } catch (e) {}
    lastNav = { cmd, arg, res, at: Date.now() };
    if (cmd === 'tab') overlay.webContents.send('gso:navtip', res ? res : 'No sections on this page');
  }).catch(() => {});
  return navQueue;
}
function pickFrame(f) {
  const B = pad.BUTTONS, m = f.mask, down = m & ~navPrev, T = 20000, send = k => pickWin.webContents.send('gso:padkey', k); navPrev = m;
  if (m & B.BACK) { navRep.dir = null; return; } // still holding the buttons that opened it
  if (down & B.B) { laterGame(); return; }
  if (down & B.A) { send('a'); return; }
  if (down & (B.LB | B.LT)) send('pageup'); if (down & (B.RB | B.RT)) send('pagedown');
  const dir = (m & B.DPAD_UP || f.ly > T) ? 'up' : (m & B.DPAD_DOWN || f.ly < -T) ? 'down' : (m & B.DPAD_LEFT || f.lx < -T) ? 'left' : (m & B.DPAD_RIGHT || f.lx > T) ? 'right' : null;
  if (!dir) navRep.dir = null; else if (navRep.dir !== dir) { navRep = { dir, next: f.now + 380 }; send(dir); } else if (f.now >= navRep.next) { navRep.next = f.now + 130; send(dir); }
}
function onPadFrame(f) {
  lastPadFrame = { ...f, seen: Date.now() };
  if (cfg.padNav && picking_()) return pickFrame(f);
  if (settingsView && cfg.padNav && overlay.isVisible() && (f.mask & ~navPrev & pad.BUTTONS.B) && !(f.mask & pad.BUTTONS.BACK)) { navPrev = f.mask; closeSettings(); return; } // B leaves the settings
  if (!navOn()) { navPrev = f.mask; navRep.dir = null; scrollAcc = 0; return; }
  const B = pad.BUTTONS, m = f.mask, down = m & ~navPrev;
  navPrev = m;
  if (m & B.BACK) { navRep.dir = null; return; } // View is the hotkey modifier: leave combos alone
  if (down & B.B) { // B closes the page's own pop-up first (search, settings), otherwise the overlay
    navCmd('key', 'close').then(() => { if (!(lastNav && lastNav.cmd === 'key' && lastNav.res === true)) hideOverlay(); });
    return;
  }
  if (down & B.X) navCmd('key', 'x');
  if (down & B.Y) navCmd('key', 'y');
  if (down & B.START) navCmd('key', 'menu');
  if (down & B.LB) navCmd('tab', -1);
  if (down & B.RB) navCmd('tab', 1);
  if (down & B.A) navCmd('activate');
  if (down & B.LT) navCmd('page', -1);
  if (down & B.RT) navCmd('page', 1);
  const T = 20000;
  const dir = (m & B.DPAD_UP || f.ly > T) ? 'up' : (m & B.DPAD_DOWN || f.ly < -T) ? 'down' : (m & B.DPAD_LEFT || f.lx < -T) ? 'left' : (m & B.DPAD_RIGHT || f.lx > T) ? 'right' : null;
  if (!dir) navRep.dir = null;
  else if (navRep.dir !== dir) { navRep = { dir, next: f.now + 380 }; navCmd('move', dir); }
  else if (f.now >= navRep.next) { navRep.next = f.now + 110; navCmd('move', dir); }
  const ry = Math.abs(f.ry) > 7000 ? -f.ry / 32768 : 0; // stick up = scroll up
  scrollAcc += Math.sign(ry) * ry * ry * 40;
  if (Math.abs(scrollAcc) >= 2 && f.now - lastScrollAt >= 40) { navCmd('scroll', Math.round(scrollAcc)); scrollAcc = 0; lastScrollAt = f.now; }
}
async function diagnose() {
  const out = { page: site ? site.webContents.getURL() : null, lastScan, active: cfg.last, gameName: cfg.last ? cfg.names[cfg.last.href] || null : null, popups: recentPopups, lastLineLookup: lastLookup, pausing: freezeLog.slice(-8), friend: friendStatus, frames: [] };
  if (!site) return out;
  for (const f of site.webContents.mainFrame.framesInSubtree) {
    try { out.frames.push(await withTimeout(f.executeJavaScript(DIAG), 1500)); } catch (e) { out.frames.push({ url: f.url, error: String(e.message || e) }); }
  }
  try { out.statusLine = await withTimeout(site.webContents.mainFrame.executeJavaScript(STATUS_LINE), 1500); } catch (e) { out.statusLine = null; }
  return out;
}
setInterval(scanFrames, 1000);

function setActive(r) {
  const p = r.p, before = cfg.last;
  const title = r.title || cleanTitle('', r.href);
  const sameGame = before && before.href === r.href;
  const gained = sameGame ? Math.round((p.earned - before.earned) * 1000) / 1000 : 0;
  cfg.last = {
    title, href: r.href, earned: p.earned, total: p.total,
    completed: p.objectives && Number.isFinite(p.objectives.completed) ? p.objectives.completed : null,
    objTotal: p.objectives && Number.isFinite(p.objectives.total) ? p.objectives.total : null,
    latest: latestAchievement(p.achievements),
    count: Array.isArray(p.achievements) ? p.achievements.length : null,
    seenAt: new Date().toISOString()
  };
  delta = gained > 0 ? { amount: gained, at: Date.now() } : null;
  let left = gained; for (const [k, o] of owed) if (Date.now() - o.at > 600000) owed.delete(k); else if (o.key === r.href && gained > 0 && left >= o.points) { left = Math.round((left - o.points) * 1000) / 1000; owed.delete(k); } // the pop-up has counted these already
  if (toastLive.length) sendToasts();                      // the ring and the number on it
  if (turnsOn()) { turns.score(cfg.last, before, r.news ? left : 0); toastTick(); }
  saveCfg(); pushState();
}

// ------------------------------------------------------------------ dares
// A card in the same place as an achievement, once those have gone. It never takes focus, clicks or the controller. Its three keys are only
// taken while it's up, so the game and everything else have them the rest of the time.
const DARE_W = 340, DARE_H = 290;
let dareWin = null, dareWatch = [], dareReady = null, dareGone = null;
const dareGap = () => popGap() + 8;
function dareBounds() { const d = area(), c = spot('toastCorner'), g = dareGap(), w = Math.min(d.width, DARE_W + g * 2 + 16), h = Math.min(d.height, DARE_H + g * 2); return { x: c.endsWith('right') ? d.x + d.width - w : c.endsWith('left') ? d.x : Math.round(d.x + (d.width - w) / 2), y: c.startsWith('bottom') ? d.y + d.height - h : d.y, width: w, height: h }; }
function dareWindow() {
  if (dareWin && !dareWin.isDestroyed()) return dareWin;
  const w = dareWin = new BrowserWindow({ width: DARE_W, height: DARE_H, frame: false, transparent: true, resizable: false, movable: false, alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true } });
  uiSenders.add(w.webContents.id); w.setAlwaysOnTop(true, 'screen-saver', 2); w.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true }); w.setIgnoreMouseEvents(true);
  dareReady = new Promise(ok => w.webContents.once('did-finish-load', ok)); w.loadFile(path.join(__dirname, 'ui', 'dare.html')); return w;
}
function dareKeys(list) {
  for (const w of dareWatch) try { globalShortcut.unregister(w.acc); } catch (e) {}
  dareWatch = []; if (!list) return;
  for (const { what, key } of list) {
    const go = () => dares.press(what), w = new keys.Watch(key, go);
    try { if (!globalShortcut.isRegistered(key) && globalShortcut.register(key, () => { w.windows(Date.now()); go(); })) dareWatch.push(w); } catch (e) {}   // one that another program has stays that program's
  }
}
async function dareAnswer(item, what, title) {
  const json = { 'content-type': 'application/json' }, now = await (await askSite('/api/status')).json(); if (!now.logged_in) throw new Error('signed out');
  const r = await askSite(`/api/items/${item}/dares`, { method: 'POST', headers: { ...json, 'X-CSRF-Token': now.csrf }, body: JSON.stringify({ do: 'press', what, title, as: dares.live && !dares.live.ask ? 'new' : 'taken' }) }); if (!r.ok) throw new Error('HTTP ' + r.status);
  try { site.webContents.mainFrame.executeJavaScript("typeof Dares==='object'&&Dares.look();0").catch(() => {}); } catch (e) {}   // the guide that's open hears it straight away
  return r.json();
}
const dares = createDares({
  now: () => Date.now(), keys: dareKeys, answer: dareAnswer,
  async check(item, title, ask) { const r = await askSite(`/api/items/${item}/dares?look=0`), d = r.ok ? (await r.json()).dares : null; return !!d && d.on && !!d.now && d.now.title === title && !!d.now.ask === ask; },
  free: () => !!site && !quiet && inPlay() && !(overlay && overlay.isVisible()) && !toastLive.length && !toastQueue.length && turns.step === 'rest' && !askWin && !pickWin && !(hud.alert && !hud.alert.isDestroyed() && hud.alert.isVisible()),
  pops: () => !!toastLive.length || !!toastQueue.length || turns.step !== 'rest',
  async show(d) { clearTimeout(dareGone); const at = dareBounds(), was = dareUp; dareUp = meets(at, barBox()); if (dareUp !== was) updateBadgeVisibility(); const w = dareWindow(); await dareReady; if (w.isDestroyed() || dares.live !== d) return; w.setBounds(dareBounds()); if (!w.isVisible()) w.showInactive(); w.setAlwaysOnTop(true, 'screen-saver', 2); w.moveTop(); w.webContents.send('gso:dare', { dare: { title: d.title, text: d.text, ask: d.ask, maybe: d.maybe, swap: d.swap }, pad: cfg.padEnabled && padStatus.connected.length ? Object.fromEntries(Object.entries(DARE_PAD).map(([k, c]) => [k, pad.label(c)])) : null, fit: fit(), colour: barLook.colour || coat() || '', corner: spot('toastCorner'), gap: dareGap(), still: still() }); },
  hide() { if (dareUp) setTimeout(() => { if (!dares.live) { dareUp = false; updateBadgeVisibility(); } }, still() ? 50 : 450); const w = dareWin; if (!w || w.isDestroyed()) return; w.webContents.send('gso:dare', { dare: null, corner: spot('toastCorner'), gap: dareGap(), still: still() }); clearTimeout(dareGone); dareGone = setTimeout(() => { if (!w.isDestroyed() && !dares.live) w.hide(); }, still() ? 50 : 600); },
}, undefined, TEST && +process.env.GSO_DARE_WAIT || undefined);
setInterval(() => { try { dares.tick(); } catch (e) {} }, 400);

// ------------------------------------------------------------------ hotkeys
let hotkeyErrors = [], keyWatch = [], borderWatch = null, keyFront = false;
// The same shortcuts, for games that keep the keyboard to themselves (keys.js). One that belongs to another program stays that program's.
const keyDown = () => TEST && global.__keys ? vk => global.__keys.includes(vk) : keys.load() && keys.load().down;
setInterval(() => {
  const all = [...keyWatch, ...(borderWatch ? [borderWatch] : []), ...dareWatch]; if (!keyFront) { for (const w of all) w.rest(); return; }
  const down = keyDown(); if (down) for (const w of all) w.look(down, Date.now());
}, 25);
function registerHotkeys() {
  globalShortcut.unregisterAll(); borderKey = null; keyWatch = []; dareWatch = [];
  hotkeyErrors = [];
  const reg = (acc, fn, name) => {
    if (!acc) return;
    const w = new keys.Watch(acc, fn);
    try { if (globalShortcut.register(acc, () => { w.windows(Date.now()); fn(); })) keyWatch.push(w); else hotkeyErrors.push(`${name} (${acc}) is already used by another app.`); }
    catch (e) { hotkeyErrors.push(`${name} (${acc}) isn't a valid shortcut.`); }
  };
  reg(cfg.keyHotkey, toggleOverlay, 'Show/hide overlay');
  reg(cfg.dismissHotkey, () => dismissPopups(), 'Dismiss pop-ups');
  reg(cfg.badgeHotkey, toggleBadge, 'Bring out or put away the G bar');
  borderListen();
  return hotkeyErrors;
}
let padStatus = { available: false, error: null, connected: [] };
function startPad() {
  padCtl = pad.start(() => cfg.padEnabled ? withPad(dares.live, Math.min(cfg.padHoldMs, 200), what => dares.press(what), () => dismissPopups(), [
    { id: 'overlay', combo: cfg.padCombo, holdMs: cfg.padHoldMs, fire: toggleOverlay },
    { id: 'badge', combo: cfg.badgePadCombo, holdMs: cfg.padHoldMs, fire: toggleBadge },
    ...(cfg.borderlessOn ? [{ id: 'borderless', combo: cfg.borderlessPadCombo, holdMs: cfg.padHoldMs, fire: () => goBorderless() }] : []),
    { id: 'dismiss', combo: cfg.dismissPadCombo, holdMs: Math.min(cfg.padHoldMs, 200), fire: () => dismissPopups() }
  ]) : [], s => {
    padStatus = { ...s };
    toSettings('pad', padStatus);
    pushState();
  }, onPadFrame);
}

// ------------------------------------------------------------------ games that hold the whole screen
let quiet = false; // a game that won't let go of the screen is in front
function hush(on) { if (quiet === on) return; quiet = on; updateBadgeVisibility(); if (!on) setTimeout(toastTick, 400); }
let borderKey = null, bl = { pid: 0 }, blBusy = false, blLater = null, blFront = false;
const keysText = acc => String(acc || '').replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ');
const borderKeys = () => [cfg.padEnabled && pad.label(cfg.borderlessPadCombo), keysText(cfg.borderlessHotkey)].filter(Boolean).join(' or ');
const borderNote = (title, desc, more = {}) => { toastQueue.push({ uid: ++toastUid, bypass: true, note: 'Full screen', id: 'borderless', title, desc, game: '', points: null, quote: '', stay: 9, born: Date.now(), ...more }); toastTick(); };
// Browsers and editors use these keys too, so they are only taken while a game is in front.
function borderListen() {
  const want = cfg.borderlessOn && blFront && cfg.borderlessHotkey || null; if (want === borderKey) return;
  if (borderKey) try { globalShortcut.unregister(borderKey); } catch (e) {}
  borderKey = null; borderWatch = null; if (!want) return;
  const w = new keys.Watch(want, () => goBorderless());
  try { if (globalShortcut.register(want, () => { w.windows(Date.now()); goBorderless(); })) { borderKey = want; borderWatch = w; } } catch (e) {}
}
const isPlayed = f => { const exe = games.exeName(f && f.exe); return !!exe && firstTime.isGame({ fullscreen: true, exe }, cfg.gameAllowed) && !cfg.gameNever.includes(exe); };
// Something you play, also when it's in a window: it has a walkthrough, sits in a shop's games folder, or was made borderless before.
const knownGame = f => { const exe = games.exeName(f && f.exe); return !!exe && (games.has(cfg.gameLinks, exe) || games.has(cfg.borderlessGames, exe) || cfg.screenKeeps.includes(exe) || !!(nowGame && nowGame.exe === exe && nowGame.held) || border.done(f.pid) || border.fromShop(f.pid)); };
const surelyGame = f => isPlayed(f) && (f.fullscreen || games.has(cfg.borderlessGames, games.exeName(f.exe)) || games.has(cfg.gameLinks, games.exeName(f.exe)) || cfg.seenApps.includes(f.exe) || border.done(f.pid) || border.fromShop(f.pid));
function borderTick() {
  if (!fgCtl || !fgCtl.available || blBusy) return;
  const f = fgCtl.foreground(); if (!f || ownPids().includes(f.pid)) { hush(false); return; }
  blFront = surelyGame(f); borderListen(); if (!cfg.borderlessOn) { hush(false); return; }
  const exe = games.exeName(f.exe), kept = isPlayed(f) && cfg.screenKeeps.includes(exe); if (!kept) hush(false);
  if (!isPlayed(f)) { // back on the desktop: what a game may have hidden is said here, once for each game
    if (blLater && !frozen) { const l = blLater; blLater = null; if (!cfg.borderlessTold.includes(l.exe)) { cfg.borderlessTold = [...cfg.borderlessTold, l.exe].slice(-200); saveCfg(); borderNote(l.title, l.desc); } }
    return;
  }
  if (f.pid !== bl.pid) bl = { pid: f.pid, exe, since: Date.now(), seen: 0, asked: false };
  if (kept) {
    const l = border.look(f.h), held = !!l && l.kind === 'exclusive'; hush(held); bl.free = !held && l && l.kind === 'windowed' ? (bl.free || 0) + 1 : 0;
    if (bl.free > 4 && Date.now() - bl.since > 8000) { cfg.screenKeeps = cfg.screenKeeps.filter(x => x !== exe); saveCfg(); bl.asked = true; goBorderless(true); } // you put it in a window: it does the rest
    return;
  }
  if (bl.asked || Date.now() - bl.since < 3000 || border.done(f.pid) || cfg.borderlessNever.includes(exe)) return;
  const auto = cfg.borderlessRemember && games.has(cfg.borderlessGames, exe), l = border.look(f.h);
  if (!l || !(l.kind === 'exclusive' || auto && l.kind === 'windowed')) { bl.seen = 0; return; }
  if (++bl.seen < 2) return; // twice in a row: games change their window about while they start
  if (auto) { bl.asked = true; goBorderless(true); return; }
  if (!cfg.borderlessAsk || Date.now() - bl.since < 12000) return;
  bl.asked = true; goBorderless(true); // asked once, by itself. What comes of it is said once
}
setInterval(borderTick, 1000);
// Moved to the new layout: said once, in words that also help when you don't like it.
function layoutNews() {
  if (!cfg.layoutNews) return; cfg.layoutNews = false; saveCfg();
  borderNote('Your overlay has a new look', `The G bar sits under the bottom of the screen now.${cfg.badgeHotkey ? ` ${keysText(cfg.badgeHotkey)} brings it out.` : ''} Rather have it as it was? Press Go back to how I had it, in the overlay’s settings.`, { note: 'Your Overlay', stay: 14 });
}
setTimeout(layoutNews, TEST ? 2500 : 6000);
// It didn't let go. Said once, here and on the desktop, because the game may hide it. After that it's left alone.
function keepsScreen(exe, why) {
  const name = exe.replace(/\.exe$/, ''), title = why === 'admin' ? 'Windows doesn’t allow it here' : 'This one won’t let go of the full screen', desc = why === 'admin' ? 'The game runs as administrator, and Your Overlay doesn’t. Start it without that.' : 'Set it to windowed in its own settings, and I’ll make it fill the screen. Until then I leave it alone.';
  if (!cfg.screenKeeps.includes(exe)) cfg.screenKeeps = [...cfg.screenKeeps, exe].slice(-200); saveCfg();
  borderNote(title, desc, { stay: 10 }); blLater = { exe, title: `${name}: set it to windowed`, desc: why === 'admin' ? desc : 'It keeps the full screen to itself, so nothing can show over it. Set it to windowed in its own settings, and I’ll make it fill the screen. I won’t say this again.' };
  cfg.borderlessTold = cfg.borderlessTold.filter(x => x !== exe); setTimeout(() => { const f = fgCtl && fgCtl.foreground(); if (f && games.exeName(f.exe) === exe) hush(true); }, 11000);
}
// Quake 3 and what was made with it, such as Call of Duty, draw at the size in their own settings, whatever the window is.
const sizes = new Map();
function ownSize(pid) {
  let file = ''; try { file = (helper.inspect(pid) || {}).exe || ''; } catch (e) {} if (!file) return false;
  if (!sizes.has(file)) { let y = false; try { y = fs.statSync(file).size < 40e6 && fs.readFileSync(file).includes('r_customwidth'); } catch (e) {} sizes.set(file, y); } return sizes.get(file);
}
const WHY = {
  admin: ['Windows doesn’t allow it', 'This game runs as administrator, and Your Overlay doesn’t. Start the game without that, and try again.'],
  anticheat: ['Not for this game', 'It has anti-cheat, so its window is left alone.'],
  gone: ['The game wasn’t in front', 'Go back to it, and press the same buttons again.'], none: ['Borderless didn’t start', '']
};
// Files that older versions put next to games. They kept some from starting, so they all go, each as soon as its game isn't running.
function helperKeep() { saveCfg(); toSettings('borderless', { borderlessLeaving: cfg.borderlessLeaving }); }
let helperBusy = false;
async function helperTick(ask = null) {
  if (helperBusy || !cfg.borderlessLeaving.length) return; helperBusy = true;
  try { const left = []; for (const f of cfg.borderlessLeaving) if (await helper.remove(f, ask) === 'busy') left.push(f); if (left.length !== cfg.borderlessLeaving.length) { cfg.borderlessLeaving = left; helperKeep(); } } catch (e) {} finally { helperBusy = false; }
}
async function helpersGo() {
  const files = Object.values(cfg.borderlessHelpers || {}); if (!files.length) return;
  cfg.borderlessLeaving = [...new Set([...cfg.borderlessLeaving, ...files])]; cfg.borderlessHelpers = {}; helperKeep(); await helperTick();
  borderNote('Old games start as they did before', `I used to put a small file next to ${files.length === 1 ? 'one of your games' : 'some of your games'}. It kept some old games from starting, so ${cfg.borderlessLeaving.length ? 'it goes once the game is closed. Still there later? It’s in the overlay’s settings, under Old games in full screen.' : 'it’s gone now. You don’t have to do anything.'}`, { stay: 14 });
}
setTimeout(() => helpersGo().catch(() => {}), TEST ? 2500 : 9000);
setInterval(() => helperTick(), 5000);
async function goBorderless(byItself = false) {
  if (blBusy || !cfg.borderlessOn || !fgCtl || !fgCtl.available) return;
  const f = fgCtl.foreground(); if (!f || !f.h || ownPids().includes(f.pid) || !isPlayed(f)) return;
  const exe = games.exeName(f.exe); blBusy = true; bl = { ...bl, pid: f.pid, exe, asked: true }; blLater = null;
  try {
    if (border.done(f.pid)) { if (byItself) return; delete cfg.borderlessGames[exe]; saveCfg(); await border.undo(f.pid); borderNote('Back to how it was', `${borderKeys()} makes it borderless again.`); return; }
    const now = border.look(f.h);
    if (now && now.kind === 'borderless') { if (!byItself) borderNote('It’s borderless already', 'Pop-ups can show over this game. If you never see any, press Alt + Enter in the game, and then these buttons again.'); return; }
    const shape = now && now.kind === 'exclusive' ? helper.inspect(f.pid, border.guarded) : null; // changing the screen back from here would only leave a small picture
    if (shape && (shape.why === 'older' || shape.why === 'flat')) { keepsScreen(exe, 'locked'); return; }
    const own = now && now.kind === 'windowed' && ownSize(f.pid), r = await (own ? border.centre(f.h, f.pid) : border.force(f.h, f.pid));
    if (r.ok) {
      const first = !games.has(cfg.borderlessGames, exe); if (cfg.borderlessRemember && first) { cfg.borderlessGames[exe] = true; cfg.borderlessNever = cfg.borderlessNever.filter(x => x !== exe); saveCfg(); }
      cfg.screenKeeps = cfg.screenKeeps.filter(x => x !== exe); saveCfg(); if (first && byItself && !r.small) borderNote('Borderless now', `It does this by itself from now on. ${borderKeys()} puts it back.`);
      if (r.small) { if (!byItself || !cfg.borderlessTold.includes(exe + '#')) { cfg.borderlessTold = [...cfg.borderlessTold, exe + '#'].slice(-200); saveCfg(); borderNote(`This game draws at ${r.w} × ${r.h}`, `So it’s in the middle now, without a frame. To fill the screen, set the game’s own resolution to ${r.full.w} × ${r.full.h}.`, { stay: 12 }); } }
      else if (!byItself) borderNote(`Borderless, at ${r.w} × ${r.h}`, `${borderKeys()} again puts it back.${cfg.borderlessRemember && first ? ' It does this by itself from now on.' : ''} Picture too small? Set the game’s own resolution to ${r.w} × ${r.h}.`);
    } else {
      if (r.why === 'anticheat') { if (!cfg.borderlessNever.includes(exe)) { cfg.borderlessNever.push(exe); saveCfg(); } if (!byItself) borderNote(...WHY.anticheat); return; }
      if (r.why === 'locked' || r.why === 'admin') { keepsScreen(exe, r.why); return; }
      if (!byItself) borderNote(...(WHY[r.why] || WHY.none));
    }
  } catch (e) { borderNote(...WHY.none); }
  finally { blBusy = false; toSettings('borderless', { borderlessGames: cfg.borderlessGames, borderlessNever: cfg.borderlessNever, screenKeeps: cfg.screenKeeps }); setTimeout(() => { placeBadge(); placeToasts(); }, 300); }
}
function borderForget(exe) {
  if (exe === '*') { helperTick(helper.asWindows); return; }
  delete cfg.borderlessGames[exe]; cfg.screenKeeps = cfg.screenKeeps.filter(x => x !== exe); cfg.borderlessNever = cfg.borderlessNever.filter(x => x !== exe); cfg.borderlessTold = cfg.borderlessTold.filter(x => x !== exe); saveCfg(); }

// ------------------------------------------------------------------ light or dark, as the dashboard is
const isDark = () => cfg.look === 'dark' || (cfg.look === 'auto' && nativeTheme.shouldUseDarkColors), paper = () => isDark() ? '#1d1b19' : '#f6f1ea';
// The overlay's own windows wear the main colour you chose in your dashboard. Nobody chose one: the crimson it always had.
const pages = new Map(), UI = path.join(__dirname, 'ui') + path.sep, coat = () => cfg.ownColours ? '' : cfg.colour;
function wear(wc) {
  try {
    if (wc.isDestroyed()) return; const u = wc.getURL(); if (!u.startsWith('file:')) return; const file = require('url').fileURLToPath(u.split(/[?#]/)[0]); if (!file.startsWith(UI)) return;
    if (!pages.has(file)) pages.set(file, (fs.readFileSync(file, 'utf8').match(/<style>([\s\S]*?)<\/style>/) || [])[1] || '');
    if (pages.get(file)) wc.executeJavaScript(`(()=>{const s=document.querySelector('style'),t=${JSON.stringify(colours.recolour(pages.get(file), coat()))};if(s&&s.textContent!==t)s.textContent=t})()`).catch(() => {});
  } catch (e) {}
}
const wearAll = () => { for (const wc of require('electron').webContents.getAllWebContents()) wear(wc); pushState(); };
app.on('web-contents-created', (_e, wc) => wc.on('dom-ready', () => wear(wc)));
setInterval(() => { if (!quitting && site) askLook(); }, 60000);
const lookOf = () => ({ query: { look: isDark() ? 'dark' : 'light' } });
async function askLook() {
  if (!site || !cfg.url) return;
  try { const { app: name, look, colour } = await (await askSite('/api/status')).json(); if (name === 'your-media-dashboard' && typeof colour === 'string' && colour !== cfg.colour && /^(#[0-9a-f]{6})?$/i.test(colour)) { cfg.colour = colour; saveCfg(); wearAll(); } if (name === 'your-media-dashboard' && ['light', 'dark', 'auto'].includes(look) && look !== cfg.look) { cfg.look = look; saveCfg(); } } catch (e) { return; }
  if (settingsView && !settingsView.webContents.isDestroyed() && !settingsView.webContents.getURL().endsWith('look=' + lookOf().query.look)) { settingsView.setBackgroundColor(paper()); settingsView.webContents.loadFile(path.join(__dirname, 'ui', 'settings.html'), lookOf()); }
}

// ------------------------------------------------------------------ settings window
const toSettings = (name, data) => { if (settingsView && !settingsView.webContents.isDestroyed()) settingsView.webContents.send('gso:' + name, data); };
let layoutOverlay = () => {};
function openSettings() {
  if (!overlay || overlay.isDestroyed()) return;
  if (!settingsView) {
    settingsView = new WebContentsView({ webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true } });
    uiSenders.add(settingsView.webContents.id);
    settingsView.setBackgroundColor(paper());
    settingsView.webContents.loadFile(path.join(__dirname, 'ui', 'settings.html'), lookOf());
    overlay.contentView.addChildView(settingsView); // last added sits on top of the page
    layoutOverlay();
  }
  if (!overlay.isVisible()) showOverlay();
  askLook(); applyOpacity(1); settingsView.webContents.focus(); pushState();
}
function closeSettings() {
  const v = settingsView; if (!v) return;
  settingsView = null; uiSenders.delete(v.webContents.id);
  try { overlay.contentView.removeChildView(v); v.webContents.close(); } catch (e) {}
  if (overlay.isVisible()) site.webContents.focus();
  pushState();
}

// ------------------------------------------------------------------ first-time setup
// With the first full-screen game, a small card offers it. It never takes the keyboard from the game.
let setupLater = false, cardTimer = null, cardWait = null;
function showCard() {
  if (holdsScreen()) { clearTimeout(cardWait); cardWait = setTimeout(() => { if (firstTime.shouldOffer({ done: cfg.setupDone, later: setupLater, f: fgState, allowed: cfg.gameAllowed })) showCard(); }, 2000); return; }
  if (cardWin || (setupWin && !setupWin.isDestroyed())) return;
  const d = screen.getPrimaryDisplay().workArea, W = 400, H = 248;
  cardWin = new BrowserWindow({
    x: d.x + d.width - W - 14, y: d.y + 14, width: W, height: H, frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  uiSenders.add(cardWin.webContents.id);
  cardWin.setAlwaysOnTop(true, 'screen-saver', 2);
  cardWin.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  cardWin.loadFile(path.join(__dirname, 'ui', 'card.html'));
  const own = cardWin;
  own.once('ready-to-show', () => { if (!own.isDestroyed()) own.showInactive(); });
  own.on('closed', () => { if (cardWin === own) cardWin = null; });
  clearTimeout(cardTimer); cardTimer = setTimeout(() => { setupLater = true; closeCard(); }, 90000); // don't sit over the game for ever; the shortcut still opens setup
}
function closeCard() { clearTimeout(cardTimer); const w = cardWin; cardWin = null; if (w && !w.isDestroyed()) w.destroy(); }
function openSetup() {
  closeCard();
  if (setupWin && !setupWin.isDestroyed()) { setupWin.show(); setupWin.focus(); return; }
  if (overlay && overlay.isVisible()) hideOverlay(); // asked for from the overlay's own settings
  captureReturnTarget();
  setupWin = new BrowserWindow({
    width: 620, height: 640, title: 'Set up Your Overlay', autoHideMenuBar: true, show: false, resizable: false, maximizable: false, fullscreenable: false, alwaysOnTop: true,
    backgroundColor: paper(), webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  uiSenders.add(setupWin.webContents.id);
  setupWin.setAlwaysOnTop(true, 'screen-saver', 1);
  setupWin.loadFile(path.join(__dirname, 'ui', 'setup.html'), lookOf());
  setupWin.once('ready-to-show', () => { setupWin.show(); setupWin.focus(); });
  setupWin.on('closed', () => { setupWin = null; if (!cfg.setupDone) setupLater = true; });
}
function finishSetup(how) {
  cfg.setupDone = true; saveCfg();
  if (how === 'open') showOverlay(); else lastFocusReturn = returnFocusToGame(); // the game first, then the window goes, so Windows doesn't pick another one
  if (setupWin && !setupWin.isDestroyed()) setupWin.destroy();
  updateBadgeVisibility();
  pushState();
}
// ------------------------------------------------------------------ which game is this?
// A new full-screen program: ask which walkthrough goes with it, once. From then on that walkthrough is opened by itself whenever
// the program runs. What isn't a game is never asked about again. Nothing is linked without you saying so.
// Emulators, collections and names like game.exe play more than one game: there the window title decides, also when it changes (games.js).
const ASK_W = 420, ASK_H = 372, ASK_ROW = 47;
let askWin = null, askTimer = null, pickWin = null, nowGame = null; // nowGame: { exe, pid, title, since, settled, tries, games, guess, key, keyAt, handled, later, linked }
const titleNow = g => { let t = ''; try { t = (fgCtl && fgCtl.title && fgCtl.title()) || ''; } catch (e) {} return t || g.title || ''; };
// The title of a program that plays several games. Another game has started when it names something new, and keeps doing so.
function readTitle(g) {
  if (!g || !playing(fgState) || games.exeName(fgState.exe) !== g.exe || !games.shared(cfg, g.exe)) return;
  const title = titleNow(g), key = games.meaning(g.exe, title).key;
  if (key !== g.key) { g.key = key; g.keyAt = Date.now(); }
  g.title = title; lookPlaces();
  if (!key || key === g.handled || Date.now() - g.keyAt < 1500) return;
  const l = games.has(cfg.gameLinks, g.exe) && cfg.gameLinks[g.exe]; if (l && l.how === 'same' && g.settled) return;
  if (askWin && g.asked !== key) closeAsk(); // the question was about the one before
  if (g.settled && g.games) {
    const sure = games.which(cfg, { exe: g.exe, title }, g.games).open;
    if (sure || (games.mayChange(cfg, g.exe) && !g.later)) { g.settled = false; g.tries = 0; } else g.handled = key;
  }
}
function noticeGame() {
  if (firstTime.isGame(fgState, cfg.gameAllowed) || fgState.windowed) {
    const exe = games.exeName(fgState.exe);
    if (!nowGame || nowGame.exe !== exe || (fgState.pid && nowGame.pid && nowGame.pid !== fgState.pid)) { closeAsk(); nowGame = { exe, pid: fgState.pid, title: fgState.title, since: Date.now(), settled: false, tries: 0 }; }
  } else if (!(nowGame && nowGame.held && games.exeName(fgState.exe) === nowGame.exe)) closeAsk(); // back at the desktop: it returns with the game, unless you've answered
}
async function listGames() {
  if (await letIn() !== 'yes') return null;
  const r = await askSite('/api/items?type=games');
  return r.ok ? games.choices((await r.json()).items) : null;
}
// Not over a game that holds the whole screen: you couldn't click it. It comes once the game is borderless or in a window.
const holdsScreen = () => cfg.borderlessOn && (blBusy || exclusiveNow());
const exclusiveNow = () => { const f = fgCtl && fgCtl.available && fgCtl.foreground(); if (!f || !f.h) return false; let l = null; try { l = border.look(f.h); } catch (e) {} return !!l && l.kind === 'exclusive'; };
const inFront = g => !!fgState && games.exeName(fgState.exe) === g.exe && (playing(fgState) || !!g.held);
const inTheWay = () => !!(overlay && overlay.isVisible()) || !!(setupWin && !setupWin.isDestroyed()) || !!cardWin || !!askWin || !!(pickWin && !pickWin.isDestroyed());
let lookingAt = null;
async function gameTick() {
  const g = nowGame; readTitle(g);
  // A few seconds' grace: launchers and intro screens come and go.
  if (!g || g.settled || lookingAt || !cfg.setupDone || !cfg.url || inTheWay() || Date.now() - g.since < 3500 || Date.now() < (g.wait || 0)) return;
  if (!inFront(g)) return;
  if (fgState.windowed && !g.held && Date.now() - g.since < 12000) return; // a shop's launchers are windows too, and don't stay
  if (holdsScreen()) { g.held = true; g.free = 0; return; }
  if (g.held && (g.free = (g.free || 0) + 1) < 3) return; // it has only just let go: its window is still settling
  const what = games.decide(cfg, { fullscreen: true, exe: g.exe });
  if (what === 'nothing') { g.settled = true; return; }
  lookingAt = g;
  try {
    let list = null; try { list = await listGames(); } catch (e) {}
    if (!list) { g.wait = Date.now() + 8000; if (++g.tries >= 15) g.settled = true; return; } // the dashboard may still be starting
    if (nowGame !== g || inTheWay() || !inFront(g) || holdsScreen()) return;
    g.games = list;
    if (games.refresh(cfg, g.exe, list)) { saveCfg(); gamesChanged(); } // a walkthrough that is gone
    if (what === 'open') {
      const link = cfg.gameLinks[g.exe], hit = link && list.find(x => x.id === link.item);
      if (hit) { g.settled = true; openGuide(g.exe, hit, 'started'); return; }
      if (!cfg.gameAsk) { g.settled = true; return; }
    }
    if (what === 'title') {
      const say = games.which(cfg, { exe: g.exe, title: g.title }, list), done = () => { g.settled = true; g.handled = g.key; };
      if (say.open && say.open.id === g.opened) { done(); return; } // the same game under another title: your page stays as it is
      if (say.open) { done(); openGuide(g.exe, say.open, 'started'); return; }
      if (!say.ask || !list.length) { done(); return; }
      if (say.vague && Date.now() - g.since < 12000) { g.wait = Date.now() + 1500; return; } // the menu of an emulator: the game may still be coming
      g.guess = say.guess; g.asked = g.key; showAsk(); return;
    }
    if (!list.length) { g.settled = true; return; } // nothing to choose from
    g.title = titleNow(g);
    g.guess = games.guess(g, list); showAsk();
  } finally { lookingAt = null; }
}
setInterval(() => { gameTick().catch(() => {}); }, 1000);
async function openLinked() {
  const g = nowGame; if (!g || g.settled || g.opened || !cfg.url || !inFront(g) || games.decide(cfg, { fullscreen: true, exe: g.exe }) !== 'open') return;
  const list = await listGames(), link = games.has(cfg.gameLinks, g.exe) && cfg.gameLinks[g.exe], hit = list && link && list.find(x => x.id === link.item);
  if (!hit || nowGame !== g || g.settled) return;
  g.settled = true; g.opened = hit.id; const address = pageFor(hit.id);
  if (guideKey(site.webContents.getURL()).split('#')[0] !== address) site.webContents.loadURL(address).catch(() => {});
}
function gamesChanged() { toSettings('games', { gameLinks: cfg.gameLinks, gameNever: cfg.gameNever, gameAllowed: cfg.gameAllowed }); lookPlaces(); }
function openGuide(exe, game, why, title = '') {
  if (why === 'picked') games.link(cfg, exe, game, { title }); else Object.assign(cfg.gameLinks[exe], { item: game.id, title: game.title });
  cfg.gameNever = cfg.gameNever.filter(x => x !== exe); saveCfg(); gamesChanged();
  if (nowGame && nowGame.exe === exe) nowGame.opened = game.id;
  lookPlaces();
  const address = pageFor(game.id);
  if (guideKey(site.webContents.getURL()).split('#')[0] !== address) site.webContents.loadURL(address).catch(() => {});
  if (why === 'picked' || cfg.gameOpen) showOverlay();
  else if (cfg.toastEnabled && !building.some(b => b.item === game.id)) { toastQueue.push({ uid: ++toastUid, note: 'Walkthrough ready', id: 'game', title: game.title, desc: cfg.keyHotkey ? `Press ${cfg.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ')} to open it.` : '', game: '', points: null, quote: '', born: Date.now() }); toastTick(); }
  updateBadgeVisibility();
}
// What the card and the picker say: the likeliest, and what this program is linked to already.
const askInfo = (exe, list, guess, title) => ({ exe, vague: !games.meaning(exe, title).key, games: list, guess: guess || null, linked: games.linked(cfg, exe).map(l => l.item), several: games.shared(cfg, exe) });
const askPlace = h => { const d = gameBox || screen.getPrimaryDisplay().workArea; return { x: d.x + d.width - ASK_W - 14, y: d.y + 14, width: ASK_W, height: h }; };
function showAsk() {
  const more = nowGame ? games.linked(cfg, nowGame.exe).filter(l => !nowGame.guess || l.item !== nowGame.guess.id).slice(0, 3).length : 0, high = ASK_H + (more ? 12 + more * ASK_ROW : 0);
  askWin = new BrowserWindow({
    ...askPlace(high), frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  const own = askWin, id = own.webContents.id; uiSenders.add(id);
  own.setAlwaysOnTop(true, 'screen-saver', 2); own.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  own.loadFile(path.join(__dirname, 'ui', 'ask.html'));
  own.once('ready-to-show', () => { if (!own.isDestroyed()) own.showInactive(); });
  own.on('closed', () => { uiSenders.delete(id); if (askWin === own) askWin = null; });
  askSince = Date.now(); askMouse = null; own.webContents.on('did-finish-load', () => { askMouse = null; askTick(); });
  clearTimeout(askTimer); askTimer = setTimeout(() => answered(true), 60000); // no answer: it asks again the next time the program starts
}
// While it's up: gone if the game takes the screen again (it comes back later), and short if the game keeps the mouse to itself.
let askSince = 0, askMouse = null;
function askTick() {
  if (!askWin || askWin.isDestroyed()) return;
  if (holdsScreen()) { if (nowGame) { nowGame.held = true; nowGame.free = 0; } closeAsk(); return; }
  // Can you click it? Not if the game hides the pointer, or keeps it inside a place where this isn't.
  const kept = border.clip(), here = askWin.getBounds(), mouse = !exclusiveNow() && border.pointer() !== false && (!kept || touches(kept, process.platform === 'win32' ? screen.dipToScreenRect(askWin, here) : here));
  if (mouse !== askMouse) { askMouse = mouse; askWin.setIgnoreMouseEvents(!mouse); askWin.webContents.send('gso:mouse', mouse); if (!mouse) askSince = Date.now(); }
  if (!mouse && Date.now() - askSince > 25000) answered(true);
}
setInterval(askTick, 1000);
function closeAsk() { clearTimeout(askTimer); const w = askWin; askWin = null; if (w && !w.isDestroyed()) w.destroy(); }
function answered(later) { if (nowGame) { nowGame.settled = true; nowGame.handled = nowGame.key; nowGame.later = !!later; } closeAsk(); }
let picking = null; // { exe, settings, add }: which program the picker is about
async function pickGame(exe, add) {
  const forSettings = !!exe, about = exe || (nowGame && nowGame.exe); if (!about) return;
  const behind_ = forSettings ? null : freezeCandidate();
  let list = null; try { list = !forSettings && nowGame.games || await listGames(); } catch (e) {}
  if (!forSettings) { answered(); captureReturnTarget(); }
  if (!list) return;
  if (pickWin && !pickWin.isDestroyed()) pickWin.destroy();
const running = !forSettings && nowGame, hint = running ? nowGame.guess || (games.shared(cfg, about) ? null : games.guess(nowGame, list)) : games.has(cfg.gameLinks, about) ? null : games.guess({ exe: about }, list);
  picking = { ...askInfo(about, list, hint, running ? nowGame.title : ''), settings: forSettings, add: !!add, title: running ? nowGame.title : '' };
  pickWin = new BrowserWindow({
    width: 540, height: 600, title: 'Which game is this?', autoHideMenuBar: true, show: false, minimizable: false, maximizable: false, fullscreenable: false, alwaysOnTop: true, skipTaskbar: true,
    backgroundColor: paper(), webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  const own = pickWin, id = own.webContents.id; uiSenders.add(id);
  own.setAlwaysOnTop(true, 'screen-saver', 1); own.loadFile(path.join(__dirname, 'ui', 'pick.html'), lookOf());
  if (gameBox) own.setPosition(Math.max(0, Math.round(gameBox.x + (gameBox.width - 540) / 2)), Math.max(0, Math.round(gameBox.y + (gameBox.height - 600) / 2)));
  own.once('ready-to-show', () => { if (!own.isDestroyed()) { own.show(); own.moveTop(); own.focus(); takeFront(own); if (behind_) { pendingFreeze = behind_; freezeGame(behind_); } } });
  own.on('closed', () => { uiSenders.delete(id); if (pickWin === own) { pickWin = null; picking = null; } setTimeout(letGo, 0); });
}
function closePick(back) {
  const w = pickWin, was = picking; pickWin = null; picking = null;
  if (!w || w.isDestroyed()) return;
  if (back && was && !was.settings) { // the game wakes up once the button is let go, is in front again, and then the window goes
    w.setOpacity(0); hiding = true;
    (async () => { try { if (frozen) await whenPadReleased(1200); } finally { hiding = false; } if (!(overlay && overlay.isVisible())) unfreezeGame('answered'); lastFocusReturn = returnFocusToGame(); if (!w.isDestroyed()) w.destroy(); })();
    return;
  }
  w.destroy();
}
// Nothing of ours is open any more: the game goes on.
async function letGo() { if (!frozen || hiding || picking_() || (overlay && overlay.isVisible())) return; await whenPadReleased(1200); if (!hiding && !picking_() && !(overlay && overlay.isVisible())) unfreezeGame('answered'); }
function linkGame(id) {
  const about = picking || (nowGame && { exe: nowGame.exe, games: nowGame.games || [], title: nowGame.title }), game = about && about.games.find(x => x.id === id); if (!game) return false;
  if (about.settings) { games.link(cfg, about.exe, game, { add: about.add }); saveCfg(); gamesChanged(); closePick(false); return true; }
  answered(); closePick(false); openGuide(about.exe, game, 'picked', about.title); return true;
}
function neverGame() {
  const about = picking || nowGame; if (!about) return;
  cfg.gameNever = [...cfg.gameNever.filter(x => x !== about.exe), about.exe]; delete cfg.gameLinks[about.exe]; saveCfg(); gamesChanged();
  if (!about.settings) answered(); closePick(true); updateBadgeVisibility(); pushState();
}
function laterGame(how) {
  const settings = picking && picking.settings; if (!settings) answered(true);
  closePick(how !== 'open'); if (how === 'open') showOverlay();
}
// From Settings: forget what was said about a program. A game that's running is asked about again.
function forgetGame(exe, item) {
  exe = games.exeName(exe); games.unlink(cfg, exe, Number.isInteger(item) ? item : 0); cfg.gameNever = cfg.gameNever.filter(x => x !== exe); saveCfg(); gamesChanged(); updateBadgeVisibility();
  if (nowGame && nowGame.exe === exe) { nowGame.settled = false; nowGame.tries = 0; nowGame.handled = ''; nowGame.later = false; }
}
// From Settings, for a program that plays several games: go by the title, ask every time, or always open the same one.
function howGame(exe, how) {
  const l = cfg.gameLinks[games.exeName(exe)]; if (!l || !l.games) return;
  if (how === 'ask' || how === 'same') l.how = how; else delete l.how;
  saveCfg(); gamesChanged();
}

// ------------------------------------------------------------------ signing in by itself
// The dashboard writes a new key into the person's own data folder each time it starts. Reading it shows that this is the same
// person on the same PC, so there is no password to type. The key only ever goes to a dashboard on this PC.
const keyFile = () => process.env.GSO_KEY_FILE || path.join(process.env.LOCALAPPDATA || '', 'Your Media Dashboard', 'data', 'overlay.key');
let access = 'unknown', lettingIn = null;
async function askSite(address, options) {
  return withTimeout(site.webContents.session.fetch(new URL(cfg.url).origin + address, { credentials: 'include', cache: 'no-store', ...options }), 6000);
}
// 'yes', 'new' (no password chosen yet), 'no', 'offline', or 'nosite' without an address.
function letIn() {
  if (!lettingIn) lettingIn = (async () => {
    let home; try { home = new URL(cfg.url); } catch (e) { return 'nosite'; }
    try {
      const now = await (await askSite('/api/status')).json();
      if (now.logged_in) return 'yes';
      if (now.app !== 'your-media-dashboard') return 'no';
      if (now.needs_setup) return 'new';
      if (home.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(home.hostname)) return 'no';
      const key = fs.readFileSync(keyFile(), 'utf8').trim();
      const r = await askSite('/api/overlay-login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ key }) });
      if (!r.ok) return 'no';
      if (sameSite(site.webContents.getURL(), cfg.url)) site.webContents.reload(); else site.webContents.loadURL(cfg.url);
      if (friends) friends.poll().catch(() => {});
      return 'yes';
    } catch (e) { return e && e.code === 'ENOENT' ? 'no' : 'offline'; }
  })().then(a => { access = a; return a; }).finally(() => { lettingIn = null; });
  return lettingIn;
}
// The dashboard may still be starting, or may have been restarted.
setInterval(() => { if (site && cfg.url && (access !== 'yes' || friendStatus.state === 'signin')) letIn(); }, 4000);

// ------------------------------------------------------------------ tray
function trayIcon() {
  const p = path.join(__dirname, '..', 'assets', process.platform === 'win32' ? 'tray.ico' : 'tray.png');
  const img = nativeImage.createFromPath(p);
  return img.isEmpty() ? nativeImage.createEmpty() : img;
}
function buildTrayMenu() {
  if (!tray) return;
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: `Show / hide overlay\t${cfg.keyHotkey || ''}`, click: toggleOverlay },
    { label: 'Show the G bar', type: 'checkbox', checked: cfg.badgeVisible, click: m => setBadgeVisible(m.checked) },
    { label: 'Put the G bar back in its corner', enabled: !!spot('badgePos'), click: resetBadgePosition },
    { label: 'Clear the G bar (forget current game)', click: clearBadge },
    { label: 'Clear cache & reload', click: () => clearCache() },
    { type: 'separator' },
    { label: 'Settings…', click: openSettings },
    { label: 'Set up again…', click: openSetup },
    { type: 'separator' },
    { label: 'Quit', click: () => { quitting = true; app.quit(); } }
  ]));
}

// ------------------------------------------------------------------ IPC (UI windows only; your website gets no access)
const handle = (ch, fn) => ipcMain.handle('gso:' + ch, (e, ...a) => { if (!uiSenders.has(e.sender.id)) throw new Error('denied'); return fn(...a); });
handle('state', () => state());
handle('toggle', () => toggleOverlay());
handle('hide', () => hideOverlay());
handle('badge-hover', on => { if (badge && !drag) badge.setIgnoreMouseEvents(!on, { forward: true }); });
handle('badge-drag', (phase, ox, oy) => {
  if (phase === 'start') dragStart(ox, oy);
  else { dragEnd(true); badge.setIgnoreMouseEvents(true, { forward: true }); }
});
handle('badge-reset', () => resetBadgePosition());
handle('badge-for', which => { chosen(which === 'game' ? 'game' : 'all'); badge.setIgnoreMouseEvents(true, { forward: true }); });
// This game gets a place of its own (it starts where it is now), or goes along with every other game again.
handle('place-own', (what, on) => setPlace(what, on ? places.now(cfg, placed, what) : undefined));
handle('place-set', (what, v) => {
  if (!places.has(cfg, placed, what)) return placesInfo(); // the game has closed in the meantime
  if (what !== 'bar') return places.CORNERS.includes(v) ? setPlace(what, v) : placesInfo();
  const was = places.now(cfg, placed, 'bar'), bar = v && v.corner ? { corner: v.corner, pos: null, dock: was.dock && String(v.corner).startsWith('bottom') } : { corner: v && v.dock ? was.corner.replace('top-', 'bottom-') : was.corner, pos: v && v.dock ? null : was.pos, dock: !!(v && v.dock) };
  if (!places.CORNERS.includes(bar.corner)) return placesInfo();
  if (bar.dock && !was.dock) cfg.badgeTucked = true;
  return setPlace('bar', bar);
});
handle('place-forget', id => { rearrange(() => places.forget(cfg, String(id))); saveCfg(); tellPlaces(); return placesInfo(); });
handle('toast-hover', (kind, on) => { const w = kind === 'friend' ? friendWin : toastWin; if (w && !w.isDestroyed()) w.setIgnoreMouseEvents(!on, { forward: true }); });
handle('toast-dismiss', (kind, uid) => dismissPopups(kind, uid));
handle('close-settings', () => closeSettings());
handle('settings', () => openSettings());
handle('setup', () => openSetup());
handle('setup-later', () => { setupLater = true; closeCard(); });
handle('setup-done', how => finishSetup(how));
handle('signed-in', () => letIn());
handle('game-now', () => picking || (nowGame ? askInfo(nowGame.exe, nowGame.games || [], nowGame.guess, nowGame.title) : null));
handle('border-forget', exe => { borderForget(games.exeName(exe)); return { borderlessGames: cfg.borderlessGames, borderlessNever: cfg.borderlessNever, screenKeeps: cfg.screenKeeps, borderlessLeaving: cfg.borderlessLeaving }; });
handle('game-pick', (exe, add) => pickGame(typeof exe === 'string' ? games.exeName(exe) : undefined, add === true));
handle('game-how', (exe, how) => howGame(exe, how));
handle('game-link', id => linkGame(id));
handle('game-never', () => neverGame());
handle('game-later', how => laterGame(how));
handle('game-forget', (exe, item) => forgetGame(exe, item));
handle('game-allow', (exe, on) => { exe = games.exeName(exe); cfg.gameAllowed = cfg.gameAllowed.filter(x => x !== exe); if (on !== false && firstTime.NOT_GAMES.has(exe)) cfg.gameAllowed.push(exe); saveCfg(); gamesChanged(); updateBadgeVisibility(); });
handle('left-alone', () => ({ browsers: firstTime.BROWSERS, video: firstTime.VIDEO }));
handle('nav', a => {
  const wc = site.webContents, h = wc.navigationHistory;
  if (a === 'back' && h.canGoBack()) h.goBack();
  else if (a === 'fwd' && h.canGoForward()) h.goForward();
  else if (a === 'reload') wc.reload();
  else if (a === 'home' && cfg.url) wc.loadURL(cfg.url);
});
handle('set-opacity', v => { cfg.opacity = Math.max(0.1, Math.min(1, +v || DEFAULTS.opacity)); applyOpacity(cfg.opacity); saveCfg(); pushState(); });
handle('get-config', () => ({ places: placesInfo(), newLayout: isNew(cfg), cfg: { ...cfg, last: undefined }, fgAvailable: !!(fgCtl && fgCtl.available), fgError: fgCtl && fgCtl.error, padStatus, hotkeyErrors, defaults: DEFAULTS, padLabels: pad.LABELS, platform: process.platform }));
handle('set-config', patch => setConfigImpl(patch));
handle('pause-list', () => pauseRows());
handle('pause-game', (exe, yes) => {
  const on = pausing.turn(cfg, exe, !!yes); saveCfg();
  if (!on && frozen && frozen.exe === games.exeName(exe)) unfreezeGame('turned off');
  if (on && overlay && overlay.isVisible() && pendingFreeze && pendingFreeze.exe === games.exeName(exe)) freezeGame(pendingFreeze);
  return pauseRows();
});
handle('pause-seen', () => { cfg.pauseNote = false; saveCfg(); return pauseRows(); });
function setConfigImpl(patch) {
  const errors = [];
  const p = { ...patch };
  if ('url' in p) {
    const u = normaliseUrl(p.url);
    if (p.url && !u) errors.push('That website address isn’t valid.');
    else if (u !== cfg.url) { cfg.url = u; if (u) site.webContents.loadURL(u); }
    delete p.url;
  }
  for (const k of ['opacity', 'hoverOpacity']) if (k in p) p[k] = Math.max(0.1, Math.min(1, +p[k]));
  if ('padHoldMs' in p) p.padHoldMs = Math.max(0, Math.min(3000, parseInt(p.padHoldMs, 10) || 0));
  if ('padCombo' in p) p.padCombo = (p.padCombo || []).filter(b => pad.BUTTONS[b]);
  if ('dismissPadCombo' in p) p.dismissPadCombo = (p.dismissPadCombo || []).filter(b => pad.BUTTONS[b]);
  if ('borderlessPadCombo' in p) p.borderlessPadCombo = (p.borderlessPadCombo || []).filter(b => pad.BUTTONS[b]);
  for (const k of ['borderlessOn', 'borderlessAsk', 'borderlessRemember']) if (k in p) p[k] = !!p[k];
  delete p.borderlessGames; delete p.borderlessNever; delete p.borderlessTold; delete p.borderlessHelpers; delete p.borderlessLeaving; delete p.screenKeeps;
  if ('badgePadCombo' in p) p.badgePadCombo = (p.badgePadCombo || []).filter(b => pad.BUTTONS[b]);
  if ('badgeAutoHide' in p && !['earned', 'always', 'fullscreen', 'games'].includes(p.badgeAutoHide)) delete p.badgeAutoHide;
  if ('gameList' in p) p.gameList = [...new Set((Array.isArray(p.gameList) ? p.gameList : String(p.gameList).split(/[\n,;]+/))
    .map(x => String(x).trim().toLowerCase().split(/[\\/]/).pop()).filter(Boolean).map(x => x.endsWith('.exe') ? x : x + '.exe'))].slice(0, 100);
  delete p.seenApps; delete p.names; delete p.gameLinks; delete p.gameNever; delete p.gameAllowed; // those have their own buttons
  for (const k of ['gameAsk', 'gameOpen']) if (k in p) p[k] = !!p[k];
  if (p.gameAsk === false) closeAsk();
  delete p.colour; delete p.savesTold; if ('ownColours' in p) { p.ownColours = !!p.ownColours; setTimeout(wearAll, 0); }
  delete p.pauseGames; delete p.pauseNever; delete p.pauseNote; delete p.gamePlaces; // each game has its own switch
  if ('gameName' in p) { renameCurrent(p.gameName); delete p.gameName; }
  if ('badgeCorner' in p && !TOAST_CORNERS.includes(p.badgeCorner)) delete p.badgeCorner;
  for (const k of ['badgeDock', 'badgeTucked', 'barComes']) if (k in p) p[k] = !!p[k];
  const docked = dockOn();
  if (p.badgeDock) { // it needs the bottom of the screen, and a bar that is there
    const c = p.badgeCorner || cfg.badgeCorner; p.badgeCorner = c.replace('top-', 'bottom-'); p.takeTurns = true; p.badgeTucked = true;
    if ((p.badgeAutoHide || cfg.badgeAutoHide) === 'earned') p.badgeAutoHide = 'fullscreen';
  } else if (p.badgeCorner && p.badgeCorner.startsWith('top')) p.badgeDock = false;
  if ('takeTurns' in p) p.takeTurns = !!p.takeTurns;
  if ('friendClear' in p) { const n = +p.friendClear; if (Number.isFinite(n)) p.friendClear = Math.min(0.9, Math.max(0, n)); else delete p.friendClear; }
  if ('edge' in p) { const n = Math.round(+p.edge); if (Number.isFinite(n)) p.edge = Math.min(60, Math.max(0, n)); else delete p.edge; }
  delete p.layout; delete p.layoutBefore; delete p.layoutNews;
  const wasTurns = turnsOn();
  if ('toastCorner' in p && !TOAST_CORNERS.includes(p.toastCorner)) delete p.toastCorner;
  if ('toastSeconds' in p) { const n = Math.round(+p.toastSeconds); if (Number.isFinite(n)) p.toastSeconds = Math.min(60, Math.max(8, n)); else delete p.toastSeconds; }
  if ('barSeconds' in p) { const n = Math.round(+p.barSeconds); if (Number.isFinite(n)) p.barSeconds = Math.min(30, Math.max(2, n)); else delete p.barSeconds; }
  if ('toastMany' in p) p.toastMany = !!p.toastMany;
  if ('toastEnabled' in p) p.toastEnabled = !!p.toastEnabled;
  if ('toastHold' in p) { p.toastHold = !!p.toastHold; setTimeout(toastTick, 0); }
  if ('friendCorner' in p && !TOAST_CORNERS.includes(p.friendCorner)) delete p.friendCorner;
  if ('friendSeconds' in p) { const n = Math.round(+p.friendSeconds); if (Number.isFinite(n)) p.friendSeconds = Math.min(30, Math.max(3, n)); else delete p.friendSeconds; }
  if ('friendPollSeconds' in p) { const n = Math.round(+p.friendPollSeconds); if (Number.isFinite(n)) p.friendPollSeconds = Math.min(300, Math.max(5, n)); else delete p.friendPollSeconds; }
  if ('soundVolume' in p) { const n = +p.soundVolume; if (Number.isFinite(n)) p.soundVolume = Math.min(1, Math.max(0, n)); else delete p.soundVolume; }
  for (const k of ['friendEnabled', 'friendInGame', 'soundMine', 'soundFriend']) if (k in p) p[k] = !!p[k];
  for (const k of Object.keys(p)) if (k in DEFAULTS && !['last', 'overlayBounds', 'badgePos', 'setupDone'].includes(k)) cfg[k] = p[k];
  if ('startWithWindows' in p && process.platform === 'win32') app.setLoginItemSettings({ openAtLogin: !!cfg.startWithWindows, args: ['--background'] });
  if ('keyHotkey' in p || 'dismissHotkey' in p || 'badgeHotkey' in p) errors.push(...registerHotkeys());
  if ('borderlessHotkey' in p || 'borderlessOn' in p) borderListen();
  if ('badgeAutoHide' in p || 'gameList' in p) { override = null; updateBadgeVisibility(); }
  if ('edge' in p) { placeBadge(); placeToasts(); if (dockOn()) { dockMode = null; showDock(); } }
  if ('badgeCorner' in p) { cfg.badgePos = null; placeBadge(); } // picking a corner replaces a dragged position
  if (turnsOn() !== wasTurns || dockOn() !== docked) startTurns();
  if ('toastCorner' in p || 'badgeCorner' in p || 'friendCorner' in p) { placeToasts(); if (toastLive.length) sendToasts(); if (friendLive.length) sendFriendToasts(); }
  if ('friendEnabled' in p && !cfg.friendEnabled) { friendLive = []; friendQueue = []; sendFriendToasts(); }
  if (friends && ('friendEnabled' in p || 'friendPollSeconds' in p || 'url' in patch)) { if ('url' in patch) { friends.forgetAvatars(); } friends.restart(); }
  if ('toastEnabled' in p && !cfg.toastEnabled) { toastQueue = []; if (turnsOn()) turns.drop(); else { toastLive = []; sendToasts(); } }
  if ('toastMany' in p) placeToasts();
  if ('friendClear' in p && friendLive.length) sendFriendToasts();
  if ('badgeVisible' in p) setBadgeVisible(!!cfg.badgeVisible);
  if (overlay && overlay.isVisible() && ('opacity' in p)) applyOpacity(cfg.opacity);
  if (choosing && 'badgeCorner' in p) { clearTimeout(choosing.timer); choosing = null; }
  saveCfg(); buildTrayMenu(); pushState(); if (cfg.gamePlaces.length || placed) tellPlaces();
  return { places: placesInfo(), ok: !errors.length, errors, newLayout: isNew(cfg), cfg: { ...cfg, last: undefined } };
}
// The new layout in one press, and back to exactly what was there.
function useLayout(on) {
  if (on ? isNew(cfg) : !cfg.layoutBefore) return { cfg: { ...cfg, last: undefined } };
  Object.assign(cfg, switchLayout(cfg, on)); override = null; clearTimeout(saveTimer); writeCfg();
  toastQueue = toastQueue.filter(t => !t.test); startTurns(); placeBadge(); placeToasts(); updateBadgeVisibility(); buildTrayMenu(); pushState();
  return { cfg: { ...cfg, last: undefined } };
}
// Going from the one way to the other: whatever is on screen goes, and the bar is where the settings say.
let barWasDocked = false;
function startTurns() {
  if (toastLive.length) { toastLive = []; sendToasts(); }
  barView = { score: cfg.last, count: null }; clearTimeout(barHide); lipAway = false; dockMode = 'gone'; hoverBar(false);
  if (dockOn() || barWasDocked) { if (badge && !badge.isDestroyed()) badge.hide(); } // it starts again from nothing, in its new place
  barWasDocked = dockOn(); placeBadge(); toBar({ dock: dockOn() ? 'gone' : null, gap: dockGap(), lip: LIP, ms: 0 });
  turns.start(!!(badge && badge.isVisible()));
  if (dockOn()) return updateBadgeVisibility();
  toBar({ on: badge.isVisible(), ms: 0 });
  if (!turnsOn()) { clearTimeout(barHide); badge.webContents.send('gso:bar', { on: true, ms: 0 }); }
  updateBadgeVisibility();
}
handle('bar-out', out => bringBar(!!out));
handle('new-layout', on => useLayout(on !== false));
handle('record-combo', async () => { try { return { combo: await padCtl.record(10000) }; } catch (e) { return { error: e.message }; } });
handle('badge-toggle', () => toggleBadge());
handle('clear-badge', () => clearBadge());
handle('clear-cache', () => clearCache());
handle('toast-test', () => { testToast(); return true; });
handle('friend-test', () => { friendTest(); return true; });
handle('friend-check', async () => { if (friends) await friends.poll(); return friendStatus; });
handle('sound-test', kind => { for (const w of [kind === 'friend' ? friendWin : toastWin]) if (w && !w.isDestroyed()) w.webContents.send('gso:toasts', { corner: spot(kind === 'friend' ? 'friendCorner' : 'toastCorner'), items: kind === 'friend' ? friendLive : toastLive, volume: cfg.soundVolume, play: kind === 'friend' ? 'friend' : 'mine' }); return true; });
handle('diagnose', () => diagnose());
handle('open-external', u => { if (/^https?:\/\//i.test(u)) shell.openExternal(u); });

// ------------------------------------------------------------------ test hooks (only when GSO_TEST=1)
function startTestServer() {
  const http = require('http');
  const port = parseInt(process.env.GSO_TEST_PORT || '47321', 10);
  http.createServer(async (req, res) => {
    const u = new URL(req.url, 'http://x'), q = u.searchParams;
    let out = {};
    try {
      if (u.pathname === '/toggle') { await toggleOverlay(); }
      if (u.pathname === '/site-js') out.result = await site.webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/hud') { out.hud = Object.fromEntries(Object.entries(hud).map(([k, w]) => [k, { on: w.isVisible(), last: w.last, at: w.getBounds(), focusable: w.isFocusable() }])); out.building = building; out.overlay = overlay.getBounds(); out.url = site.webContents.getURL(); }
      if (u.pathname === '/dare') { const w = dareWin && !dareWin.isDestroyed() ? dareWin : null; if (q.has('press')) await dares.press(q.get('press')); if (q.has('add')) dares.add(JSON.parse(q.get('add'))); out.dare = { live: dares.live, next: dares.next, free: [!!site, !quiet, inPlay(), !(overlay && overlay.isVisible()), toastLive.length, toastQueue.length, turns.step, !!askWin, !!pickWin], on: !!w && w.isVisible(), at: w && w.getBounds(), focusable: w && w.isFocusable(), keys: dareWatch.map(x => x.acc), taken: dareWatch.every(x => globalShortcut.isRegistered(x.acc)) }; if (w && q.get('js')) out.dare.result = await w.webContents.executeJavaScript(q.get('js')); }
      if (u.pathname === '/hide') { await hideOverlay(); }
      if (u.pathname === '/dismiss') dismissPopups();
      if (u.pathname === '/set') out.set = (await ipcSet(JSON.parse(q.get('patch'))));
      if (u.pathname === '/eval') out.result = await withTimeout(site.webContents.mainFrame.framesInSubtree[+q.get('frame') || 0].executeJavaScript(q.get('js')), 4000);
      if (u.pathname === '/diag') out.diag = await diagnose();
      if (q.get('folder')) (global.__folders = global.__folders || {})[q.get('exe')] = q.get('folder');
      if (u.pathname === '/fg') {
        if (!fgCtl || !fgCtl.fake) { global.__focusCalls = []; global.__fakeFront = { h: 'HWND-GAME', pid: 99999, exe: 'game.exe', fullscreen: true };
          fgCtl = { fake: true, available: true, error: null, stop() {}, current: () => fgState, title: () => fgState && fgState.title, foreground: () => global.__fakeFront,
            lastExternal: () => ({ h: 'HWND-GAME', pid: 99999 }), focusWindow: h => { global.__focusCalls.push(h); global.__fakeFront = { h, pid: 99999, exe: 'game.exe', fullscreen: true }; return true; },
            suspend: pid => { (global.__susp = global.__susp || []).push('S' + pid); return true; }, resume: pid => { (global.__susp = global.__susp || []).push('R' + pid); return true; } }; }
        if (q.get('front') === 'overlay') global.__fakeFront = { h: 'HWND-OVERLAY', pid: process.pid, exe: 'gamerscore overlay.exe' };
        if (q.get('front') === 'other') global.__fakeFront = { h: 'HWND-OTHER', pid: 88888, exe: 'discord.exe' };
        if (q.get('front') === 'game') global.__fakeFront = { h: 'HWND-GAME', pid: 99999, exe: q.get('exe') || 'game.exe', fullscreen: q.get('gfull') !== '0' };
        if (q.has('full')) onForeground({ fullscreen: q.get('full') === '1', exe: q.get('exe') || '', title: q.get('title') || '', pid: +q.get('pid') || 0 });
      }
      if (u.pathname === '/border') { // a pretend game window
        const b = global.__b = global.__b || { done: new Set(), log: [] }; if (q.has('kind')) b.kind = q.get('kind'); if (q.has('why')) b.why = q.get('why'); if (q.has('mouse')) b.mouse = q.get('mouse'); for (const k of ['box', 'clip']) if (q.has(k)) b[k] = q.get(k) ? q.get(k).split(',').map(Number) : null; if (q.has('shop')) b.shop = q.get('shop') === '1';
        border = { pointer: () => b.mouse !== '0', clip: () => b.clip ? (([x, y, width, height]) => ({ x, y, width, height }))(b.clip) : null, inside: () => b.box ? (([x, y, width, height]) => ({ x, y, width, height }))(b.box) : null, fromShop: () => !!b.shop, done: p => b.done.has(p), look: () => ({ kind: b.kind, screen: { w: 800, h: 600, usual: { w: 2560, h: 1440 } } }), force: async (h, pid) => { b.log.push('force ' + pid); if (b.why) return { ok: false, why: b.why }; b.done.add(pid); b.kind = 'borderless'; return { ok: true, w: 2560, h: 1440 }; }, centre: async (h, pid) => { b.log.push('centre ' + pid); b.done.add(pid); return { ok: true, small: true, w: 1024, h: 768, full: { w: 2560, h: 1440 } }; }, undo: async pid => { b.log.push('undo ' + pid); b.done.delete(pid); b.kind = 'exclusive'; return true; } };
        if (q.has('helper')) { const real = require('./helper'), dir = q.get('helper'); helper = dir ? { ...real, inspect: (pid, g) => real.inspect(pid, () => q.get('guard') === '1', { exe: path.join(dir, q.get('prog') || 'g9.exe'), files: (q.get('files') || '').split(',') }), remove: async f => global.__held ? 'busy' : real.remove(f) } : real; global.__held = q.get('held') === '1'; out.held = global.__held; }
        if (q.get('go')) await goBorderless(); out.border = { log: b.log, key: borderKey, keys: globalShortcut.isRegistered(cfg.borderlessHotkey || 'F24') };
      }
      if (u.pathname === '/taskbar') { global.__taskbar = +q.get('v'); placeBadge(); placeToasts(); }
      if (u.pathname === '/cursor') global.__fakeCursor = q.has('x') ? { x: +q.get('x'), y: +q.get('y') } : null;
      if (u.pathname === '/still') global.__still = q.get('v') === '1';
      if (u.pathname === '/new-layout') out.set = useLayout(q.get('v') !== '0');
      if (u.pathname === '/friend-news') friendNews([{ who: q.get('who') || 'Sam', title: q.get('title') || 'Night Owl', desc: 'Finish a level after midnight', game: 'Paper Comets', points: 15 }]);
      if (u.pathname === '/toggle-badge') toggleBadge();
      if (u.pathname === '/blur') overlay.blur();
      if (u.pathname === '/screen') { global.__screen = q.has('h') ? { width: +q.get('w'), height: +q.get('h') } : null; out.fit = fit(); }
      if (u.pathname === '/keys') global.__keys = (q.get('k') || '').split(',').filter(Boolean).map(Number);
      if (u.pathname === '/pad') {
        const B = pad.BUTTONS; const mask = (q.get('b') || '').split(',').filter(Boolean).reduce((a, k) => a | B[k], 0);
        onPadFrame({ mask, lx: +q.get('lx') || 0, ly: +q.get('ly') || 0, rx: 0, ry: +q.get('ry') || 0, now: q.has('t') ? +q.get('t') : Date.now() });
        await navQueue; await new Promise(r => setTimeout(r, 120));
        out.lastNav = lastNav;
      }
      if (u.pathname === '/clear-badge') clearBadge();
      if (u.pathname === '/clear-cache') await clearCache();
      if (u.pathname === '/toast-test') testToast();
      if (u.pathname === '/friend-test') await friendTest();
      if (u.pathname === '/friend-poll') await friends.poll();
      if (u.pathname === '/friend-reset') friends.resetSeen();
      if (u.pathname === '/friend-js') out.result = await friendWin.webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/setup-js') out.result = await (q.get('w') === 'card' ? cardWin : q.get('w') === 'ask' ? askWin : q.get('w') === 'pick' ? pickWin : setupWin).webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/settings-js') out.result = await settingsView.webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/toast-js') out.result = await toastWin.webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/cursor') global.__fakeCursor = { x: +q.get('x'), y: +q.get('y') };
      if (u.pathname === '/badge-js') out.result = await badge.webContents.executeJavaScript(q.get('js'));
      if (u.pathname === '/badge-reset') resetBadgePosition();
      out.places = { ...placesInfo(), list: cfg.gamePlaces, usual: { toastCorner: cfg.toastCorner, friendCorner: cfg.friendCorner, badgeCorner: cfg.badgeCorner, badgePos: cfg.badgePos } };
      if (u.pathname === '/displays') out.displays = screen.getAllDisplays().map(d => d.bounds);
      if (u.pathname === '/frames') out.frames = site.webContents.mainFrame.framesInSubtree.map(f => f.url);
      if (u.pathname === '/shot' && q.get('w') === 'site') { const img = await site.webContents.capturePage(); fs.writeFileSync(q.get('path'), img.toPNG()); }
      else if (u.pathname === '/shot') { const w = hud[q.get('w')] ? hud[q.get('w')] : q.get('w') === 'badge' ? badge : q.get('w') === 'toast' ? toastWin : q.get('w') === 'dare' ? dareWin : q.get('w') === 'friend' ? friendWin : q.get('w') === 'settings' ? settingsView : q.get('w') === 'setup' ? setupWin : q.get('w') === 'card' ? cardWin : q.get('w') === 'ask' ? askWin : q.get('w') === 'pick' ? pickWin : overlay; const img = await w.webContents.capturePage(); fs.writeFileSync(q.get('path'), img.toPNG()); }
      if (u.pathname === '/settings') openSettings();
      if (u.pathname === '/quit') { quitting = true; setTimeout(() => app.quit(), 50); }
      out.state = state(); out.setup = { done: cfg.setupDone, card: !!cardWin, open: !!(setupWin && !setupWin.isDestroyed()), showing: !!(setupWin && !setupWin.isDestroyed() && setupWin.isVisible()), access, settings: !!settingsView };
      out.games = { ask: !!askWin, pick: !!pickWin, now: nowGame && { exe: nowGame.exe, settled: nowGame.settled, guess: nowGame.guess && nowGame.guess.title, key: nowGame.key, handled: nowGame.handled }, links: cfg.gameLinks, never: cfg.gameNever, allowed: cfg.gameAllowed, page: site.webContents.getURL() };
      out.dock = { on: dockOn(), mode: dockMode, hover: barHover, tucked: cfg.badgeTucked, bounds: badge.getBounds(), more: toastMore };
      out.turn = { on: turnsOn(), step: turns.step, due: turns.due, bar: turns.barOn, drawn: turns.drawn && turns.drawn.earned, overlayFocused: overlay.isFocused(), focused: !!BrowserWindow.getFocusedWindow() };
      out.badgeBounds = badge.getBounds(); out.badgeVisible = badge.isVisible(); out.overlayBounds = overlay.getBounds();
      out.opacity = currentOpacity; out.cfgOpacity = cfg.opacity; out.hotkeyErrors = hotkeyErrors; out.padStatus = padStatus;
      out.overlayFocusable = overlay.isFocusable(); out.focusCalls = global.__focusCalls || []; out.returnTo = returnTo; out.lastFocusReturn = lastFocusReturn; out.dragging = !!drag; out.badgePos = cfg.badgePos; out.badgeWinVisible = badge.isVisible(); out.cfgBadgeVisible = cfg.badgeVisible; out.seenApps = cfg.seenApps; out.gameList = cfg.gameList;
      out.frozen = frozen; out.susp = global.__susp || []; out.freezeLog = freezeLog; out.names = cfg.names; out.last = cfg.last;
      out.toasts = { held: toastQueue.map(t => ({ title: t.title, quote: t.quote })), live: toastLive.map(t => ({ shownAt: t.shownAt, title: t.title, desc: t.desc, quote: t.quote, quoteFrom: t.quoteFrom || null, game: t.game, points: t.points, left: Math.round((t.until - Date.now()) / 1000) })), queued: toastQueue.length, lookup: lastLookup,
        seen: [...achSeen].map(([k, v]) => [k, v.size]), visible: !!(toastWin && toastWin.isVisible()), bounds: toastWin ? toastWin.getBounds() : null, badge: badge ? badge.getBounds() : null };
      out.friends = { status: friendStatus, live: friendLive.map(t => ({ who: t.who, title: t.title, desc: t.desc, game: t.game, points: t.points, hasAvatar: !!t.avatar, sound: t.sound, left: Math.round((t.until - Date.now()) / 1000) })),
        queued: friendQueue.length, visible: !!(friendWin && friendWin.isVisible()), bounds: friendWin ? friendWin.getBounds() : null, ownSounds: toastLive.map(t => t.sound) };
    } catch (e) { out.error = String(e && e.stack || e); }
    res.setHeader('content-type', 'application/json'); res.end(JSON.stringify(out));
  }).listen(port, '127.0.0.1');
}
async function ipcSet(patch) { return setConfigImpl(patch); }

// ------------------------------------------------------------------ lifecycle
app.on('second-instance', (_e, argv) => { if (argv.includes('--quit')) { quitting = true; app.quit(); } else openSettings(); });
app.on('window-all-closed', e => e.preventDefault && e.preventDefault()); // keep running in the tray
app.on('before-quit', () => { quitting = true; clearTimeout(saveTimer); writeCfg(); });
app.on('will-quit', () => { safetyResume(); globalShortcut.unregisterAll(); if (padCtl) padCtl.stop(); });

app.whenReady().then(() => {
  loadCfg(); barView = { score: cfg.last, count: null }; turns.start(false); barWasDocked = dockOn();
  if (process.platform === 'win32') app.setAppUserModelId('app.yourmediadashboard.overlay');
  createBadge();
  createToastWin();
  createOverlay();
  startFriends();
  letIn();
  tray = new Tray(trayIcon());
  tray.on('click', toggleOverlay);
  buildTrayMenu();
  registerHotkeys();
  startPad();
  fgCtl = fgMod.start(onForeground, ownPids);
  resumeLeftovers();
  updateBadgeVisibility();
  if (!cfg.url) openSettings();
  pushState();
  if (TEST) startTestServer();
  if (TEST) global.__gso = { toggleOverlay, showOverlay, hideOverlay, scanFrames, openSettings,
    get cfg() { return cfg; }, get state() { return state(); }, get currentOpacity() { return currentOpacity; },
    get site() { return site; }, get overlay() { return overlay; }, get badge() { return badge; }, get hotkeyErrors() { return hotkeyErrors; } };
});
