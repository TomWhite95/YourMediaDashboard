'use strict';
const howLong = n => n > 10 ? `at least ${n} seconds` : 'as long as it takes to read';
const $ = id => document.getElementById(id);
let C, LABELS = {}, W = { game: null, own: {}, now: {}, rows: [] };
const comboText = c => (c && c.length) ? c.map(b => LABELS[b] || b).join(' + ') : 'Not set';
const pretty = a => a ? a.replace(/Control/g, 'Ctrl').replace(/Super/g, 'Win') : '';
async function save(patch, msgEl) {
  const r = await window.gso.invoke('set-config', patch);
  C = r.cfg; W = r.places || W; layout(r.newLayout); showPlaces();
  if (msgEl) { msgEl.className = 'msg ' + (r.ok ? 'ok' : 'err'); msgEl.textContent = r.ok ? 'Saved.' : r.errors.join(' '); }
  return r;
}
function fill(d) {
  C = d.cfg; W = d.places; LABELS = d.padLabels; layout(d.newLayout); showPlaces();
  $('url').value = C.url || '';
  $('badgeVisible').checked = C.badgeVisible;
  const v = Math.round((1 - C.opacity) * 100); $('opacity').value = v; $('opv').textContent = v + '%';
  $('solidOnHover').checked = C.solidOnHover;
  $('returnFocus').checked = C.returnFocus !== false;
  $('toastEnabled').checked = C.toastEnabled !== false; $('toastHold').checked = C.toastHold !== false;
  $('toastSeconds').value = Math.max(10, C.toastSeconds || 10); $('toastSecondsVal').textContent = howLong(C.toastSeconds);
  $('friendEnabled').checked = C.friendEnabled !== false; $('friendInGame').checked = C.friendInGame !== false;
  $('friendSeconds').value = C.friendSeconds || 8; $('friendSecondsVal').textContent = C.friendSeconds || 8;
  $('edge').value = $('edgeVal').textContent = C.edge < 0 ? 14 : C.edge;
  const clear = Math.round((C.friendClear || 0) * 100); $('friendClear').value = clear; $('friendClearVal').textContent = clear;
  $('soundMine').checked = C.soundMine !== false; $('soundFriend').checked = C.soundFriend !== false;
  const vol = Math.round((C.soundVolume == null ? 0.6 : C.soundVolume) * 100); $('soundVolume').value = vol; $('soundVolumeVal').textContent = vol;
  renderGames(); $('gameAsk').checked = C.gameAsk !== false; $('gameOpen').checked = !!C.gameOpen;
  $('keyHotkey').value = pretty(C.keyHotkey); $('keyHotkey').dataset.acc = C.keyHotkey || '';
  $('dismissHotkey').value = pretty(C.dismissHotkey); $('dismissHotkey').dataset.acc = C.dismissHotkey || '';
  $('badgeHotkey').value = pretty(C.badgeHotkey); $('badgeHotkey').dataset.acc = C.badgeHotkey || '';
  $('borderlessHotkey').value = pretty(C.borderlessHotkey); $('borderlessHotkey').dataset.acc = C.borderlessHotkey || ''; $('combo4').textContent = comboText(C.borderlessPadCombo); fillBorder();
  $('combo2').textContent = comboText(C.badgePadCombo); $('combo3').textContent = comboText(C.dismissPadCombo);
  $('badgeAutoHide').value = C.badgeAutoHide; $('gameList').value = (C.gameList || []).join('\n');
  $('gamesBox').style.display = C.badgeAutoHide === 'games' ? '' : 'none';
  renderSeen();
  if (!d.fgAvailable) $('fgHint').textContent = (d.fgError || 'Game detection is unavailable here') + ' The badge stays visible; use its hotkey to hide it.';
  $('padEnabled').checked = C.padEnabled;
  $('padNav').checked = C.padNav !== false;
  $('combo').textContent = comboText(C.padCombo);
  $('padHoldMs').value = String(C.padHoldMs);
  if (![...$('padHoldMs').options].some(o => o.value === String(C.padHoldMs))) { const o = new Option((C.padHoldMs / 1000) + ' s', C.padHoldMs); $('padHoldMs').add(o); $('padHoldMs').value = String(C.padHoldMs); }
  $('startWithWindows').checked = !!C.startWithWindows;
  $('sww').style.display = d.platform === 'win32' ? '' : 'none';
  if (d.hotkeyErrors && d.hotkeyErrors.length) { $('keyMsg').className = 'msg err'; $('keyMsg').textContent = d.hotkeyErrors.join(' '); }
  padStatus(d.padStatus);
}
function padStatus(s) {
  const el = $('padStatus');
  if (!s || !s.available) { el.textContent = (s && s.error) || 'Controller support is unavailable.'; $('record').disabled = $('record2').disabled = $('record3').disabled = $('record4').disabled = true; return; }
  $('record').disabled = $('record2').disabled = $('record3').disabled = $('record4').disabled = false;
  el.textContent = s.connected.length ? `Controller${s.connected.length > 1 ? 's' : ''} connected: ${s.connected.map(n => 'slot ' + n).join(', ')}.` :
    'No controller detected yet. Xbox and most PC controllers work; PlayStation controllers need Steam Input or DS4Windows.';
}
$('saveUrl').onclick = () => save({ url: $('url').value }, $('urlMsg'));
$('url').addEventListener('keydown', e => { if (e.key === 'Enter') $('saveUrl').click(); });
$('badgeVisible').onchange = e => save({ badgeVisible: e.target.checked });
// ---- where things go: in every game, or only in the one you're playing. The choice sits above each position.
function showPlaces() {
  $('badgeCorner').value = W.now.badgePos ? 'custom' : W.now.badgeCorner; $('badgeReset').disabled = !W.now.badgePos;
  $('toastCorner').value = W.now.toastCorner; $('friendCorner').value = W.now.friendCorner;
  for (const box of document.querySelectorAll('.for')) { const mine = !!W.own[box.dataset.for]; box.hidden = !W.game;
    for (const b of box.children) { b.setAttribute('aria-pressed', String((b.dataset.own === '1') === mine)); if (b.dataset.own === '1') b.textContent = 'Only in ' + (W.game ? W.game.title : ''); } }
  $('placeList').replaceChildren(...(W.rows.length ? W.rows.map(g => { const row = document.createElement('div'), t = document.createElement('div'), n = document.createElement('b'), s = document.createElement('span'), b = document.createElement('button'); row.className = 'prog';
    n.textContent = g.title; s.textContent = (g.now ? 'You’re in it now · ' : '') + g.says; t.append(n, s); b.type = 'button'; b.textContent = 'Back to usual'; b.setAttribute('aria-label', 'Back to usual: ' + g.title); b.onclick = async () => { placesAre(await window.gso.invoke('place-forget', g.id)); $('h-places').scrollIntoView({ block: 'nearest' }); }; row.append(t, b); return row; })
    : [Object.assign(document.createElement('p'), { className: 'hint', textContent: 'None yet. Every game uses the places above.' })]));
}
let wasNew = false;
function placesAre(d) { if (d) { W = d; if (C) { layout(wasNew); showPlaces(); } } }
window.gso.on('places', placesAre);
for (const box of document.querySelectorAll('.for')) for (const b of box.children) b.onclick = async () => { if (b.getAttribute('aria-pressed') !== 'true') placesAre(await window.gso.invoke('place-own', box.dataset.for, b.dataset.own === '1')); };
// Changes this game's own place when it has one, and everybody's otherwise.
const put = async (what, own, all) => W.own[what] ? placesAre(await window.gso.invoke('place-set', what, own)) : save(all);
$('badgeCorner').onchange = e => put('bar', { corner: e.target.value }, { badgeCorner: e.target.value });
$('badgeReset').onclick = () => window.gso.invoke('badge-reset');
window.gso.on('state', s => { friendText(s.friend); showName(s); });
$('opacity').addEventListener('input', e => { $('opv').textContent = e.target.value + '%'; save({ opacity: 1 - e.target.value / 100 }); });
$('solidOnHover').onchange = e => save({ solidOnHover: e.target.checked });
$('returnFocus').onchange = e => save({ returnFocus: e.target.checked });
$('toastEnabled').onchange = e => save({ toastEnabled: e.target.checked });
$('toastHold').onchange = e => save({ toastHold: e.target.checked });
$('toastCorner').onchange = e => put('toastCorner', e.target.value, { toastCorner: e.target.value });
$('toastSeconds').oninput = e => { $('toastSecondsVal').textContent = howLong(+e.target.value); };
$('toastSeconds').onchange = e => save({ toastSeconds: +e.target.value });
$('done').onclick = () => window.gso.invoke('close-settings');
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !e.target.closest('input.key')) window.gso.invoke('close-settings'); });
$('setupAgain').onclick = () => window.gso.invoke('setup');
$('toastTest').onclick = () => window.gso.invoke('toast-test');
$('friendEnabled').onchange = e => save({ friendEnabled: e.target.checked });
$('friendInGame').onchange = e => save({ friendInGame: e.target.checked });
$('friendCorner').onchange = e => put('friendCorner', e.target.value, { friendCorner: e.target.value });
$('friendSeconds').oninput = e => { $('friendSecondsVal').textContent = e.target.value; };
$('friendSeconds').onchange = e => save({ friendSeconds: +e.target.value });
$('edge').oninput = e => { $('edgeVal').textContent = e.target.value; };
$('edge').onchange = e => save({ edge: +e.target.value });
$('friendClear').oninput = e => { $('friendClearVal').textContent = e.target.value; };
$('friendClear').onchange = e => save({ friendClear: e.target.value / 100 });
$('badgeDock').onchange = e => put('bar', { dock: e.target.checked }, { badgeDock: e.target.checked });
$('barComes').onchange = e => save({ barComes: e.target.checked });
$('siteColours').onchange = e => save({ ownColours: !e.target.checked });
$('toastMany').onchange = e => save({ toastMany: e.target.checked });
$('barSeconds').oninput = e => { $('barSecondsVal').textContent = e.target.value; };
$('barSeconds').onchange = e => save({ barSeconds: +e.target.value });
$('takeTurns').onchange = e => save({ takeTurns: e.target.checked });
// The new layout, and what the words say about the way it works now.
function layout(isNew) {
  wasNew = isNew;
  $('layoutBox').hidden = isNew && !C.layoutBefore; $('layoutNew').hidden = !!isNew; $('layoutOld').hidden = !C.layoutBefore;
  const only = C.badgeAutoHide === 'earned', dock = !!W.now.badgeDock && !only && !W.now.badgePos && String(W.now.badgeCorner).startsWith('bottom'), turns = only || dock || C.takeTurns;
  $('badgeDock').checked = dock; $('barComes').checked = C.barComes; $('siteColours').checked = !C.ownColours; $('barComes').disabled = !dock; $('toastMany').checked = C.toastMany; $('barSeconds').value = $('barSecondsVal').textContent = C.barSeconds; $('badgeAutoHide').value = C.badgeAutoHide;
  $('takeTurns').checked = turns; $('takeTurns').disabled = only || dock;
  $('turnsHint').textContent = turns ? 'The bar makes way for the pop-up, then shows your old score and counts up. In a spot of its own, it stays where it is.' : 'Off: pop-ups sit next to the bar.';
  $('manyHint').textContent = C.toastMany ? 'Any more wait their turn.' : 'They come one at a time.';
  $('fgHint').textContent = only ? 'It comes after your pop-ups. The G bar shortcut shows or hides it at any time.' : dock ? 'It also shows whenever the overlay is open.' : 'It also shows whenever the overlay is open. The G bar shortcut shows or hides it at any time, even outside a game.';
}
const useLayout = on => async () => { await window.gso.invoke('new-layout', on); fill(await window.gso.invoke('get-config')); $('layoutMsg').className = 'msg ok'; $('layoutMsg').textContent = on ? 'Done. Press “Show a test pop-up” to see it.' : 'Done. It’s as you had it.'; };
$('layoutNew').onclick = useLayout(true); $('layoutOld').onclick = useLayout(false);
$('friendTest').onclick = () => window.gso.invoke('friend-test');
$('friendCheck').onclick = async () => { $('friendStatus').textContent = 'Checking…'; friendText(await window.gso.invoke('friend-check')); };
$('soundMine').onchange = e => save({ soundMine: e.target.checked });
$('soundFriend').onchange = e => save({ soundFriend: e.target.checked });
$('soundVolume').oninput = e => { $('soundVolumeVal').textContent = e.target.value; };
$('soundVolume').onchange = e => save({ soundVolume: +e.target.value / 100 });
$('playMine').onclick = () => window.gso.invoke('sound-test', 'mine');
$('playFriend').onclick = () => window.gso.invoke('sound-test', 'friend');
function friendText(f) { if (f) $('friendStatus').textContent = f.state === 'off' ? 'Off.' : f.text; }
// Each game has its own switch for pausing.
function renderPausing(p) {
  $('pauseNote').hidden = !p.note;
  $('pauseList').replaceChildren(...(p.rows.length ? p.rows.map((g, n) => { const row = document.createElement('div'), t = document.createElement('div'), name = document.createElement(g.never ? 'b' : 'label'), s = document.createElement('span'); row.className = 'prog';
    name.textContent = g.title || g.exe; s.textContent = [g.now ? 'You’re in it now' : '', g.title ? g.exe : '', g.never ? 'Has anti-cheat, so it’s never paused' : ''].filter(Boolean).join(' · '); t.append(name, s); row.append(t);
    if (!g.never) { const c = document.createElement('input'); c.type = 'checkbox'; c.id = 'pause' + n; c.checked = g.on; name.htmlFor = c.id; c.onchange = async () => { const id = c.id, focus = document.activeElement === c; renderPausing(await window.gso.invoke('pause-game', g.exe, c.checked)); if (focus && $(id)) $(id).focus(); }; row.append(c); }
    return row; }) : [Object.assign(document.createElement('p'), { className: 'hint', textContent: 'Your games show up here once you’ve played them with Your Overlay running.' })]));
}
$('pauseSeen').onclick = async () => renderPausing(await window.gso.invoke('pause-seen'));
window.gso.on('pausing', renderPausing); window.gso.invoke('pause-list').then(renderPausing).catch(() => {});
// Which walkthrough goes with which program.
function renderGames() {
  const line = (exe, title, buttons) => { const d = document.createElement('div'), t = document.createElement('div'); d.className = 'prog';
    if (title) { const b = document.createElement('b'); b.textContent = title; t.append(b); }
    const s = document.createElement('span'); s.textContent = exe; t.append(s); d.append(t);
    for (const [text, act] of buttons) { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.setAttribute('aria-label', `${text}: ${title || exe}`); b.onclick = () => act === 'game-more' ? window.gso.invoke('game-pick', exe, true) : window.gso.invoke(act, exe); d.append(b); } return d; };
  const none = text => { const p = document.createElement('p'); p.className = 'hint'; p.textContent = text; return p; };
  const links = Object.entries(C.gameLinks || {}).sort((a, b) => a[1].title.localeCompare(b[1].title)), never = [...(C.gameNever || [])].sort();
  const several = (exe, l) => { const box = document.createElement('div'), head = document.createElement('div'), foot = document.createElement('div'), how = document.createElement('select'), more = document.createElement('button'); box.className = 'multi';
    head.className = 'multi-name'; head.textContent = exe; foot.className = 'row'; how.setAttribute('aria-label', `How to choose in ${exe}`);
    for (const [v, text] of [['', 'Choose by window title'], ['ask', 'Ask every time'], ['same', 'Always the last one used']]) { const o = document.createElement('option'); o.value = v; o.textContent = text; how.append(o); }
    how.value = l.how || ''; how.onchange = () => window.gso.invoke('game-how', exe, how.value); more.type = 'button'; more.textContent = 'Add a walkthrough'; more.setAttribute('aria-label', `Add a walkthrough: ${exe}`); more.onclick = () => window.gso.invoke('game-pick', exe, true); foot.append(how, more);
    box.append(head, ...l.games.map(g => { const d = document.createElement('div'), t = document.createElement('div'), b = document.createElement('button'); d.className = 'prog'; const n = document.createElement('b'); n.textContent = g.title; t.append(n); b.type = 'button'; b.textContent = 'Forget'; b.setAttribute('aria-label', `Forget: ${g.title}`); b.onclick = () => window.gso.invoke('game-forget', exe, g.item); d.append(t, b); return d; }), foot); return box; };
  $('gameLinks').replaceChildren(...(links.length ? links.map(([exe, g]) => g.games ? several(exe, g) : line(exe, g.title, [['Change', 'game-pick'], ['Add another', 'game-more'], ['Forget', 'game-forget']])) : [none('None yet. Start a game in Borderless mode, and it asks.')]));
  $('gameNever').replaceChildren(...(never.length ? never.map(exe => line(exe, '', [['Ask again', 'game-forget']])) : [none('None.')]));
  const allowed = [...(C.gameAllowed || [])].sort();
  $('gameAllowed').replaceChildren(...allowed.map(exe => { const row = document.createElement('div'); row.className = 'prog'; const t = document.createElement('div'), b = document.createElement('button'); t.textContent = exe + ': treated as a game'; b.type = 'button'; b.textContent = 'Leave it alone again'; b.onclick = () => window.gso.invoke('game-allow', exe, false); row.append(t, b); return row; }));
  $('allowPick').replaceChildren(...[['Browsers', alone.browsers], ['Video and music', alone.video]].map(([name, list]) => { const g = document.createElement('optgroup'); g.label = name; for (const exe of list) if (!allowed.includes(exe)) { const o = document.createElement('option'); o.textContent = exe; g.append(o); } return g; }));
}
let alone = { browsers: [], video: [] }; window.gso.invoke('left-alone').then(a => { alone = a; renderGames(); }).catch(() => {});
$('allowAdd').onclick = () => { if ($('allowPick').value) window.gso.invoke('game-allow', $('allowPick').value, true); };
window.gso.on('games', g => { C = { ...C, ...g }; renderGames(); });
$('gameAsk').onchange = e => save({ gameAsk: e.target.checked });
$('gameOpen').onchange = e => save({ gameOpen: e.target.checked });
// Game name for the guide that's on the badge now.
let curLast = null, curManual = false;
function showName(s) {
  curLast = s.last; curManual = !!s.nameManual;
  if (document.activeElement !== $('gameName')) $('gameName').value = curLast && curManual ? curLast.title : '';
  $('gameName').placeholder = curLast ? (curManual ? 'Picked automatically' : curLast.title) : 'Open a guide first';
  $('gameFor').textContent = !curLast ? '(open a guide first)' : curManual ? '(you set this)' : '(automatic; type to change)';
  $('gameName').disabled = $('gameNameSave').disabled = !curLast; $('gameNameAuto').disabled = !curLast || !curManual;
}
$('gameNameSave').onclick = async () => { const r = await save({ gameName: $('gameName').value }); $('nameMsg').className = 'msg ok'; $('nameMsg').textContent = $('gameName').value.trim() ? 'Saved. The badge will always show this name for this guide.' : 'Back to automatic.'; };
$('gameName').addEventListener('keydown', e => { if (e.key === 'Enter') $('gameNameSave').click(); });
$('gameNameAuto').onclick = async () => { $('gameName').value = ''; await save({ gameName: '' }); $('nameMsg').className = 'msg ok'; $('nameMsg').textContent = 'Back to automatic.'; };
window.gso.invoke('state').then(s => { friendText(s.friend); showName(s); }).catch(() => {});
$('padEnabled').onchange = e => save({ padEnabled: e.target.checked }, $('padMsg'));
$('padNav').onchange = e => save({ padNav: e.target.checked }, $('padMsg'));
$('padHoldMs').onchange = e => save({ padHoldMs: +e.target.value }, $('padMsg'));
$('startWithWindows').onchange = e => save({ startWithWindows: e.target.checked });

