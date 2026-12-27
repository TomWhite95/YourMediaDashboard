'use strict';
const { app, BrowserWindow, WebContentsView, globalShortcut, ipcMain, Tray, Menu, screen, shell, nativeImage, nativeTheme, session } = require('electron');
const { createFriends } = require('./friends');
const { createSteam } = require('./steam');
const path = require('path');
const fs = require('fs');
const pad = require('./pad');
const firstTime = require('./setup'), { guideKey } = firstTime;
const fgMod = require('./foreground');
const games = require('./games');
const { NAV } = require('./nav');
const { INJECT, STATUS_LINE, DIAG, LOOKUP, cleanTitle, latestAchievement, validPayload } = require('./capture');

const TEST = process.env.GSO_TEST === '1';
if (process.env.GSO_KOFFI_CHECK === '1') { // packaging self-check: can the controller library load from the packaged app?
  try { const k = require('koffi'); console.log('KOFFI_OK', typeof k.load); } catch (e) { console.log('KOFFI_FAIL', e.message); }
  process.exit(0);
}
// Settings live in their own folder, so this never mixes with another overlay on the same PC.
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
  badgeCorner: 'top-right',      // top-left | top-right | bottom-left | bottom-right
  badgePos: null,                // {x, y} once you drag the badge somewhere; null = use the corner
  keyHotkey: 'Control+Shift+G',  // show / hide overlay
  dismissHotkey: 'Control+Shift+X', // clear the pop-ups on screen
  dismissPadCombo: ['BACK', 'B'],   // View + B: the same
  padEnabled: true,
  padCombo: ['BACK', 'START'],   // View + Menu: show / hide overlay
  badgeHotkey: 'Control+Shift+B',// show / hide the G badge
  badgePadCombo: ['BACK', 'RB'], // View + RB: show / hide the G badge
  badgeAutoHide: 'fullscreen',   // always | fullscreen (a game or full-screen app is in front) | games (only listed games)
  gameList: [],                  // exe names for "games" mode, e.g. shadowofmordor.exe
  seenApps: [],                  // full-screen apps seen recently, offered in Settings
  returnFocus: true,             // when the overlay closes, put focus back on the game you were playing
  padNav: true,                  // drive the open overlay with the controller (LB/RB sections, D-pad, A, B, sticks)
  freezeGame: false,             // pause the game you were in while the overlay is open, so the controller can't reach it
  freezeExclude: [],             // exe names never to pause (online games, anything with anti-cheat)
  toastEnabled: true,            // pop up a card over the game whenever an achievement unlocks
  toastCorner: 'top-right',      // top-left | top-centre | top-right | bottom-left | bottom-centre | bottom-right
  toastSeconds: 15,              // how long each pop-up stays
  toastHold: true,               // unlocks while you're in the overlay wait, and pop once you're back in the game
  friendEnabled: true,           // pop up your friend's unlocks (from your dashboard's Friends link)
  friendCorner: 'top-left',      // same choices as toastCorner
  friendSeconds: 8,              // how long each friend pop-up stays
  friendInGame: true,            // only while a game is in front of you, like the G badge. The rest wait for your next game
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
  padHoldMs: 500,
  startWithWindows: false,
  overlayBounds: null,
  last: null,                    // last active guide snapshot, shown at start-up
  setupDone: false               // the first-time setup has been finished or skipped
};
let cfg = { ...DEFAULTS };
const cfgPath = () => path.join(app.getPath('userData'), 'config.json');
function loadCfg() {
  let saved = null;
  try { saved = JSON.parse(fs.readFileSync(cfgPath(), 'utf8')); } catch (e) {}
  cfg = { ...DEFAULTS, ...saved, setupDone: (TEST && !process.env.GSO_FIRST) || firstTime.alreadyUsed(saved) };
  Object.assign(cfg, games.tidy(cfg));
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
  last: cfg.last, nameManual: !!(cfg.last && cfg.names[cfg.last.href] && cfg.names[cfg.last.href].rank >= 9), delta, badgeCustom: !!cfg.badgePos, badgeShown: badgeShownNow(), padNav: !!cfg.padNav && padStatus.connected.length > 0, fg: fgState, fgAvailable: !!(fgCtl && fgCtl.available), overlayVisible: !!(overlay && overlay.isVisible()), settingsOpen: !!settingsView,
  opacity: cfg.opacity, keyHotkey: cfg.keyHotkey, dismissHotkey: cfg.dismissHotkey, friend: friendStatus,
  padLabel: cfg.padEnabled ? pad.label(cfg.padCombo) : '', hasUrl: !!cfg.url,
  held: popupsHeld() ? toastQueue.filter(t => !t.bypass).map(t => t.title) : [],
  nav: site ? { url: site.webContents.getURL(), canBack: site.webContents.navigationHistory.canGoBack(), canFwd: site.webContents.navigationHistory.canGoForward() } : null
});
function pushState() {
  const s = state();
  for (const w of [badge, overlay]) if (w && !w.isDestroyed()) w.webContents.send('gso:state', s);
  toSettings('state', s);
  if (tray) tray.setToolTip(s.last ? `${s.last.title}: ${fmt(s.last.earned)} / ${fmt(s.last.total)} G` : 'Your Overlay');
}
const fmt = n => (Math.round(n * 1000) / 1000).toLocaleString('en-GB');

