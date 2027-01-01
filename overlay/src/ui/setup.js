'use strict';
const $ = id => document.getElementById(id);
const call = (name, ...a) => window.gso.invoke(name, ...a);
const pretty = a => a ? a.replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ') : '';
let C = {}, P = { rows: [] }, labels = {}, step = 0, tried = false;
const H = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const combo = c => (c || []).map(b => labels[b] || b).join(' + ');
const say = (text, how) => { const e = $('say'); if (e) { e.textContent = text; e.className = 'say ' + (how || ''); } };
const set = async patch => { C = (await call('set-config', patch)).cfg; };

const BAR = { dock: { badgeVisible: true, badgeAutoHide: 'fullscreen', badgeDock: true }, stay: { badgeVisible: true, badgeAutoHide: 'fullscreen', badgeDock: false }, earned: { badgeVisible: true, badgeAutoHide: 'earned', badgeDock: false } };
const barWay = () => C.badgeAutoHide === 'earned' ? 'earned' : C.badgeDock ? 'dock' : 'stay';

const pages = [
  { title: 'Open and close it', html: () => `<p class="lede">The same press shows the overlay and hides it again.</p>
      <div class="box"><h2>Keyboard</h2><div class="big"><kbd>${pretty(C.keyHotkey) || 'Not set'}</kbd></div></div>
      ${C.padEnabled ? `<div class="box"><h2>Controller</h2><div class="big"><kbd>${combo(C.padCombo) || 'Not set'}</kbd><span>Hold for half a second</span></div></div>` : ''}
      <p class="say ${tried ? 'ok' : ''}" id="say" role="status">${tried ? '✓ That works.' : 'Try one of them now.'}</p><div class="box"><h2>Can’t see it on top of your game?</h2><p>Set the game’s display mode to <b>Borderless</b> or <b>Windowed</b>. True full screen hides every overlay.</p></div>` },
  { title: 'Pop-ups when you earn something', html: () => `<p class="lede">Tick something off in a guide, and the achievement pops up over your game.</p>
      <div class="box"><h2>Where should they appear?</h2><div class="big"><select id="where" aria-label="Where pop-ups appear">${[['top-right', 'Top right'], ['top-centre', 'Top centre'], ['top-left', 'Top left'], ['bottom-right', 'Bottom right'], ['bottom-centre', 'Bottom centre'], ['bottom-left', 'Bottom left']].map(([v, l]) => `<option value="${v}" ${C.toastCorner === v ? 'selected' : ''}>${l}</option>`).join('')}</select><button id="test">Show me one</button></div><p style="margin-top:10px">${C.dismissHotkey ? `<b>${pretty(C.dismissHotkey)}</b> clears them. ` : ''}Outside a game, there’s an × on them as well.</p></div>
      <label class="choice"><input type="checkbox" id="sound" ${C.soundMine !== false ? 'checked' : ''}><span><b>Play a short sound</b><span>A little ta-da when one of yours pops.</span></span></label>`,
    ready() { $('where').onchange = e => set(C.takeTurns && !C.badgeDock && C.toastCorner === C.badgeCorner ? { toastCorner: e.target.value, badgeCorner: e.target.value } : { toastCorner: e.target.value }); $('test').onclick = () => call('toast-test'); $('sound').onchange = e => set({ soundMine: e.target.checked }); } },
  { title: 'Your G bar', html: () => `<p class="lede">It shows your score in the guide you’re following.</p>
      ${[['dock', 'Tucked away', 'Only a thin lip at the bottom of the screen. Point at it and press the arrow to bring the bar out. It also comes out for a moment when you earn something.'], ['stay', 'On screen while I play', 'Always there during a game. It makes way for your pop-ups.'], ['earned', 'Hidden until I earn something', 'It comes after the pop-up, counts up, and leaves again.']].map(([v, l, d]) => `<label class="choice"><input type="radio" name="bar" value="${v}" ${v === barWay() ? 'checked' : ''}><span><b>${l}</b><span>${d}</span></span></label>`).join('')}
      <p style="margin-top:12px">${C.badgeHotkey ? `<b>${pretty(C.badgeHotkey)}</b> brings it out or puts it away at any time.` : ''} More choices are in Settings.</p>`,
    ready() { document.querySelectorAll('[name=bar]').forEach(r => r.onchange = e => set(BAR[e.target.value])); } },
  { title: 'Should your game pause?', html: () => { const g = P.rows.find(r => r.now), name = g ? H(g.title || g.exe) : ''; return `<p class="lede">While the overlay is open, a controller still reaches the game behind it. Pausing stops that. It’s off for every game, until you turn it on for one.</p>
      ${!g ? '' : g.never ? `<div class="box"><h2>${name}</h2><p>It has anti-cheat, so it’s never paused.</p></div>` : `<label class="choice"><input type="radio" name="freeze" value="" ${g.on ? '' : 'checked'}><span><b>Leave ${name} running</b><span>The safe choice.</span></span></label>
      <label class="choice"><input type="radio" name="freeze" value="1" ${g.on ? 'checked' : ''}><span><b>Pause ${name} while the overlay is open</b><span>Only this game, and only if it’s single-player. An online game can disconnect you, or worse.</span></span></label>`}
      <p style="margin-top:12px">For your other games: <b>Settings → Pause a game while the overlay is open</b>.</p>`; },
    ready() { document.querySelectorAll('[name=freeze]').forEach(r => r.onchange = async e => { const g = P.rows.find(x => x.now); if (g) P = await call('pause-game', g.exe, !!e.target.value); }); } },
  { title: 'Pick a guide, and play', html: () => `<p class="lede">That’s everything. From now on it stays out of your way until you call it.</p>
      <div class="box"><ol><li>Open the overlay with <b>${pretty(C.keyHotkey) || combo(C.padCombo)}</b>.</li><li>Start a game, and it asks which walkthrough goes with it. Or choose your game and press <b>Open walkthrough</b>. No guide yet? <b>Guides</b> is in the menu.</li><li>The <b>G bar</b> shows its score while you play.</li></ol></div>
      <div class="box"><h2>Changed your mind about something?</h2><p>Press <b>Settings</b> at the top of the overlay. To turn the overlay off completely, use Settings in your dashboard.</p></div><p class="say bad" id="say" role="status"></p>`,
    ready() { call('signed-in').then(a => { if (step === pages.length - 1) say({ offline: 'Your dashboard isn’t answering. Open it from the Start menu, then come back.', new: 'Your dashboard needs a password first. Press “Open my dashboard” to choose one.', no: 'The overlay couldn’t open your dashboard by itself. Restart Your Media Dashboard from the Start menu.', nosite: 'The overlay doesn’t know your dashboard’s address. Add it in Settings.' }[a] || '', a === 'yes' ? '' : 'bad'); }); $('next').textContent = 'Open my dashboard'; $('back').textContent = 'Just let me play'; } }
];
function show() {
  const p = pages[step], last = step === pages.length - 1;
  $('dots').innerHTML = pages.map((_, i) => `<i class="${i <= step ? 'on' : ''}"></i>`).join('');
  $('page').innerHTML = `<h1 tabindex="-1">${p.title}</h1>${p.html()}`;
  $('back').textContent = 'Back'; $('back').hidden = !step; $('next').textContent = 'Next'; $('next').className = 'main'; $('skip').hidden = last;
  if (p.ready) p.ready();
  $('next').focus();
}
$('next').onclick = () => { if (step === pages.length - 1) call('setup-done', 'open'); else { step++; show(); } };
$('back').onclick = () => { if (step === pages.length - 1) call('setup-done'); else { step--; show(); } };
$('skip').onclick = () => call('setup-done');
// The show/hide shortcut was pressed.
window.gso.on('pressed', () => { if (step === 0) { tried = true; say('✓ That works.', 'ok'); } });