// Shortcut capture -> Electron accelerator
const KEYMAP = { ' ': 'Space', ArrowUp: 'Up', ArrowDown: 'Down', ArrowLeft: 'Left', ArrowRight: 'Right', Escape: 'Esc', '+': 'Plus' };
function renderSeen() {
  const el = $('seen'); el.textContent = '';
  const list = (C.seenApps || []).filter(x => !(C.gameList || []).includes(x));
  if (!list.length) { el.textContent = 'none yet. Start a game in Borderless mode and it will appear here.'; return; }
  list.forEach(x => { const b = document.createElement('button'); b.type = 'button'; b.textContent = '+ ' + x; b.style.margin = '2px 4px 2px 0'; b.style.padding = '3px 9px';
    b.onclick = async () => { await save({ gameList: [...(C.gameList || []), x] }); $('gameList').value = C.gameList.join('\n'); renderSeen(); }; el.append(b); });
}
$('badgeAutoHide').onchange = async e => { await save({ badgeAutoHide: e.target.value }); $('gamesBox').style.display = e.target.value === 'games' ? '' : 'none'; };
$('gameList').addEventListener('change', async e => { await save({ gameList: e.target.value }); $('gameList').value = C.gameList.join('\n'); renderSeen(); });
$('clearBadge').onclick = async () => { await window.gso.invoke('clear-badge'); $('maintMsg').className = 'msg ok'; $('maintMsg').textContent = 'Badge cleared.'; };
$('clearCache').onclick = async () => { $('maintMsg').className = 'msg'; $('maintMsg').textContent = 'Clearing…'; await window.gso.invoke('clear-cache'); $('maintMsg').className = 'msg ok'; $('maintMsg').textContent = 'Cache cleared and site reloaded.'; };
const BORDER = ['borderlessOn', 'borderlessAsk', 'borderlessRemember'];
function fillBorder() {
  for (const k of BORDER) { $(k).checked = !!C[k]; $(k).disabled = k !== 'borderlessOn' && !C.borderlessOn; }
  const row = (exe, label, id = exe) => { const d = document.createElement('div'), n = document.createElement('b'), b = document.createElement('button'); d.className = 'row'; d.style.cssText = 'justify-content:space-between;margin:4px 0'; n.textContent = exe; b.type = 'button'; b.textContent = label; b.onclick = async () => { Object.assign(C, await window.gso.invoke('border-forget', id)); fillBorder(); }; d.append(n, b); return d; };
  const none = t => { const p = document.createElement('p'); p.className = 'hint'; p.style.marginTop = '0'; p.textContent = t; return p; }, mine = Object.keys(C.borderlessGames || {}), never = [...new Set([...(C.borderlessNever || []), ...(C.screenKeeps || [])])];
  const going = (C.borderlessLeaving || []).length; $('borderlessLeaving').replaceChildren(...(going ? [none('A small file from an older version is still next to a game. It’s taken out as soon as the game has closed.'), row('Game closed, and still here?', 'Take it out now', '*')] : []));
  $('borderlessGames').replaceChildren(...(mine.length ? mine.map(e => row(e, 'Stop')) : [none('None yet.')])); $('borderlessNever').replaceChildren(...(never.length ? never.map(e => row(e, 'Try again')) : [none('None.')]));
}
for (const k of BORDER) $(k).onchange = async e => { await save({ [k]: e.target.checked }); fillBorder(); };
window.gso.on('borderless', d => { Object.assign(C, d); fillBorder(); });
for (const id of ['keyHotkey', 'dismissHotkey', 'badgeHotkey', 'borderlessHotkey']) {
  const el = $(id);
  el.addEventListener('keydown', async e => {
    e.preventDefault();
    if (e.key === 'Tab') return;
    if (e.key === 'Backspace' || e.key === 'Delete') { el.value = ''; el.dataset.acc = ''; await save({ [id]: '' }, $('keyMsg')); return; }
    if (['Control', 'Shift', 'Alt', 'Meta'].includes(e.key)) return;
    const mods = [];
    if (e.ctrlKey) mods.push('Control'); if (e.altKey) mods.push('Alt'); if (e.shiftKey) mods.push('Shift'); if (e.metaKey) mods.push('Super');
    let k = KEYMAP[e.key] || (e.key.length === 1 ? e.key.toUpperCase() : e.key);
    if (/^F\d{1,2}$/.test(e.key)) k = e.key;
    if (!mods.length && !/^F\d{1,2}$/.test(k)) { $('keyMsg').className = 'msg err'; $('keyMsg').textContent = 'Use at least one of Ctrl, Alt or Shift (or an F-key) so games keep their own keys.'; return; }
    const acc = [...mods, k].join('+');
    el.value = pretty(acc); el.dataset.acc = acc;
    await save({ [id]: acc }, $('keyMsg'));
  });
}
document.querySelectorAll('[data-clear]').forEach(b => b.onclick = async () => {
  const id = b.dataset.clear; $(id).value = ''; $(id).dataset.acc = ''; await save({ [id]: '' }, $('keyMsg'));
});
for (const [btnId, labelId] of [['record', 'combo'], ['record2', 'combo2'], ['record3', 'combo3'], ['record4', 'combo4']]) {
  $(btnId).onclick = async () => {
    const target = $(btnId).dataset.target;
    const m = $('padMsg'); m.className = 'msg'; m.textContent = 'Press and hold your combo on the controller, then let go…';
    $('record').disabled = $('record2').disabled = $('record3').disabled = $('record4').disabled = true;
    const r = await window.gso.invoke('record-combo');
    $('record').disabled = $('record2').disabled = $('record3').disabled = $('record4').disabled = false;
    if (r.error) { m.className = 'msg err'; m.textContent = r.error + '. Try again.'; return; }
    const same = a => a && a.length && [...a].sort().join() === [...r.combo].sort().join();
    if (['padCombo', 'badgePadCombo', 'dismissPadCombo', 'borderlessPadCombo'].some(k => k !== target && same(C[k]))) { m.className = 'msg err'; m.textContent = 'That combo is already used for another action. Pick a different one.'; return; }
    await save({ [target]: r.combo }, m);
    $(labelId).textContent = comboText(r.combo);
    m.textContent = 'Saved: ' + comboText(r.combo) + '.';
  };
}
window.gso.on('pad', padStatus);
window.gso.invoke('get-config').then(fill);

