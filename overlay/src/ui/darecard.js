'use strict';
/* A dare, as a card. Your Overlay and the page around a guide both use this file, so it looks the same in the game and in the browser, and like the achievement pop-up (popcard.js).
   It only draws. What was dealt, and what an answer means, is worked out by the dashboard. */
(root => {
const CSS = `
.dare,.dare *{box-sizing:border-box;margin:0;padding:0}
.dare{--dare:#ff9db6;--far:60px;position:relative;width:min(392px,100%);padding:13px 14px 12px;border:1px solid #3b3540;border-radius:23px;background:#18151b;color:#f6f2f4;text-align:left;box-shadow:0 10px 24px rgba(5,4,12,.5);
  font:400 14.5px/1.36 Inter,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;letter-spacing:normal;transition:transform .5s cubic-bezier(.2,.9,.25,1)}
.dare.away{transform:translateY(calc(100% + var(--far)))}.dare.from-top.away{transform:translateY(calc(-100% - var(--far)))}.dare.going{transition:transform .42s cubic-bezier(.5,0,.8,.4)}
.dare-top{display:flex;align-items:center;gap:13px}.dare-icon{flex:none;width:58px;height:58px;padding:6px;border:4px solid #3a343d;border-radius:17px}.dare-icon svg{display:block;width:100%;height:100%;padding:5px;border-radius:9px;background:#2b2630;color:var(--dare);fill:none;stroke:currentColor;stroke-width:2;stroke-linejoin:round}.dare-icon circle{fill:currentColor;stroke:none}
.dare-says{flex:1;min-width:0;display:flex;flex-direction:column;gap:1px}.dare-says small{font-size:13px;font-weight:500;color:#c6bdc6}.dare-says b{font-size:18px;line-height:1.2;letter-spacing:-.02em;font-weight:700;overflow-wrap:anywhere}.dare-says b.long{font-size:16.5px}.dare-says p{color:#ddd5db;overflow-wrap:anywhere}
.dare-maybe{margin-top:7px;font-size:13px;color:#c6bdc6}
.dare-do{display:flex;gap:6px;margin-top:10px;padding-top:10px;border-top:1px solid #3b3540;font-size:13px;text-align:center}.dare-do>div{flex:1 1 0;min-width:0;display:flex;flex-direction:column;align-items:center;gap:2px}
.dare-do kbd{margin-bottom:1px;padding:3px 8px;border-radius:7px;background:#f6f2f4;color:#18151b;font:700 12px Inter,"Segoe UI",sans-serif;white-space:nowrap}
.dare-do small{font-size:11.5px;color:#c6bdc6;white-space:nowrap}
.dare-do.press{flex-wrap:wrap}.dare-do button{flex:1 1 auto;min-height:44px;padding:8px 14px;border:1px solid #6a606f;border-radius:12px;background:#322c36;color:#f6f2f4;font:600 15px Inter,"Segoe UI",sans-serif;cursor:pointer}.dare-do button:hover{background:#48404d}.dare-do button.main{background:var(--dare);border-color:var(--dare);color:#18151b}.dare-do button.main:hover{background:#f6f2f4;border-color:#f6f2f4}.dare-do button:disabled{opacity:.6}
.dare-x{position:absolute;right:10px;top:10px;width:36px;height:36px;border:0;border-radius:10px;background:none;color:#f6f2f4;font:400 22px/36px system-ui,sans-serif;text-align:center;cursor:pointer}.dare-x:hover{background:#322c36}.dare :focus-visible{outline:3px solid var(--dare);outline-offset:2px}.dare.shuts .dare-says{padding-right:30px}
@media(max-width:420px){.dare-says b{font-size:19px}.dare-says p{font-size:15px}}
@media (prefers-reduced-motion:reduce){.dare{transition:none}}
`;
// What can be answered, with the key for each in a game. d: {title, text, ask, maybe, swap}
const KEYS = { yes: 'Ctrl + Shift + E', swap: 'Ctrl + Shift + R', no: 'Ctrl + Shift + T' };
const choices = d => d.ask ? [['yes', 'E', 'Yes, done it'], ['no', 'T', 'No, drop it']] : [['yes', 'E', 'I’ll do it'], ...(d.swap ? [['swap', 'R', d.maybe ? 'Swap it, free' : 'Swap it']] : []), ['no', 'T', 'Not this one']];
// keys: say which key does it, instead of buttons. {yes, swap, no}: which controller buttons do, with the key under each.
function make(d, { game = '', keys = false, press = null, shut = null } = {}) {
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; };
  const box = el('section', 'dare'), top = el('div', 'dare-top'), icon = el('div', 'dare-icon'), says = el('div', 'dare-says'), row = el('div', 'dare-do' + (keys ? '' : ' press'));
  box.setAttribute('role', 'status'); box.setAttribute('aria-label', d.ask ? 'Did you do it?' : 'New Dare'); icon.setAttribute('aria-hidden', 'true');
  icon.innerHTML = '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="4.5"/><circle cx="8" cy="8" r="1.6"/><circle cx="16" cy="8" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="8" cy="16" r="1.6"/><circle cx="16" cy="16" r="1.6"/></svg>';
  says.append(el('small', '', (d.ask ? 'Did you do it?' : 'New Dare') + (game ? ` · ${game}` : '')), el('b', d.title.length > 34 ? 'long' : '', d.title), el('p', '', d.text)); top.append(icon, says); box.append(top);
  if (d.maybe && !d.ask && d.swap) box.append(el('p', 'dare-maybe', 'Not in this game? Swap it free.'));
  for (const [what, , text] of choices(d)) {
    if (keys) { const one = el('div'); one.append(el('kbd', '', keys[what] || KEYS[what]), el('span', '', text)); if (keys[what]) one.append(el('small', '', KEYS[what])); row.append(one); }
    else { const b = el('button', what === 'yes' ? 'main' : '', text); b.type = 'button'; b.addEventListener('click', () => press?.(what, b)); row.append(b); }
  }
  if (shut) { const x = el('button', 'dare-x', '×'); x.type = 'button'; x.setAttribute('aria-label', d.ask ? 'Ask me later' : 'Close. It’s yours to do'); x.addEventListener('click', shut); box.classList.add('shuts'); box.append(x); }
  box.append(row); return box;
}
root.DareCard = { make, choices, CSS };
if (typeof module !== 'undefined') module.exports = root.DareCard;
})(typeof window !== 'undefined' ? window : globalThis);
