'use strict';
const $ = id => document.getElementById(id);
const nav = a => window.gso.invoke('nav', a);
$('back').onclick = () => nav('back');
$('fwd').onclick = () => nav('fwd');
$('reload').onclick = () => nav('reload');
$('home').onclick = () => nav('home');
let settingsOpen = false;
$('set').onclick = () => window.gso.invoke(settingsOpen ? 'close-settings' : 'settings');
$('close').onclick = () => window.gso.invoke('hide');
$('op').addEventListener('input', e => { $('opv').textContent = e.target.value + '%'; window.gso.invoke('set-opacity', 1 - e.target.value / 100); });
let dragging = false;
$('op').addEventListener('pointerdown', () => dragging = true);
$('op').addEventListener('pointerup', () => dragging = false);
function render(s) {
  const L = s.last;
  $('title').textContent = L ? `${L.title} · ${Math.round(L.earned * 1000) / 1000} / ${L.total} G` : 'Your Overlay';
  let host = 'Drag here to move';
  if (s.nav && s.nav.url) { try { host = new URL(s.nav.url).host || s.nav.url; } catch (e) {} }
  $('host').textContent = host;
  $('back').disabled = !(s.nav && s.nav.canBack);
  $('fwd').disabled = !(s.nav && s.nav.canFwd);
  settingsOpen = !!s.settingsOpen; $('set').classList.toggle('on', settingsOpen); $('set').setAttribute('aria-pressed', String(settingsOpen));
  $('set').querySelector('span').textContent = settingsOpen ? 'Close settings' : 'Settings';
  $('close').title = `Hide overlay${s.keyHotkey ? ' (' + s.keyHotkey.replace(/Control/g, 'Ctrl') + ')' : ''}`;
  if (!dragging) { const v = Math.round((1 - s.opacity) * 100); $('op').value = v; $('opv').textContent = v + '%'; }
}
window.gso.on('state', render);
window.gso.on('error', msg => { const e = $('err'); e.textContent = msg; e.style.display = 'block'; setTimeout(() => e.style.display = 'none', 6000); });
window.gso.invoke('state').then(render);

// Controller hints: a short tip when the overlay opens with a controller connected, and the section name on LB/RB.
let tipTimer, wasVisible = false;
function tip(html, ms) { const t = $('tip'); t.innerHTML = html; t.classList.add('on'); clearTimeout(tipTimer); tipTimer = setTimeout(() => t.classList.remove('on'), ms || 1600); }
window.gso.on('state', s => {
  if (s.overlayVisible && !wasVisible && s.padNav) tip('<kbd>LB</kbd>/<kbd>RB</kbd> sections · <kbd>D-pad</kbd> move · <kbd>A</kbd> select · <kbd>B</kbd> close', 4000);
  wasVisible = s.overlayVisible;
});
// Unlocks while you're in the overlay wait for you to close it: say so, so nothing feels missed.
let heldCount = 0;
window.gso.on('state', s => {
  const held = Array.isArray(s.held) ? s.held : [];
  if (held.length > heldCount) {
    const span = document.createElement('span'), name = document.createElement('b');
    name.textContent = held[held.length - 1];
    span.append('🏆 ', name, held.length > 1 ? ` +${held.length - 1} more` : '', ' · pops when you close the overlay');
    tip(span.outerHTML, 3200);
  }
  heldCount = held.length;
  const h = $('held'); h.hidden = !held.length;
  if (held.length) h.textContent = `🏆 ${held.length} waiting`;
});
window.gso.on('navtip', text => { const span = document.createElement('span'); span.textContent = text; tip(span.outerHTML, 1400); });
