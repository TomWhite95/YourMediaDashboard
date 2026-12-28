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
// A controller can do all of it: D-pad or stick moves, A presses, B goes back. The presses come from the overlay itself, so they
// arrive while Windows still thinks the game is in front.
const controls = () => [...document.querySelectorAll('button,input')].filter(e => e.offsetParent && !e.disabled);
let at = null;
const mark = e => { if (at) at.classList.remove('pad'); at = e; e.classList.add('pad'); try { e.focus({ preventScroll: true }); } catch (x) {} e.scrollIntoView({ block: 'nearest' }); };
window.gso.on('padkey', k => {
  const list = controls(), now = list.includes(at) ? list.indexOf(at) : list.indexOf(document.activeElement);
  if (k === 'a') { const e = list[now]; if (e && e.tagName === 'BUTTON') e.click(); return; }
  const page = k === 'pagedown' || k === 'pageup' ? 8 : 1, dir = k === 'down' || k === 'right' || k === 'pagedown' ? 1 : -1;
  if (list.length) mark(page > 1 ? list[Math.min(list.length - 1, Math.max(0, now + dir * page))] : list[(now + dir + list.length) % list.length]);
});
addEventListener('pointerdown', () => { if (at) { at.classList.remove('pad'); at = null; } }, true);
