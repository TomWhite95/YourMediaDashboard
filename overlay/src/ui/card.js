'use strict';
const $ = id => document.getElementById(id);
$('go').onclick = () => window.gso.invoke('setup');
$('later').onclick = () => window.gso.invoke('setup-later');
window.gso.invoke('state').then(s => {
  if (s.keyHotkey) $('keys').textContent = s.keyHotkey.replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ');
  if (s.padLabel) { const k = document.createElement('kbd'); k.textContent = s.padLabel; $('pad').append(', or hold ', k, ' on a controller'); }
});
