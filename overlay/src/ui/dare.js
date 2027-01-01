'use strict';
// A dare over the game. It only shows: the keys are the overlay's, and clicks stay with the game. It slides out from under the edge, like an achievement does.
const style = document.createElement('style'); style.textContent = DareCard.CSS; document.head.append(style);
let card = null;
window.gso.on('dare', d => {
  const top = String(d.corner || '').startsWith('top'), side = String(d.corner || '').split('-')[1];
  Object.assign(document.body.style, { alignItems: top ? 'flex-start' : 'flex-end', justifyContent: side === 'left' ? 'flex-start' : side === 'right' ? 'flex-end' : 'center', padding: `${d.gap || 14}px ${d.gap || 14}px` });
  const old = card; card = null;
  if (!d.dare) { if (!old) return; if (d.still) { old.remove(); return; } old.classList.add('going', 'away'); setTimeout(() => old.remove(), 450); return; }
  for (const x of document.querySelectorAll('.dare')) x.remove();
  card = DareCard.make(d.dare, { game: '', keys: d.pad || true }); if (window.PopCard) card.style.setProperty('--dare', window.PopCard.tones(d.colour).text); card.style.zoom = d.fit || 1; card.style.setProperty('--far', `${(d.gap || 14) + 30}px`); if (top) card.classList.add('from-top');
  if (d.still || old) { document.body.append(card); return; }   // a swap changes the card where it is
  card.classList.add('away'); document.body.append(card); const c = card; card.getBoundingClientRect(); requestAnimationFrame(() => requestAnimationFrame(() => c.classList.remove('away')));
});
