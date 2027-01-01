'use strict';
// Achievement pop-ups (yours, or your friend's in their own window). The main process decides what's on
// screen and for how long; this only draws it and plays the short sound when a new batch arrives.
const KIND = new URLSearchParams(location.search).get('kind') === 'friend' ? 'friend' : 'mine';
const stack = document.getElementById('stack');
const shown = new Map(); // uid -> element
const SOUNDS = { mine: new Audio('sounds/mine.wav'), friend: new Audio('sounds/friend.wav') };
for (const a of Object.values(SOUNDS)) a.preload = 'auto';
let lastPlayed = null;
function play(which, volume) {
  const a = SOUNDS[which]; if (!a) return;
  try { a.pause(); a.currentTime = 0; a.volume = Math.max(0, Math.min(1, volume == null ? 0.6 : volume)); lastPlayed = { which, at: Date.now() }; const p = a.play(); if (p && p.catch) p.catch(() => {}); } catch (e) {}
}
window.__lastSound = () => lastPlayed;
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
const fmt = n => (Math.round(n * 1000) / 1000).toLocaleString('en-GB');
function life(t) { const l = el('i', 'life'); l.style.animationDuration = Math.max(0.5, (t.until - Date.now()) / 1000) + 's'; return l; }
// The window lets every click through to the game, except while the mouse is on one of these.
function closer(t) {
  const b = el('button', 'x', '×'), kind = KIND; b.type = 'button'; b.title = 'Dismiss'; b.setAttribute('aria-label', 'Dismiss ' + t.title);
  b.addEventListener('mouseenter', () => window.gso.invoke('toast-hover', kind, true));
  b.addEventListener('mouseleave', () => window.gso.invoke('toast-hover', kind, false));
  b.addEventListener('click', () => window.gso.invoke('toast-dismiss', kind, t.uid));
  return b;
}
function friendCard(t) {
  const c = el('div', 't');
  let av;
  if (t.avatar) { av = el('img', 'av'); av.src = t.avatar; av.alt = ''; }
  else { av = el('div', 'av letter', String(t.who || '?').trim().charAt(0).toUpperCase() || '?'); }
  const b = el('div', 'body');
  const e = el('div', 'e'); e.append(el('em', '', t.who || 'Your friend')); e.append(' unlocked');
  const n = el('div', 'name', t.title);
  if (typeof t.points === 'number' && t.points > 0) n.append(el('span', 'pts', fmt(t.points) + 'G'));
  b.append(e, n);
  if (t.desc) b.append(el('div', 'd', t.desc));
  if (t.game) b.append(el('div', 'g', t.game));
  c.append(av, b, closer(t), life(t));
  return c;
}
// My own: one card in two steps (popcard.js). They come one after another, and each slides out from under the edge and back.
const mine = new Map(); // uid -> card
if (KIND === 'mine') { const s = document.createElement('style'); s.textContent = window.PopCard.CSS; document.head.append(s); }
function drawMine(d) {
  const top = d.corner.startsWith('top'), want = new Set(d.items.map(t => t.uid)), css = document.body.style;
  css.setProperty('--gap', d.gap + 'px'); css.setProperty('--left', d.left + 'px'); css.setProperty('--right', d.right + 'px');
  for (const [uid, card] of mine) if (!want.has(uid)) { const e = card.el; mine.delete(uid); const at = [e.offsetLeft, e.offsetTop, e.offsetWidth]; e.classList.add('leaving'); e.style.left = at[0] + 'px'; e.style.top = at[1] + 'px'; e.style.width = at[2] + 'px'; card.go(); }
  let ring = null;
  for (const t of d.items) {
    const now = { joke: t.quote || '', icon: t.icon || '', colour: t.colour || '', score: t.score || null, more: t === d.items[0] ? d.more || 0 : 0 }, old = mine.get(t.uid); if (old) { old.update(now); continue; }
    const card = window.PopCard.make({ ...now, title: t.title, desc: t.desc, points: t.points, note: t.note, sign: t.sign, game: t.game, top, still: d.still, wait: t.late || 0, close: d.clicks ? () => window.gso.invoke('toast-dismiss', KIND, t.uid) : null });
    if (card.x) { card.x.addEventListener('mouseenter', () => window.gso.invoke('toast-hover', KIND, true)); card.x.addEventListener('mouseleave', () => window.gso.invoke('toast-hover', KIND, false)); }
    card.el.style.zoom = d.fit || 1; mine.set(t.uid, card); if (top) stack.append(card.el); else stack.prepend(card.el); if (t.sound && !ring) ring = t.sound;
  }
  if (ring) play(ring, d.volume);
}
window.gso.on('toasts', d => {
  document.body.className = d.corner.replace('top-', 'top ').replace('bottom-', 'bottom ') + ' ' + KIND + (d.clear > 0 ? ' clear' : '') + (d.still ? ' still' : '');
  document.body.style.setProperty('--solid', 1 - (d.clear || 0));
  if (d.play) play(d.play, d.volume); // Settings → "Play"
  if (KIND === 'mine') return drawMine(d);
  const want = new Set(d.items.map(t => t.uid));
  for (const [uid, node] of shown) if (!want.has(uid)) { shown.delete(uid); node.classList.add('out'); setTimeout(() => node.remove(), d.still ? 0 : 300); }
  let ring = null;
  for (const t of d.items) if (!shown.has(t.uid)) {
    const c = friendCard(t); shown.set(t.uid, c);
    if (d.corner.startsWith('bottom')) stack.prepend(c); else stack.append(c);
    if (t.sound && !ring) ring = t.sound;
  }
  if (ring) play(ring, d.volume);
});
