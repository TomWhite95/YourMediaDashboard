'use strict';
// The status and the alert of guide builder mode. They only show: clicks and the controller stay with the game.
const kind = new URLSearchParams(location.search).get('kind') === 'alert' ? 'alert' : 'status', q = i => document.getElementById(i);
window.gso.on('hud', d => {
  if (d.title !== undefined) { q('t').textContent = d.title; q('s').textContent = d.sub || ''; q('s').hidden = !d.sub; }
  document.body.className = [kind, d.dot || '', d.on ? 'on' : '', d.still ? 'still' : ''].join(' ');
});
