'use strict';
const $ = id => document.getElementById(id), call = (...a) => window.gso.invoke(...a);
$('pick').onclick = () => call('game-pick');
$('later').onclick = () => call('game-later');
$('never').onclick = () => call('game-never');
call('game-now').then(g => {
  if (!g) return;
  $('exe').textContent = g.exe;
  const here = (g.linked || []).filter(id => !g.guess || id !== g.guess.id).map(id => g.games.find(x => x.id === id)).filter(Boolean).slice(0, 3);
  if (g.several && (here.length || g.guess && g.linked.length)) { $('head').textContent = 'Which game is this?'; $('text').textContent = g.vague ? 'More than one game runs in this program, and its window doesn’t say which this is. Pick yours.' : 'More than one game runs in this program. Pick yours, and I’ll know it by its window title.'; }
  $('linked').replaceChildren(...here.map(x => { const b = document.createElement('button'); b.textContent = x.title; b.onclick = () => call('game-link', x.id); return b; }));
  if (here.length) { $('pick').textContent = 'Another game'; $('pick').className = ''; }
  if (g.guess) {
    const b = document.createElement('b'); b.textContent = g.guess.title;
    $('text').replaceChildren('Is this ', b, g.several && g.vague ? '? The window doesn’t say, so I’ll ask each time.' : '? I’ll open its walkthrough, and remember it next time.');
    $('yes').textContent = 'Yes, that’s it'; $('yes').hidden = false; $('yes').onclick = () => call('game-link', g.guess.id);
    $('pick').textContent = 'Another game'; $('pick').className = '';
  }
});
// A game that keeps the mouse: no buttons that can't be pressed.
window.gso.on('mouse', on => { for (const e of [$('text'), $('linked'), document.querySelector('.row'), document.querySelector('.no'), $('small')]) e.style.display = on ? '' : 'none'; $('nomouse').hidden = on; });
call('state').then(s => {
  $('keys').textContent = (s.keyHotkey || 'Control+Shift+G').replace(/Control/g, 'Ctrl').replace(/\+/g, ' + ');
  $('keys2').textContent = $('keys').textContent;
  if (s.padLabel) { const k2 = document.createElement('kbd'); k2.textContent = s.padLabel; $('pad2').append(', or hold ', k2, ' on a controller,'); const k = document.createElement('kbd'); k.textContent = s.padLabel; $('pad').append(', or hold ', k, ' on a controller'); }
});
