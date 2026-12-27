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
function card(t) {
  const c = el('div', 't');
  const m = el('div', 'medal');
  const hasPts = typeof t.points === 'number' && t.points > 0;
  m.append(el('b', '', hasPts ? fmt(t.points) : t.note ? '✓' : '★'));
  if (hasPts) m.append(el('small', '', 'G'));
  const b = el('div', 'body');
  const e = el('div', 'e'); e.append(t.note || 'Achievement unlocked'); if (hasPts) { e.append(' · '); e.append(el('em', '', fmt(t.points) + 'G')); }
  b.append(e, el('div', 'name', t.title));
  if (t.desc) b.append(el('div', 'd', t.desc));
  if (t.quote) b.append(el('div', 'q', t.quote));
  if (t.game) b.append(el('div', 'g', t.game));
  c.append(m, b, closer(t), life(t));
  return c;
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
window.gso.on('toasts', d => {
  document.body.className = d.corner.replace('top-', 'top ').replace('bottom-', 'bottom ') + (KIND === 'friend' ? ' friend' : '');
  if (d.play) play(d.play, d.volume); // Settings → "Play"
  const want = new Set(d.items.map(t => t.uid));
  for (const [uid, node] of shown) if (!want.has(uid)) {
    shown.delete(uid); node.classList.add('out'); setTimeout(() => node.remove(), 360);
  }
  // A victory line that arrived after the card went up: slide it in.
  for (const t of d.items) { const node = shown.get(t.uid); if (node && t.quote && !node.querySelector('.q')) {
    const q = el('div', 'q late', t.quote), g = node.querySelector('.g'); node.querySelector('.body').insertBefore(q, g || null); } }
  let ring = null;
  for (const t of d.items) if (!shown.has(t.uid)) {
    const c = t.kind === 'friend' ? friendCard(t) : card(t); shown.set(t.uid, c);
    if (d.corner.startsWith('bottom')) stack.prepend(c); else stack.append(c);
    if (t.sound && !ring) ring = t.sound;
  }
  if (ring) play(ring, d.volume);
});
