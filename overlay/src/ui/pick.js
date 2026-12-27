'use strict';
const $ = id => document.getElementById(id), call = (...a) => window.gso.invoke(...a);
let G = { games: [] };
function draw() {
  const here = g => (G.linked || []).includes(g.id), q = $('find').value.trim().toLowerCase(), first = G.guess && G.guess.id;
  const rows = G.games.filter(g => g.title.toLowerCase().includes(q)).sort((a, b) => (b.id === first) - (a.id === first) || here(b) - here(a));
  $('list').replaceChildren(...rows.map(g => {
    const li = document.createElement('li'), b = document.createElement('button'), s = document.createElement('span');
    b.type = 'button'; b.append(g.title); s.textContent = here(g) ? G.several ? 'Linked to this program' : 'Linked now' : g.id === first ? 'Probably this one' : g.playing ? 'In-Progress' : ''; b.append(s); b.onclick = () => call('game-link', g.id); li.append(b); return li;
  }));
  if (!rows.length) { const li = document.createElement('li'), p = document.createElement('p'); p.textContent = G.games.length ? 'No walkthrough by that name.' : 'You have no walkthroughs yet. Get one under Guides in your dashboard.'; li.append(p); $('list').append(li); }
}
$('find').oninput = draw;
$('open').onclick = () => call('game-later', 'open');
$('never').onclick = () => call('game-never');
$('close').onclick = () => call('game-later');
document.addEventListener('keydown', e => { if (e.key === 'Escape') call('game-later'); });
call('game-now').then(g => {
  if (!g) return; G = g; $('for').textContent = g.add ? `Pick another walkthrough for ${g.exe}. From then on, the window title says which one opens.` : g.several ? `Pick the walkthrough for this game in ${g.exe}. ${g.vague ? 'The window doesn’t say which game it is, so you’re asked each time.' : 'It’s remembered with the window title.'}` : `Pick the walkthrough for ${g.exe}. It opens by itself from then on.`;
  if (g.settings) { $('open').hidden = true; $('close').textContent = 'Cancel'; }
  draw(); const b = $('list').querySelector('button'); (b || $('find')).focus();
});
// A controller can do all of it: D-pad or stick moves, A presses, B goes back.
let held = { a: true, b: true }, wait = 0;
const controls = () => [...document.querySelectorAll('button,input')].filter(e => e.offsetParent && !e.disabled);
setInterval(() => {
  if (!document.hasFocus()) { held = { a: true, b: true }; return; }
  const g = [...(navigator.getGamepads ? navigator.getGamepads() : [])].find(Boolean); if (!g) return;
  const b = i => !!(g.buttons[i] && g.buttons[i].pressed), ax = i => g.axes[i] || 0, now = Date.now();
  const move = b(13) || b(15) || ax(1) > .6 || ax(0) > .6 ? 1 : b(12) || b(14) || ax(1) < -.6 || ax(0) < -.6 ? -1 : 0;
  if (move && now > wait) { const list = controls(), at = list.indexOf(document.activeElement), e = list[(at + move + list.length) % list.length]; e.focus(); e.scrollIntoView({ block: 'nearest' }); wait = now + 200; } else if (!move) wait = 0;
  if (b(0) && !held.a) { const e = document.activeElement; if (e && e.tagName === 'BUTTON') e.click(); }
  if (b(1) && !held.b) call('game-later');
  held = { a: b(0), b: b(1) };
}, 60);
