'use strict';
/* A dare, as a card. Your Overlay and the page around a guide both use this file, so it looks the same in the game and in the browser.
   It only draws. What was dealt, and what an answer means, is worked out by the dashboard. */
(root => {
const CSS = `
.dare,.dare *{box-sizing:border-box;margin:0;padding:0}
.dare{--far:60px;position:relative;display:flex;flex-direction:column;gap:14px;width:min(400px,100%);padding:20px;border-radius:20px;background:#2e463a;color:#fffcf6;text-align:left;box-shadow:0 10px 24px rgba(5,12,8,.45);
  font:500 16px/1.45 Quicksand,Inter,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;letter-spacing:normal;transition:transform .5s cubic-bezier(.2,.9,.25,1)}
.dare.away{transform:translateY(calc(100% + var(--far)))}.dare.from-top.away{transform:translateY(calc(-100% - var(--far)))}.dare.going{transition:transform .42s cubic-bezier(.5,0,.8,.4)}
.dare-says{display:flex;flex-direction:column;gap:5px}.dare-says small{font-size:14px;font-weight:700;color:#f7deb6}.dare-says b{font-size:25px;line-height:1.15;letter-spacing:-.03em;font-weight:700;overflow-wrap:anywhere}.dare-says b.long{font-size:21px}.dare-says p{overflow-wrap:anywhere}
.dare-maybe{font-size:14px;color:#dbe8df}
.dare-do{display:flex;flex-direction:column;gap:9px;font-size:15px}.dare-do div{display:flex;align-items:center;gap:12px}
.dare-do kbd{flex:none;width:118px;padding:5px 0;border-radius:8px;background:#fffcf6;color:#2e463a;font:700 13px Quicksand,"Segoe UI",sans-serif;text-align:center}
.dare-do.press{flex-flow:row wrap}.dare-do button{min-height:44px;padding:8px 16px;border:1px solid #ffffff80;border-radius:11px;background:none;color:#fffcf6;font:700 15px Quicksand,"Segoe UI",sans-serif;cursor:pointer}.dare-do button:hover{background:#ffffff1f}.dare-do button.main{background:#fffcf6;border-color:#fffcf6;color:#2e463a}.dare-do button.main:hover{background:#e2ece4}.dare-do button:disabled{opacity:.6}
.dare-x{position:absolute;right:10px;top:10px;width:36px;height:36px;border:0;border-radius:10px;background:none;color:#fffcf6;font:400 22px/36px system-ui,sans-serif;text-align:center;cursor:pointer}.dare-x:hover{background:#ffffff1f}.dare :focus-visible{outline:3px solid #f7deb6;outline-offset:2px}.dare.shuts .dare-says{padding-right:34px}
@media (prefers-reduced-motion:reduce){.dare{transition:none}}
`;
// What can be answered, with the key for each in a game. d: {title, text, ask, maybe, swap}
const choices = d => d.ask ? [['yes', 'E', 'Yes, done it'], ['no', 'T', 'No, drop it']] : [['yes', 'E', 'I’ll do it'], ...(d.swap ? [['swap', 'R', d.maybe ? 'Swap it, free' : 'Swap it, once']] : []), ['no', 'T', 'Not this one']];
function make(d, { game = '', keys = false, press = null, shut = null } = {}) {
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; };
  const box = el('section', 'dare'), says = el('div', 'dare-says'), row = el('div', 'dare-do' + (keys ? '' : ' press'));
  box.setAttribute('role', 'status'); box.setAttribute('aria-label', d.ask ? 'Did you do it?' : 'New dare');
  says.append(el('small', '', (d.ask ? 'Did you do it?' : 'New dare') + (game ? ` · ${game}` : '')), el('b', d.title.length > 34 ? 'long' : '', d.title), el('p', '', d.text)); box.append(says);
  if (d.maybe && !d.ask && d.swap) box.append(el('p', 'dare-maybe', 'Not in this game? Swap it free.'));
  for (const [what, key, text] of choices(d)) {
    if (keys) { const line = el('div'); line.append(el('kbd', '', `Ctrl + Shift + ${key}`), el('span', '', text)); row.append(line); }
    else { const b = el('button', what === 'yes' ? 'main' : '', text); b.type = 'button'; b.addEventListener('click', () => press?.(what, b)); row.append(b); }
  }
  if (shut) { const x = el('button', 'dare-x', '×'); x.type = 'button'; x.setAttribute('aria-label', d.ask ? 'Not yet' : 'Later'); x.addEventListener('click', shut); box.classList.add('shuts'); box.append(x); }
  box.append(row); return box;
}
root.DareCard = { make, choices, CSS };
if (typeof module !== 'undefined') module.exports = root.DareCard;
})(typeof window !== 'undefined' ? window : globalThis);
