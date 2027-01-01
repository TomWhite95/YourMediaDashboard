'use strict';
const $ = id => document.getElementById(id);
const nf = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 3 });
let lastDeltaAt = 0, lastEarned = null;

// ---- counting up from the old score to the new one, when the main process says it's time
let running = null, countedAt = 0;
function numbers(L) {
  const pct = Math.max(0, Math.min(1, L.earned / L.total));
  $('earned').textContent = nf.format(L.earned);
  ring(pct);
}
const ring = pct => { const a = $('arc'); a.classList.toggle('none', !(pct > 0)); a.style.strokeDasharray = `${(pct * 1000).toFixed(1)} 2000`; };
const doneText = (n, L) => `${nf.format(n)} of ${nf.format(L.objTotal)} done`;
function countUp(a, b) {
  const start = performance.now(), whole = Number.isInteger(a.earned) && Number.isInteger(b.earned);
  const run = running = { to: b.earned };
  $('arc').style.transition = 'none';
  const frame = t => {
    if (running !== run) return;
    const k = Math.min(1, (t - start) / 900), e = 1 - (1 - k) ** 3, v = a.earned + (b.earned - a.earned) * e;
    numbers({ ...b, earned: k === 1 ? b.earned : whole ? Math.round(v) : Math.round(v * 10) / 10 });
    if (b.completed != null && a.completed != null && $('sub').firstChild) $('sub').firstChild.textContent = doneText(Math.round(a.completed + (b.completed - a.completed) * e), b);
    if (k < 1) requestAnimationFrame(frame); else { running = null; $('arc').style.transition = ''; }
  };
  requestAnimationFrame(frame);
}
let shown = null;
$('delta').addEventListener('animationend', () => $('delta').classList.remove('on')); // the “+2 G” belongs to one count only
const arrow = $('arrow'), B = document.body;
arrow.addEventListener('mouseenter', () => window.gso.invoke('badge-hover', true));
arrow.addEventListener('mouseleave', () => window.gso.invoke('badge-hover', false));
arrow.addEventListener('click', () => window.gso.invoke('bar-out', !B.classList.contains('out')));
// The game's cover, drawn once, so that one that moves keeps still. Without one there's a plain G.
let coverNow = '';
function cover(src) {
  if (src === coverNow) return; coverNow = src; const c = $('cover'), plain = () => { c.hidden = true; $('plain').hidden = false; };
  if (!src) return plain();
  const i = new Image(); i.onload = () => { if (src !== coverNow) return; const k = Math.min(1, 160 / i.naturalWidth); c.width = Math.max(1, Math.round(i.naturalWidth * k)); c.height = Math.max(1, Math.round(i.naturalHeight * k)); c.getContext('2d').drawImage(i, 0, 0, c.width, c.height); c.hidden = false; $('plain').hidden = true; };
  i.onerror = () => { if (src === coverNow) plain(); }; i.src = src;
}
let wears = null;
function wear(colour) { if (colour === wears) return; wears = colour; const t = window.PopCard.tones(colour), s = document.documentElement.style; s.setProperty('--game', t.game); s.setProperty('--game-light', t.light); s.setProperty('--game-text', t.text); }
window.gso.on('bar', d => {
  if ('cover' in d) return cover(String(d.cover || ''));
  if ('hover' in d) { B.classList.toggle('hover', d.hover); return; }
  if ('dock' in d) {
    B.classList.toggle('dock', !!d.dock); for (const m of ['lip', 'out', 'gone']) B.classList.toggle(m, d.dock === m);
    B.style.setProperty('--gap', d.gap + 'px'); B.style.setProperty('--lip', d.lip + 'px'); B.style.setProperty('--ms', (d.ms || 0) + 'ms');
    B.style.transitionDuration = '0ms'; B.style.opacity = 1;
    arrow.title = d.dock === 'out' ? 'Tuck the G bar away' : 'Bring the G bar out'; arrow.setAttribute('aria-label', arrow.title);
    if (d.dock === 'gone') $('delta').classList.remove('on');
    return;
  }
  if (!d.on && !d.ms) $('delta').classList.remove('on'); document.body.style.transitionDuration = (d.ms || 0) + 'ms'; document.body.style.opacity = d.on ? 1 : 0; });
function render(s) {
  if (typeof s.colour === 'string') wear(s.colour);
  const L = s.last; $('card').classList.toggle('say', !L); document.body.classList.toggle('still', !!s.still);
  if (s.count && s.count.at !== countedAt) { countedAt = s.count.at; s.delta = s.count.plus ? { at: s.count.at, amount: s.count.plus } : null; if (L && shown && s.count.animate && shown.href === L.href) countUp(shown, L); }
  if (running && !(L && L.earned === running.to)) { running = null; $('arc').style.transition = ''; }
  shown = L; $('choose').classList.toggle('on', !!s.choose && !dragging); $('forGame').title = s.choose ? s.choose.title : '';
  const open = $('open');
  open.classList.toggle('on', !!s.overlayVisible);
  const keys = [s.keyHotkey && s.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, '+'), s.padLabel].filter(Boolean).join('  ·  ');
  open.title = (s.overlayVisible ? 'Hide overlay' : 'Open overlay') + (keys ? `  (${keys})` : ''); open.setAttribute('aria-label', s.overlayVisible ? 'Hide overlay' : 'Open overlay');
  if (!L) {
    $('game').textContent = s.hasUrl ? 'Gamerscore' : 'Set up your website';
    $('earned').textContent = '—'; $('total').textContent = '';
    $('sub').textContent = s.hasUrl ? 'Open a guide on your dashboard' : 'Right-click the tray icon → Settings';
    ring(0);
    return;
  }
  if (running) return plusFor(s);
  $('game').textContent = L.title;
  numbers(L); $('total').textContent = `of ${nf.format(L.total)} G`;
  $('sub').textContent = L.completed != null && L.objTotal ? doneText(L.completed, L) : L.latest ? `Last: ${L.latest.title}` : 'Nothing yet: go get some';
  plusFor(s);
  lastEarned = L.earned;
}
function plusFor(s) {
  if (s.delta && s.delta.at !== lastDeltaAt) {
    lastDeltaAt = s.delta.at;
    const d = $('delta'); d.textContent = '+' + nf.format(s.delta.amount) + ' G';
    d.classList.remove('on'); void d.offsetWidth; d.classList.add('on');
    const c = $('card'); c.classList.remove('pulse'); void c.offsetWidth; c.classList.add('pulse');
  }
}
// Dragged while you play: for this game, or for all of them?
for (const [id, which] of [['forGame', 'game'], ['forAll', 'all']]) $(id).addEventListener('click', () => { $('choose').classList.remove('on'); window.gso.invoke('badge-for', which); });
$('choose').addEventListener('mouseenter', () => window.gso.invoke('badge-hover', true));
$('choose').addEventListener('mouseleave', () => window.gso.invoke('badge-hover', false));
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