// ------------------------------------------------------------------ badge
const BADGE_W = 340, BADGE_H = 104;
function createBadge() {
  badge = new BrowserWindow({
    width: BADGE_W, height: BADGE_H, frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  uiSenders.add(badge.webContents.id);
  badge.setAlwaysOnTop(true, 'screen-saver');
  badge.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  badge.setIgnoreMouseEvents(true, { forward: true });
  badge.loadFile(path.join(__dirname, 'ui', 'badge.html'));
  badge.once('ready-to-show', () => { placeBadge(); updateBadgeVisibility(); pushState(); });
}
// ------------------------------------------------------------------ achievement pop-ups
// A separate window (it never takes focus, and clicks go past it to the game) that shows a card for every achievement the open
// guide unlocks, for toastSeconds each, up to 3 at once (more wait their turn).
const TOAST_W = 400, TOAST_H = 620, FRIEND_H = 420, TOAST_CORNERS = ['top-left', 'top-centre', 'top-right', 'bottom-left', 'bottom-centre', 'bottom-right'];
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
  const { title, desc } = splitAch(n), quote = String(n.toast || '').slice(0, 240);
  toastQueue.push({ uid: ++toastUid, id: String(n.id), title, desc, game: String(n.game || ''), points: typeof n.points === 'number' ? n.points : null, quote, quoteFrom: 'steam', born: Date.now(), key: n.key, needLine: false, tries: 0 });
  toastTick();
}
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
function popBounds(c, h) {
  const d = screen.getPrimaryDisplay().workArea, PAD = 8;
  let x = c.endsWith('right') ? d.x + d.width - TOAST_W - MARGIN + PAD : c.endsWith('left') ? d.x + MARGIN - PAD : Math.round(d.x + (d.width - TOAST_W) / 2);
  let y = c.startsWith('bottom') ? d.y + d.height - h - MARGIN + PAD : d.y + MARGIN - PAD;
  // Keep clear of the G badge if it's in the way.
  if (badge && !badge.isDestroyed() && badge.isVisible()) {
    const b = badge.getBounds();
    if (x < b.x + b.width && x + TOAST_W > b.x && y < b.y + b.height && y + h > b.y)
      y = c.startsWith('bottom') ? b.y - h + 4 : b.y + b.height - 4;
  }
  return { x, y, width: TOAST_W, height: h };
}
function placeToasts() {
  if (toastWin && !toastWin.isDestroyed()) toastWin.setBounds(popBounds(cfg.toastCorner, TOAST_H));
  if (friendWin && !friendWin.isDestroyed()) {
    const r = popBounds(cfg.friendCorner, FRIEND_H);
    // Sharing a corner with your own pop-ups: your friend's go underneath (or above, at the bottom).
    if (cfg.friendCorner === cfg.toastCorner) r.y += cfg.friendCorner.startsWith('bottom') ? -(TOAST_H - 160) : (TOAST_H - 160);
    friendWin.setBounds(r);
  }
}
function showPopWin(w, items, corner, extra) {
  if (!w || w.isDestroyed()) return;
  w.webContents.send('gso:toasts', { corner, items, volume: cfg.soundVolume, ...(extra || {}) });
  if (items.length) {
    if (!w.isVisible()) { placeToasts(); w.showInactive(); }
    w.setAlwaysOnTop(true, 'screen-saver', 2); w.moveTop();
  } else if (w.isVisible()) setTimeout(() => { if (w && !w.isDestroyed() && !(w === toastWin ? toastLive : friendLive).length) w.hide(); }, 450);
}
// One card (its ×), or everything on screen and waiting (the shortcut).
function dismissPopups(kind, uid) {
  const keep = t => uid !== undefined && t.uid !== uid;
  if (kind !== 'friend') { toastLive = toastLive.filter(keep); if (uid === undefined) toastQueue = []; sendToasts(); }
  if (kind !== 'mine') { friendLive = friendLive.filter(keep); if (uid === undefined) friendQueue = []; sendFriendToasts(); }
  for (const w of [toastWin, friendWin]) if (w && !w.isDestroyed()) w.setIgnoreMouseEvents(true, { forward: true });
  pushState(); toastTick();
}
function sendToasts() { showPopWin(toastWin, toastLive, cfg.toastCorner); }
function sendFriendToasts() { showPopWin(friendWin, friendLive, cfg.friendCorner, { kind: 'friend' }); }
// While you're using the overlay (and the game is paused behind it), new unlocks wait. They pop when you
// close it, just after the game is back, each with its full time on screen.
let popupsReleaseAt = 0;
function popupsHeld() {
  return !!(cfg.toastHold && overlay && !overlay.isDestroyed() && (overlay.isVisible() || hiding));
}
function releasePopups(delay) { popupsReleaseAt = Date.now() + delay; setTimeout(toastTick, delay + 10); }
function toastTick() {
  const now = Date.now();
  const hold = popupsHeld() || now < popupsReleaseAt;
  const before = toastLive.length;
  toastLive = toastLive.filter(t => t.until > now);
  let changed = toastLive.length !== before;
  const heldBefore = toastQueue.length;
  let rang = false;
  while (toastLive.length < 3 && toastQueue.length) {
    const i = hold ? toastQueue.findIndex(t => t.bypass) : 0;
    if (i < 0) break;
    const t = toastQueue.splice(i, 1)[0];
    t.shownAt = Date.now(); t.until = t.shownAt + (t.note ? 6 : cfg.toastSeconds) * 1000; toastLive.push(t); changed = true;
    t.sound = !t.note && !rang && cfg.soundMine ? 'mine' : null; if (!t.note) rang = true;
    recentPopups.push(t.log = { title: t.title, victoryLine: t.quote ? t.quoteFrom : 'still looking', at: new Date().toISOString() }); recentPopups = recentPopups.slice(-6); }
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
    toastQueue.push({ uid: ++toastUid, id: String(a.id || a.title), title, desc, game, points: typeof a.points === 'number' ? a.points : null, quote: '', born: Date.now(), key, needLine: true, tries: 0 });
  }
  toastTick();                        // the pop-up goes up straight away…
  [0, 900, 2500].forEach(ms => setTimeout(fillLines, ms)); // …and its victory line is added as soon as it's found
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
    if (q) { t.quote = q; t.quoteFrom = from; t.needLine = false; changed = true; if (t.log) t.log.victoryLine = from; }
    else if (t.tries >= 3) { t.needLine = false; if (t.log) t.log.victoryLine = 'not found'; }
  }
  lastLookup = { at: new Date().toISOString(), ms: Date.now() - t0, frames: frameLog };
  if (changed && toastLive.length) sendToasts();
}
function testToast() {
  const g = cfg.last ? cfg.last.title : 'Your game';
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
  createSteam({ getSession: () => session.fromPartition('persist:site'), getCfg: () => cfg, withTimeout, guideKey, onNew: steamNews }).start();
}