// Score detection report
let lastReport = '';
$('diag').onclick = async () => {
  const d = await window.gso.invoke('diagnose');
  const lines = [];
  lines.push('Page: ' + (d.page || '(none)'));
  lines.push('Score source used: ' + (d.lastScan ? d.lastScan.source : 'not scanned yet') + (d.active ? `  →  ${d.active.title}: ${d.active.earned} / ${d.active.total} G` : ''));
  lines.push('Dashboard status line: ' + (d.statusLine ? `${d.statusLine.earned} / ${d.statusLine.total} G${d.statusLine.guide ? ' (' + d.statusLine.guide + ')' : ''}` : 'not found'));
  d.frames.forEach((f, i) => {
    if (!f) { lines.push(`#${i} (no access)`); return; }
    if (f.error) { lines.push(`#${i} ${f.url} — error: ${f.error}`); return; }
    lines.push(`#${i} ${f.top ? '[page]' : '[frame]'} ${f.url}`);
    lines.push(`    title: ${f.title || '—'} · origin: ${f.origin} · hooks: ${f.hooked ? 'yes' : 'no'} · own publish: ${f.own ? 'yes' : 'no'} · score: ${f.score || '—'} · via message: ${f.relay || '—'} · storage: ${f.storage}${f.storedCopy ? ' (has copy)' : ''} · publish API: ${f.api ? 'yes' : 'no'}`);
  });
  lastReport = lines.join('\n');
  const out = $('diagOut'); out.textContent = lastReport; out.style.display = 'block';
  $('diagCopy').disabled = false;
};
$('diagCopy').onclick = async () => { try { await navigator.clipboard.writeText(lastReport); $('diagCopy').textContent = 'Copied'; setTimeout(() => $('diagCopy').textContent = 'Copy report', 1500); } catch (e) {} };
