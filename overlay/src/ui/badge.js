'use strict';
const $ = id => document.getElementById(id);
const C = 2 * Math.PI * 27;
const nf = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 3 });
let lastDeltaAt = 0, lastEarned = null;

function render(s) {
  const L = s.last;
  const open = $('open');
  open.classList.toggle('on', !!s.overlayVisible);
  $('openLbl').textContent = s.overlayVisible ? 'Hide' : 'Open';
  const keys = [s.keyHotkey && s.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, '+'), s.padLabel].filter(Boolean).join('  ·  ');
  open.title = (s.overlayVisible ? 'Hide overlay' : 'Open overlay') + (keys ? `  (${keys})` : '');
  if (!L) {
    $('game').textContent = s.hasUrl ? 'Gamerscore' : 'Set up your website';
    $('earned').textContent = '—'; $('total').textContent = '';
    $('sub').textContent = s.hasUrl ? 'Open a guide on your dashboard' : 'Right-click the tray icon → Settings';
    $('pct').textContent = '–'; $('arc').style.strokeDashoffset = C;
    return;
  }
  const pct = Math.max(0, Math.min(1, L.earned / L.total));
  $('game').textContent = L.title;
  $('earned').textContent = nf.format(L.earned);
  $('total').textContent = '/ ' + nf.format(L.total);
  $('pct').textContent = (L.earned > 0 && pct < 0.01) ? '<1%' : Math.floor(pct * 100) + '%';
  $('arc').style.strokeDashoffset = (C * (1 - pct)).toFixed(2);
  const bits = [];
  if (L.completed != null && L.objTotal) bits.push(`${nf.format(L.completed)}/${nf.format(L.objTotal)} done`);
  const sub = $('sub'); sub.textContent = bits.join(' · ');
  if (L.latest) { if (bits.length) sub.append(' · '); const em = document.createElement('em'); em.textContent = '★ ' + L.latest.title; sub.append(em); }
  if (!bits.length && !L.latest) sub.textContent = 'No awards yet: go get some';
  if (s.delta && s.delta.at !== lastDeltaAt) {
    lastDeltaAt = s.delta.at;
    const d = $('delta'); d.textContent = '+' + nf.format(s.delta.amount) + ' G';
    d.classList.remove('on'); void d.offsetWidth; d.classList.add('on');
    const c = $('card'); c.classList.remove('shine', 'pulse'); void c.offsetWidth; c.classList.add('shine', 'pulse');
  }
  lastEarned = L.earned;
}
const open = $('open');
open.addEventListener('mouseenter', () => window.gso.invoke('badge-hover', true));
open.addEventListener('mouseleave', () => window.gso.invoke('badge-hover', false));
open.addEventListener('click', () => window.gso.invoke('toggle'));
// Drag the grip to move the badge (the rest of the badge stays click-through).
const grip = $('grip');
let dragging = false;
grip.addEventListener('mouseenter', () => window.gso.invoke('badge-hover', true));
grip.addEventListener('mouseleave', () => { if (!dragging) window.gso.invoke('badge-hover', false); });
grip.addEventListener('pointerdown', e => {
  if (e.button !== 0) return;
  e.preventDefault();
  dragging = true; try { grip.setPointerCapture(e.pointerId); } catch (er) {}
  grip.classList.add('on'); $('card').classList.add('moving');
  window.gso.invoke('badge-drag', 'start', e.clientX, e.clientY);
});
const endDrag = () => {
  if (!dragging) return;
  dragging = false; grip.classList.remove('on'); $('card').classList.remove('moving');
  window.gso.invoke('badge-drag', 'end');
};
grip.addEventListener('pointerup', endDrag);
grip.addEventListener('pointercancel', endDrag);
grip.addEventListener('lostpointercapture', endDrag);
grip.addEventListener('dblclick', () => window.gso.invoke('badge-reset'));
window.gso.on('state', render);
window.gso.invoke('state').then(render);