const MARGIN = 14, SNAP = 24;
function cornerPos() {
  const d = screen.getPrimaryDisplay().workArea;
  return {
    x: cfg.badgeCorner.includes('right') ? d.x + d.width - BADGE_W - MARGIN : d.x + MARGIN,
    y: cfg.badgeCorner.includes('bottom') ? d.y + d.height - BADGE_H - MARGIN : d.y + MARGIN
  };
}
// Keep the badge fully on the monitor it's on, and snap it to edges (14 px in) when it's close.
function settle(x, y) {
  const disp = screen.getDisplayNearestPoint({ x: Math.round(x + BADGE_W / 2), y: Math.round(y + BADGE_H / 2) });
  const b = disp.bounds;
  x = Math.min(Math.max(x, b.x), b.x + b.width - BADGE_W);
  y = Math.min(Math.max(y, b.y), b.y + b.height - BADGE_H);
  const L = b.x + MARGIN, R = b.x + b.width - BADGE_W - MARGIN, T = b.y + MARGIN, B = b.y + b.height - BADGE_H - MARGIN;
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
  const p = cfg.badgePos && onSomeScreen(cfg.badgePos) ? cfg.badgePos : cornerPos(); // a monitor that's gone falls back to the corner
  badge.setBounds({ x: p.x, y: p.y, width: BADGE_W, height: BADGE_H });
}
// Dragging: the badge's grip reports press/release; while held, the badge follows the cursor.
let drag = null;
const cursorPoint = () => (TEST && global.__fakeCursor) || screen.getCursorScreenPoint();
function dragStart(ox, oy) {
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
  cfg.badgePos = p; saveCfg(); buildTrayMenu(); pushState();
  toSettings('state', state());
}
function resetBadgePosition() { dragEnd(false); cfg.badgePos = null; saveCfg(); placeBadge(); buildTrayMenu(); pushState(); }
// ------------------------------------------------------------------ when the badge shows
// Shown = your on/off switch AND (overlay open OR "always" OR a game is in front), with a hotkey override
// for "show it now" outside a game. The override clears when you go in or out of a game.
let fgCtl = null, fgState = null, override = null, lastAllow = null;
function autoAllows() {
  if (overlay && overlay.isVisible()) return true;
  if (cfg.badgeAutoHide === 'always' || !fgCtl || !fgCtl.available) return true; // no detection: just show
  const f = fgState || {};
  if (cfg.gameNever.includes(games.exeName(f.exe)) || (f.fullscreen && firstTime.leftAlone(f.exe, cfg.gameAllowed))) return false; // you said it isn't a game, or it's a browser or a film
  if (cfg.badgeAutoHide === 'games') return !!f.exe && (cfg.gameList.includes(f.exe) || games.has(cfg.gameLinks, f.exe));
  return !!f.fullscreen;
}
function badgeShownNow() { return !!cfg.badgeVisible && (override === 'shown' || autoAllows()); }
function updateBadgeVisibility() {
  if (!badge || badge.isDestroyed()) return;
  const allow = autoAllows();
  if (lastAllow !== null && allow !== lastAllow) override = null;
  lastAllow = allow;
  const show = badgeShownNow();
  if (show && !badge.isVisible()) { placeBadge(); badge.showInactive(); badge.setAlwaysOnTop(true, 'screen-saver'); }
  else if (!show && badge.isVisible()) badge.hide();
}
function setBadgeVisible(v) {
  cfg.badgeVisible = !!v; override = null; saveCfg();
  updateBadgeVisibility(); buildTrayMenu(); pushState();
}
// Hotkey: hide it if it's showing; show it if it's hidden (even outside a game, until you next go in/out of one).
function toggleBadge() {
  if (badgeShownNow()) { cfg.badgeVisible = false; override = null; }
  else { cfg.badgeVisible = true; override = autoAllows() ? null : 'shown'; }
  saveCfg(); updateBadgeVisibility(); buildTrayMenu(); pushState();
}
function onForeground(f) {
  fgState = { fullscreen: !!f.fullscreen, exe: f.exe || '', pid: f.pid || 0, title: f.title || '' };
  noticeGame();
  if (f.fullscreen && f.exe && !['desktop', 'explorer.exe'].includes(f.exe)) {
    const seen = [f.exe, ...cfg.seenApps.filter(x => x !== f.exe)].slice(0, 12);
    if (seen.join() !== cfg.seenApps.join()) { cfg.seenApps = seen; saveCfg(); }
  }
  if (firstTime.shouldOffer({ done: cfg.setupDone, later: setupLater, f, allowed: cfg.gameAllowed })) showCard();
  else if (cardWin && !f.fullscreen) closeCard(); // back at the desktop: it comes back with the next game
  updateBadgeVisibility(); pushState();
}
const ownPids = () => { try { return [process.pid, ...app.getAppMetrics().map(m => m.pid)]; } catch (e) { return [process.pid]; } };

