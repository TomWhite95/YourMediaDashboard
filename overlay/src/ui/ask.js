'use strict';
const $ = id => document.getElementById(id), call = (...a) => window.gso.invoke(...a);
$('pick').onclick = () => call('game-pick');
$('later').onclick = () => call('game-later');
$('never').onclick = () => call('game-never');
call('game-now').then(g => {
  if (!g) return;
  $('exe').textContent = g.exe;
  if (g.guess) {
    const b = document.createElement('b'); b.textContent = g.guess.title;
    $('text').replaceChildren('Is this ', b, '? I’ll open its walkthrough, and remember it next time.');
    $('yes').textContent = 'Yes, that’s it'; $('yes').hidden = false; $('yes').onclick = () => call('game-link', g.guess.id);
    $('pick').textContent = 'Another game'; $('pick').className = '';
  }
});
call('state').then(s => {
  $('keys').textContent = (s.keyHotkey || 'Control+Shift+G').replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ');
  if (s.padLabel) { const k = document.createElement('kbd'); k.textContent = s.padLabel; $('pad').append(', or hold ', k, ' on a controller'); }
});