// A controller can do all of it: D-pad or stick moves, A presses, B goes back.
let held = {}, wait = 0;
const controls = () => [...document.querySelectorAll('button,select,input')].filter(e => e.offsetParent && !e.disabled);
setInterval(() => {
  if (!document.hasFocus()) { held = { a: true, b: true }; return; }
  const g = [...(navigator.getGamepads ? navigator.getGamepads() : [])].find(Boolean); if (!g) return;
  const b = i => !!(g.buttons[i] && g.buttons[i].pressed), ax = i => g.axes[i] || 0, now = Date.now();
  const move = b(13) || b(15) || ax(1) > .6 || ax(0) > .6 ? 1 : b(12) || b(14) || ax(1) < -.6 || ax(0) < -.6 ? -1 : 0;
  if (move && now > wait) { const list = controls(), at = list.indexOf(document.activeElement); list[(at + move + list.length) % list.length].focus(); wait = now + 260; } else if (!move) wait = 0;
  if (b(0) && !held.a) { const e = document.activeElement; if (e && e !== document.body) e.click(); }
  if (b(1) && !held.b && step && step < pages.length - 1) $('back').click();
  held = { a: b(0), b: b(1) };
}, 60);
Promise.all([call('get-config'), call('pause-list')]).then(([d, p]) => { C = d.cfg; P = p; labels = d.padLabels || {}; show(); });