// ------------------------------------------------------------------ clearing
function clearBadge() {
  // Also forget the automatic game name for the open guide (a name you typed in Settings is kept).
  if (cfg.last && cfg.names[cfg.last.href] && cfg.names[cfg.last.href].rank < 9) delete cfg.names[cfg.last.href];
  if (cfg.last) nameSources.delete(cfg.last.href);
  cfg.last = null; delta = null; frameSeen.clear(); prevKeys = new Set(); saveCfg(); pushState();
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
// (the same thing "pause any game" tools do). Only the full-screen app you came from is ever paused.
const NEVER_FREEZE = new Set(['explorer.exe', 'desktop', 'dwm.exe', 'csrss.exe', 'winlogon.exe', 'svchost.exe', 'taskmgr.exe', 'lsass.exe', 'system', 'steam.exe', 'steamwebhelper.exe', 'gamebar.exe', 'gamebarftserver.exe', 'discord.exe']);
let frozen = null, freezeLog = [], lastPadFrame = null;
const frozenPath = () => path.join(app.getPath('userData'), 'frozen.json');
function freezeCandidate() {
  if (!fgCtl || !fgCtl.suspend || !fgCtl.foreground) return null;
  const cur = fgCtl.foreground();
  const pick = cur && cur.pid && !ownPids().includes(cur.pid) ? cur : null;
  if (!pick || !pick.exe || NEVER_FREEZE.has(pick.exe) || firstTime.leftAlone(pick.exe, cfg.gameAllowed) || cfg.freezeExclude.includes(pick.exe) || cfg.gameNever.includes(pick.exe)) return null;
  // Only something you were playing: full screen, or on your games list.
  if (!(pick.fullscreen || (fgState && fgState.fullscreen && fgState.exe === pick.exe) || cfg.gameList.includes(pick.exe))) return null;
  return { pid: pick.pid, exe: pick.exe };
}
function freezeGame(target) {
  if (!cfg.freezeGame || frozen || !target) return false;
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

function showOverlay() {
  askLook();
  if (!overlay) return;
  letIn();
  if (!overlay.isVisible()) { captureReturnTarget(); pendingFreeze = freezeCandidate(); }
  applyOpacity(cfg.opacity);
  overlay.show();
  updateBadgeVisibility();
  overlay.setAlwaysOnTop(true, 'screen-saver');
  overlay.moveTop();
  overlay.focus();
  if (pendingFreeze) freezeGame(pendingFreeze);
  pushState();
}
let pendingFreeze = null, hiding = false;
async function hideOverlay() {
  if (!overlay || overlay.isDestroyed() || !overlay.isVisible() || hiding) return;
  if (frozen) { hiding = true; try { await whenPadReleased(1200); } finally { hiding = false; } unfreezeGame('closed'); }
  if (overlay.isDestroyed() || !overlay.isVisible()) return;
  lastFocusReturn = returnFocusToGame(); // switch to the game first, then hide, so Windows doesn't pick another window
  overlay.hide(); closeSettings(); updateBadgeVisibility(); pushState();
  if (toastQueue.length) releasePopups(450); // the game is back first, then they pop
}
let lastFocusReturn = null;
function toggleOverlay() {
  if (setupWin && !setupWin.isDestroyed() && setupWin.isVisible()) { setupWin.webContents.send('gso:pressed', true); return; } // trying the shortcut out during setup
  if (overlay && overlay.isVisible()) return hideOverlay();
  if (pickWin && !pickWin.isDestroyed()) { pickWin.focus(); return; }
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
  for (const w of [badge, overlay]) if (w && !w.isDestroyed() && w.isVisible()) w.setAlwaysOnTop(true, 'screen-saver');
  if (frozen && (!overlay || overlay.isDestroyed() || !overlay.isVisible()) && !hiding) unfreezeGame('watchdog'); // never leave a game paused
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
      const reappeared = !prevKeys.has(key);
      const p = r.p || {};
      const name = resolveName(key, [
        { src: 'payload', rank: 6, value: typeof (p.game || p.gameTitle || p.gameName) === 'string' ? (p.game || p.gameTitle || p.gameName) : '' },
        { src: 'heading', rank: 5, value: (line && line.guide) || '' },
        { src: 'frame', rank: 3, value: r.frame && !r.top ? r.title : '' },
        { src: 'guideframe', rank: 2, value: guideFrame ? guideFrame.title : '' },
        { src: 'page', rank: 1, value: topTitle }
      ], p);
      if (Array.isArray(p.achievements)) detectUnlocks(key, p.achievements, name, toastTexts);
      if (!prev || prev.sig !== sig || (reappeared && (!cfg.last || cfg.last.href !== key))) setActive({ ...r, href: key, title: name });
      else if (cfg.last && cfg.last.href === key && cfg.last.title !== name) { cfg.last.title = name; saveCfg(); pushState(); }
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
  cfg.last.title = n || cleanTitle('', key);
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
function onPadFrame(f) {
  lastPadFrame = { ...f, seen: Date.now() };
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
  saveCfg(); pushState();
}

// ------------------------------------------------------------------ hotkeys
let hotkeyErrors = [];
function registerHotkeys() {
  globalShortcut.unregisterAll();
  hotkeyErrors = [];
  const reg = (acc, fn, name) => {
    if (!acc) return;
    try { if (!globalShortcut.register(acc, fn)) hotkeyErrors.push(`${name} (${acc}) is already used by another app.`); }
    catch (e) { hotkeyErrors.push(`${name} (${acc}) isn't a valid shortcut.`); }
  };
  reg(cfg.keyHotkey, toggleOverlay, 'Show/hide overlay');
  reg(cfg.dismissHotkey, () => dismissPopups(), 'Dismiss pop-ups');
  reg(cfg.badgeHotkey, toggleBadge, 'Show/hide G badge');
  return hotkeyErrors;
}
let padStatus = { available: false, error: null, connected: [] };
function startPad() {
  padCtl = pad.start(() => cfg.padEnabled ? [
    { id: 'overlay', combo: cfg.padCombo, holdMs: cfg.padHoldMs, fire: toggleOverlay },
    { id: 'badge', combo: cfg.badgePadCombo, holdMs: cfg.padHoldMs, fire: toggleBadge },
    { id: 'dismiss', combo: cfg.dismissPadCombo, holdMs: Math.min(cfg.padHoldMs, 200), fire: () => dismissPopups() }
  ] : [], s => {
    padStatus = { ...s };
    toSettings('pad', padStatus);
    pushState();
  }, onPadFrame);
}

// ------------------------------------------------------------------ light or dark, as the dashboard is
const isDark = () => cfg.look === 'dark' || (cfg.look === 'auto' && nativeTheme.shouldUseDarkColors), paper = () => isDark() ? '#1d1b19' : '#f6f1ea';
const lookOf = () => ({ query: { look: isDark() ? 'dark' : 'light' } });
async function askLook() {
  if (!site || !cfg.url) return;
  try { const { app: name, look } = await (await askSite('/api/status')).json(); if (name === 'your-media-dashboard' && ['light', 'dark', 'auto'].includes(look) && look !== cfg.look) { cfg.look = look; saveCfg(); } } catch (e) { return; }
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
let setupLater = false, cardTimer = null;
function showCard() {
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
  if (!g || !fgState || !fgState.fullscreen || games.exeName(fgState.exe) !== g.exe || !games.shared(cfg, g.exe)) return;
  const title = titleNow(g), key = games.meaning(g.exe, title).key;
  if (key !== g.key) { g.key = key; g.keyAt = Date.now(); }
  g.title = title;
  if (!key || key === g.handled || Date.now() - g.keyAt < 1500) return;
  const l = games.has(cfg.gameLinks, g.exe) && cfg.gameLinks[g.exe]; if (l && l.how === 'same' && g.settled) return;
  if (askWin && g.asked !== key) closeAsk(); // the question was about the one before
  if (g.settled && g.games) {
    const sure = games.which(cfg, { exe: g.exe, title }, g.games).open;
    if (sure || (games.mayChange(cfg, g.exe) && !g.later)) { g.settled = false; g.tries = 0; } else g.handled = key;
  }
}
function noticeGame() {
  if (firstTime.isGame(fgState, cfg.gameAllowed)) {
    const exe = games.exeName(fgState.exe);
    if (!nowGame || nowGame.exe !== exe || (fgState.pid && nowGame.pid && nowGame.pid !== fgState.pid)) { closeAsk(); nowGame = { exe, pid: fgState.pid, title: fgState.title, since: Date.now(), settled: false, tries: 0 }; }
  } else closeAsk(); // back at the desktop: it returns with the game, unless you've answered
}
async function listGames() {
  if (await letIn() !== 'yes') return null;
  const r = await askSite('/api/items?type=games');
  return r.ok ? games.choices((await r.json()).items) : null;
}
const inTheWay = () => !!(overlay && overlay.isVisible()) || !!(setupWin && !setupWin.isDestroyed()) || !!cardWin || !!askWin || !!(pickWin && !pickWin.isDestroyed());
let lookingAt = null;
async function gameTick() {
  const g = nowGame; readTitle(g);
  // A few seconds' grace: launchers and intro screens come and go.
  if (!g || g.settled || lookingAt || !cfg.setupDone || !cfg.url || inTheWay() || Date.now() - g.since < 3500 || Date.now() < (g.wait || 0)) return;
  if (!fgState || !fgState.fullscreen || games.exeName(fgState.exe) !== g.exe) return;
  const what = games.decide(cfg, { fullscreen: true, exe: g.exe });
  if (what === 'nothing') { g.settled = true; return; }
  lookingAt = g;
  try {
    let list = null; try { list = await listGames(); } catch (e) {}
    if (!list) { g.wait = Date.now() + 8000; if (++g.tries >= 15) g.settled = true; return; } // the dashboard may still be starting
    if (nowGame !== g || inTheWay() || !fgState.fullscreen || games.exeName(fgState.exe) !== g.exe) return;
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
function gamesChanged() { toSettings('games', { gameLinks: cfg.gameLinks, gameNever: cfg.gameNever, gameAllowed: cfg.gameAllowed }); }
function openGuide(exe, game, why, title = '') {
  if (why === 'picked') games.link(cfg, exe, game, { title }); else Object.assign(cfg.gameLinks[exe], { item: game.id, title: game.title });
  cfg.gameNever = cfg.gameNever.filter(x => x !== exe); saveCfg(); gamesChanged();
  if (nowGame && nowGame.exe === exe) nowGame.opened = game.id;
  const address = `${new URL(cfg.url).origin}/walkthrough/${game.id}`;
  if (guideKey(site.webContents.getURL()).split('#')[0] !== address) site.webContents.loadURL(address).catch(() => {});
  if (why === 'picked' || cfg.gameOpen) showOverlay();
  else if (cfg.toastEnabled) { toastQueue.push({ uid: ++toastUid, note: 'Walkthrough ready', id: 'game', title: game.title, desc: cfg.keyHotkey ? `Press ${cfg.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ')} to open it.` : '', game: '', points: null, quote: '', born: Date.now() }); toastTick(); }
  updateBadgeVisibility();
}
// What the card and the picker say: the likeliest, and what this program is linked to already.
const askInfo = (exe, list, guess, title) => ({ exe, vague: !games.meaning(exe, title).key, games: list, guess: guess || null, linked: games.linked(cfg, exe).map(l => l.item), several: games.shared(cfg, exe) });
function showAsk() {
  const d = screen.getPrimaryDisplay().workArea, more = nowGame ? games.linked(cfg, nowGame.exe).filter(l => !nowGame.guess || l.item !== nowGame.guess.id).slice(0, 3).length : 0, high = ASK_H + (more ? 12 + more * ASK_ROW : 0);
  askWin = new BrowserWindow({
    x: d.x + d.width - ASK_W - 14, y: d.y + 14, width: ASK_W, height: high, frame: false, transparent: true, resizable: false, movable: false,
    alwaysOnTop: true, skipTaskbar: true, focusable: false, hasShadow: false, show: false, fullscreenable: false,
    webPreferences: { preload: path.join(__dirname, 'preload-ui.js'), contextIsolation: true, sandbox: true }
  });
  const own = askWin, id = own.webContents.id; uiSenders.add(id);
  own.setAlwaysOnTop(true, 'screen-saver', 2); own.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  own.loadFile(path.join(__dirname, 'ui', 'ask.html'));
  own.once('ready-to-show', () => { if (!own.isDestroyed()) own.showInactive(); });
  own.on('closed', () => { uiSenders.delete(id); if (askWin === own) askWin = null; });
  clearTimeout(askTimer); askTimer = setTimeout(() => answered(true), 60000); // no answer: it asks again the next time the program starts
}
function closeAsk() { clearTimeout(askTimer); const w = askWin; askWin = null; if (w && !w.isDestroyed()) w.destroy(); }
function answered(later) { if (nowGame) { nowGame.settled = true; nowGame.handled = nowGame.key; nowGame.later = !!later; } closeAsk(); }
let picking = null; // { exe, settings, add }: which program the picker is about
async function pickGame(exe, add) {
  const forSettings = !!exe, about = exe || (nowGame && nowGame.exe); if (!about) return;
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
  own.once('ready-to-show', () => { if (!own.isDestroyed()) { own.show(); own.focus(); } });
  own.on('closed', () => { uiSenders.delete(id); if (pickWin === own) { pickWin = null; picking = null; } });
}
function closePick(back) {
  const w = pickWin, was = picking; pickWin = null; picking = null;
  if (!w || w.isDestroyed()) return;
  if (back && was && !was.settings) lastFocusReturn = returnFocusToGame(); // the game first, then the window goes
  w.destroy();
}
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
    { label: 'Show G badge', type: 'checkbox', checked: cfg.badgeVisible, click: m => setBadgeVisible(m.checked) },
    { label: 'Reset badge position', enabled: !!cfg.badgePos, click: resetBadgePosition },
    { label: 'Clear badge (forget current game)', click: clearBadge },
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
handle('toast-hover', (kind, on) => { const w = kind === 'friend' ? friendWin : toastWin; if (w && !w.isDestroyed()) w.setIgnoreMouseEvents(!on, { forward: true }); });
handle('toast-dismiss', (kind, uid) => dismissPopups(kind, uid));
handle('close-settings', () => closeSettings());
handle('settings', () => openSettings());
handle('setup', () => openSetup());
handle('setup-later', () => { setupLater = true; closeCard(); });
handle('setup-done', how => finishSetup(how));
handle('signed-in', () => letIn());
handle('game-now', () => picking || (nowGame ? askInfo(nowGame.exe, nowGame.games || [], nowGame.guess, nowGame.title) : null));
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
handle('get-config', () => ({ cfg: { ...cfg, last: undefined }, fgAvailable: !!(fgCtl && fgCtl.available), fgError: fgCtl && fgCtl.error, padStatus, hotkeyErrors, defaults: DEFAULTS, padLabels: pad.LABELS, platform: process.platform }));
handle('set-config', patch => setConfigImpl(patch));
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
  if ('badgePadCombo' in p) p.badgePadCombo = (p.badgePadCombo || []).filter(b => pad.BUTTONS[b]);
  if ('badgeAutoHide' in p && !['always', 'fullscreen', 'games'].includes(p.badgeAutoHide)) delete p.badgeAutoHide;
  if ('gameList' in p) p.gameList = [...new Set((Array.isArray(p.gameList) ? p.gameList : String(p.gameList).split(/[\n,;]+/))
    .map(x => String(x).trim().toLowerCase().split(/[\\/]/).pop()).filter(Boolean).map(x => x.endsWith('.exe') ? x : x + '.exe'))].slice(0, 100);
  delete p.seenApps; delete p.names; delete p.gameLinks; delete p.gameNever; delete p.gameAllowed; // those have their own buttons
  for (const k of ['gameAsk', 'gameOpen']) if (k in p) p[k] = !!p[k];
  if (p.gameAsk === false) closeAsk();
  if ('freezeExclude' in p) p.freezeExclude = [...new Set((Array.isArray(p.freezeExclude) ? p.freezeExclude : String(p.freezeExclude).split(/[\n,;]+/))
    .map(x => String(x).trim().toLowerCase().split(/[\\/]/).pop()).filter(Boolean).map(x => x.endsWith('.exe') ? x : x + '.exe'))].slice(0, 100);
  if ('freezeGame' in p) { p.freezeGame = !!p.freezeGame; if (!p.freezeGame) unfreezeGame('turned off'); }
  if ('gameName' in p) { renameCurrent(p.gameName); delete p.gameName; }
  if ('badgeCorner' in p && !['top-left', 'top-right', 'bottom-left', 'bottom-right'].includes(p.badgeCorner)) delete p.badgeCorner;
  if ('toastCorner' in p && !TOAST_CORNERS.includes(p.toastCorner)) delete p.toastCorner;
  if ('toastSeconds' in p) { const n = Math.round(+p.toastSeconds); if (Number.isFinite(n)) p.toastSeconds = Math.min(60, Math.max(3, n)); else delete p.toastSeconds; }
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
  if ('freezeExclude' in p && frozen && cfg.freezeExclude.includes(frozen.exe)) unfreezeGame('excluded');
  if ('badgeAutoHide' in p || 'gameList' in p) { override = null; updateBadgeVisibility(); }
  if ('badgeCorner' in p) { cfg.badgePos = null; placeBadge(); } // picking a corner replaces a dragged position
  if ('toastCorner' in p || 'badgeCorner' in p || 'friendCorner' in p) { placeToasts(); if (toastLive.length) sendToasts(); if (friendLive.length) sendFriendToasts(); }
  if ('friendEnabled' in p && !cfg.friendEnabled) { friendLive = []; friendQueue = []; sendFriendToasts(); }
  if (friends && ('friendEnabled' in p || 'friendPollSeconds' in p || 'url' in patch)) { if ('url' in patch) { friends.forgetAvatars(); } friends.restart(); }
  if ('toastEnabled' in p && !cfg.toastEnabled) { toastLive = []; toastQueue = []; sendToasts(); }
  if ('badgeVisible' in p) setBadgeVisible(!!cfg.badgeVisible);
  if (overlay && overlay.isVisible() && ('opacity' in p)) applyOpacity(cfg.opacity);
  saveCfg(); buildTrayMenu(); pushState();
  return { ok: !errors.length, errors, cfg: { ...cfg, last: undefined } };
}
handle('record-combo', async () => { try { return { combo: await padCtl.record(10000) }; } catch (e) { return { error: e.message }; } });
handle('badge-toggle', () => toggleBadge());
handle('clear-badge', () => clearBadge());
handle('clear-cache', () => clearCache());
handle('toast-test', () => { testToast(); return true; });
handle('friend-test', () => { friendTest(); return true; });
handle('friend-check', async () => { if (friends) await friends.poll(); return friendStatus; });
handle('sound-test', kind => { for (const w of [kind === 'friend' ? friendWin : toastWin]) if (w && !w.isDestroyed()) w.webContents.send('gso:toasts', { corner: kind === 'friend' ? cfg.friendCorner : cfg.toastCorner, items: kind === 'friend' ? friendLive : toastLive, volume: cfg.soundVolume, play: kind === 'friend' ? 'friend' : 'mine' }); return true; });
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
      if (u.pathname === '/hide') { await hideOverlay(); }
      if (u.pathname === '/dismiss') dismissPopups();
      if (u.pathname === '/set') out.set = (await ipcSet(JSON.parse(q.get('patch'))));
      if (u.pathname === '/eval') out.result = await withTimeout(site.webContents.mainFrame.framesInSubtree[+q.get('frame') || 0].executeJavaScript(q.get('js')), 4000);
      if (u.pathname === '/diag') out.diag = await diagnose();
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
      if (u.pathname === '/toggle-badge') toggleBadge();
      if (u.pathname === '/blur') overlay.blur();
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
      if (u.pathname === '/displays') out.displays = screen.getAllDisplays().map(d => d.bounds);
      if (u.pathname === '/frames') out.frames = site.webContents.mainFrame.framesInSubtree.map(f => f.url);
      if (u.pathname === '/shot' && q.get('w') === 'site') { const img = await site.webContents.capturePage(); fs.writeFileSync(q.get('path'), img.toPNG()); }
      else if (u.pathname === '/shot') { const w = q.get('w') === 'badge' ? badge : q.get('w') === 'toast' ? toastWin : q.get('w') === 'friend' ? friendWin : q.get('w') === 'settings' ? settingsView : q.get('w') === 'setup' ? setupWin : q.get('w') === 'card' ? cardWin : q.get('w') === 'ask' ? askWin : q.get('w') === 'pick' ? pickWin : overlay; const img = await w.webContents.capturePage(); fs.writeFileSync(q.get('path'), img.toPNG()); }
      if (u.pathname === '/settings') openSettings();
      if (u.pathname === '/quit') { quitting = true; setTimeout(() => app.quit(), 50); }
      out.state = state(); out.setup = { done: cfg.setupDone, card: !!cardWin, open: !!(setupWin && !setupWin.isDestroyed()), showing: !!(setupWin && !setupWin.isDestroyed() && setupWin.isVisible()), access, settings: !!settingsView };
      out.games = { ask: !!askWin, pick: !!pickWin, now: nowGame && { exe: nowGame.exe, settled: nowGame.settled, guess: nowGame.guess && nowGame.guess.title, key: nowGame.key, handled: nowGame.handled }, links: cfg.gameLinks, never: cfg.gameNever, allowed: cfg.gameAllowed, page: site.webContents.getURL() };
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
  loadCfg();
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
