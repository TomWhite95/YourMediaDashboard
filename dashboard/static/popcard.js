'use strict';
/* The achievement pop-up: one card, two steps. First what you did, then the joke, with the score ring growing round the same icon.
   Your Overlay and the guides in the browser both use this file, so they look the same. */
(root => {
const IN = 500, FIRST = 3200, JOKE = 6000, SCORE = 3000, WORD = 250, OUT = 450;   // milliseconds
const words = t => String(t || '').trim().split(/\s+/).filter(Boolean).length;
// How long a card is up. A long joke stays longer: a second for every four words, never under six.
const time = c => IN + FIRST + (c.joke ? Math.max(JOKE, words(c.joke) * WORD) : SCORE);

// ---- three colours out of the guide's own. The last one has to be readable on the dark card.
const BACK = [24, 21, 27], HOUSE = { game: '#dd4f77', light: '#ffb3c5', text: '#ff9db6' };
const lin = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }, lum = c => .2126 * lin(c[0]) + .7152 * lin(c[1]) + .0722 * lin(c[2]);
const against = c => (lum(c) + .05) / (lum(BACK) + .05), mix = (c, k) => c.map(v => Math.round(v + (255 - v) * k)), hex = c => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
function tones(colour) {
  let h = String(colour || '').trim().toLowerCase(); if (/^#[0-9a-f]{3}$/.test(h)) h = '#' + [...h.slice(1)].map(x => x + x).join('');
  if (!/^#[0-9a-f]{6}$/.test(h) || h === '#a3304f' || h === HOUSE.game) return HOUSE;
  const own = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), until = (c, want) => { let k = 0; while (k < 1 && against(mix(c, k)) < want) k += .02; return mix(c, Math.min(1, k)); };
  const game = until(own, 4.2), text = until(game, 8.5); let light = mix(game, .6); if (against(light) / against(game) < 1.45) light = [255, 255, 255];
  return { game: hex(game), light: hex(light), text: hex(text) };
}

const CSS = `
.pop,.pop *{box-sizing:border-box;margin:0;padding:0}
.pop{--game:#dd4f77;--game-light:#ffb3c5;--game-text:#ff9db6;--far:60px;position:relative;display:flex;align-items:center;gap:26px;width:min(648px,100%);min-height:156px;padding:22px 28px 22px 26px;text-align:left;
  border:1px solid #3b3540;border-radius:30px;background:#18151b;color:#f6f2f4;box-shadow:0 10px 24px rgba(5,4,12,.5);
  font:400 18px/1.35 Inter,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;letter-spacing:normal;text-transform:none;transition:transform .5s cubic-bezier(.2,.9,.25,1)}
.pop.away{transform:translateY(calc(100% + var(--far)))}.pop.from-top.away{transform:translateY(calc(-100% - var(--far)))}
.pop.going{transition:transform .42s cubic-bezier(.5,0,.8,.4)}
.pop-icon{position:relative;flex:none;width:108px;height:108px}
.pop-icon>svg.ring{position:absolute;inset:0;width:100%;height:100%;overflow:visible;fill:none;stroke-width:6;stroke-linecap:round}
.pop-icon>.art{position:absolute;inset:14px;width:calc(100% - 28px);height:calc(100% - 28px);border-radius:20px;overflow:hidden;object-fit:contain;background:#2b2630;display:grid;place-items:center;color:var(--game-text)}
.pop-icon>.art svg{width:56%;height:56%;fill:none;stroke:currentColor;stroke-width:3.2;stroke-linecap:round;stroke-linejoin:round}
.pop-icon>.art b{font-size:38px;line-height:1;font-weight:800}
.ring .rail{stroke:#3a343d}.ring .had{stroke:var(--game);stroke-dasharray:var(--before) 2000}
.ring .new{stroke:var(--game-light);stroke-dasharray:var(--before) 2000;opacity:0;transition:stroke-dasharray 1.1s cubic-bezier(.2,.7,.2,1),opacity .3s ease}
.pop.then .ring .new{stroke-dasharray:var(--after) 2000;opacity:1}
.pop.none .had,.pop.same .new{visibility:hidden}.pop.scoreless .ring{visibility:hidden}
.pop-words{flex:1;min-width:0;display:grid}
.pop-words>div{grid-area:1/1;align-self:center;min-width:0;display:flex;flex-direction:column;transition:opacity .35s ease,transform .35s ease}
.pop .first{gap:6px}.pop .joke{gap:9px;opacity:0;transform:translateY(10px)}
.pop.then .first{opacity:0;transform:translateY(-10px)}.pop.then .joke{opacity:1;transform:none}
.pop-top{display:flex;justify-content:space-between;align-items:baseline;gap:16px;font-size:16px;font-weight:500;line-height:1.3;color:#c6bdc6}
.pop-top span{white-space:nowrap}.pop-top b{font-size:21px;font-weight:700;color:var(--game-text);white-space:nowrap}
.pop-top i{font-style:normal;font-weight:400;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pop-name{font-size:27px;line-height:1.2;font-weight:700;letter-spacing:-.02em;overflow-wrap:anywhere;color:#f6f2f4}
.pop-name.long{font-size:22px}
.pop-how{font-size:18px;line-height:1.35;color:#ddd5db;overflow-wrap:anywhere}
.pop-line{font-size:18px;line-height:1.42;font-style:italic;overflow-wrap:anywhere;color:#f6f2f4}
.pop-line.long{font-size:16.5px;line-height:1.38}
.pop-score{font-size:16px;line-height:1.3;color:#c6bdc6}.pop-score b{font-weight:700;color:var(--game-text)}
.pop.jokeless .pop-score{font-size:21px}.pop.jokeless .pop-score b{font-size:34px;letter-spacing:-.02em}
.pop [hidden]{display:none!important}
.pop-more{position:absolute;right:30px;top:-13px;z-index:1;padding:3px 11px;border:1px solid #5d5463;border-radius:13px;background:#322c36;font-size:14px;line-height:1.3;font-weight:700;color:var(--game-text);white-space:nowrap}.pop.from-top .pop-more{top:auto;bottom:-13px}
.pop-x{position:absolute;right:10px;top:10px;z-index:2;width:32px;height:32px;border:0;border-radius:10px;background:#322c36;color:#f6f2f4;font:400 20px/32px system-ui,sans-serif;text-align:center;cursor:pointer}
.pop-x:hover{background:#48404d}.pop-x:focus-visible{outline:3px solid var(--game-text);outline-offset:2px}
.pop.shuts{padding-right:58px}
@media (max-width:520px){
 .pop{gap:15px;padding:16px 18px 16px 16px;min-height:0;border-radius:24px}
 .pop-icon{width:72px;height:72px}.pop-icon>.art{inset:10px;width:52px;height:52px;border-radius:13px}.pop-icon>svg.ring{stroke-width:7}.pop-icon>.art b{font-size:25px}
 .pop-top{font-size:14px;gap:10px}.pop-top b{font-size:17px}.pop-name{font-size:19px}.pop-name.long{font-size:17px}.pop-how,.pop-line,.pop-line.long{font-size:15px}.pop-score{font-size:14px}
 .pop.jokeless .pop-score{font-size:17px}.pop.jokeless .pop-score b{font-size:26px}.pop.shuts{padding-right:46px}
}
.pop.still,.pop.still *{transition:none!important}.pop.still.away{visibility:hidden}
@media (prefers-reduced-motion:reduce){.pop,.pop *{transition:none!important}.pop.away{visibility:hidden}}`;

const NS = 'http://www.w3.org/2000/svg', ROUND = 'M54 4H76A28 28 0 0 1 104 32V76A28 28 0 0 1 76 104H32A28 28 0 0 1 4 76V32A28 28 0 0 1 32 4Z';
const nf = typeof Intl === 'object' ? new Intl.NumberFormat('en-GB', { maximumFractionDigits: 3 }) : { format: String };
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const line = (cls, d, long) => { const p = document.createElementNS(NS, 'path'); p.setAttribute('class', cls); p.setAttribute('d', d); if (long) p.setAttribute('pathLength', '1000'); return p; };
const svg = (box, ...parts) => { const s = document.createElementNS(NS, 'svg'); s.setAttribute('viewBox', box); s.setAttribute('aria-hidden', 'true'); s.append(...parts); return s; };
const real = s => !!s && [s.before, s.after, s.total].every(Number.isFinite) && s.total > 0;

/* make({ title, desc, points, joke, icon, colour, score: { before, after, total }, note, sign, game, top, still, wait, close })
   note: something else than an achievement. It has one step. wait: milliseconds until it comes in, when another one is still leaving. */
function make(c) {
  c = { ...c }; const pop = el('div', 'pop away'), icon = el('div', 'pop-icon'), all = el('div', 'pop-words'), first = el('div', 'first'), joke = el('div', 'joke');
  if (c.top) pop.classList.add('from-top'); if (c.still) pop.classList.add('still');
  const ring = svg('0 0 108 108', line('rail', ROUND), line('new', ROUND, true), line('had', ROUND, true)); ring.setAttribute('class', 'ring');
  let art = el('div', 'art'); art.append(c.note ? el('b', '', c.sign || '✓') : svg('0 0 48 48', line('', 'M15 8h18v11a9 9 0 0 1-18 0zM15 12H8v2a7 7 0 0 0 7.6 7M33 12h7v2a7 7 0 0 1-7.6 7M24 28v7M16 40h16M19 40c0-3 2-5 5-5s5 2 5 5'))); icon.append(ring, art);
  const top = el('div', 'pop-top'); top.append(el('span', '', c.note || 'Achievement Unlocked'));
  if (c.note) { if (c.game) top.append(el('i', '', c.game)); } else if (c.points > 0) top.append(el('b', '', `+${nf.format(c.points)} G`));
  first.append(top, el('div', 'pop-name' + (String(c.title).length > 60 ? ' long' : ''), c.title)); if (c.desc) first.append(el('div', 'pop-how', c.desc));
  const said = el('div', 'pop-line'), score = el('div', 'pop-score'), now = el('b'), of = document.createTextNode(''); score.append(now, of); joke.append(said, score); joke.setAttribute('aria-hidden', 'true');
  all.append(first, joke); pop.append(icon, all);
  if (c.close) { const x = el('button', 'pop-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Dismiss ' + c.title); x.addEventListener('click', c.close); pop.append(x); pop.classList.add('shuts'); c.x = x; }
  let timers = [], then = false, counted = false;
  const calm = () => c.still || (typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches);
  const behind = el('div', 'pop-more'); pop.append(behind);
  function dress() {
    behind.hidden = !(c.more > 0); behind.textContent = c.more > 0 ? `+${c.more} more` : '';
    const k = tones(c.colour); pop.style.setProperty('--game', k.game); pop.style.setProperty('--game-light', k.light); pop.style.setProperty('--game-text', k.text);
    const has = real(c.score), s = c.score, part = v => Math.min(1000, Math.max(0, v / s.total * 1000)).toFixed(2);
    pop.classList.toggle('scoreless', !has); pop.classList.toggle('jokeless', !c.joke);
    if (has) { pop.style.setProperty('--before', part(s.before)); pop.style.setProperty('--after', part(s.after)); pop.classList.toggle('none', !(s.before > 0)); pop.classList.toggle('same', !(s.after > s.before)); of.data = ` of ${nf.format(s.total)} G`; if (!then) now.textContent = nf.format(s.before); else if (counted) now.textContent = nf.format(s.after); }
    said.textContent = c.joke || ''; said.hidden = !c.joke; said.classList.toggle('long', String(c.joke || '').length > 190); score.hidden = !has;
    if (c.icon && art.tagName !== 'IMG' && !c.trying) { c.trying = true; const i = el('img', 'art'); i.alt = ''; i.onload = () => { art.replaceWith(i); art = i; }; i.src = c.icon; }   // one that can't be shown leaves what was there
  }
  function second() {
    if (then || c.note || !(c.joke || real(c.score))) return;
    then = true; pop.classList.add('then'); first.setAttribute('aria-hidden', 'true'); joke.removeAttribute('aria-hidden');
    if (!real(c.score)) return void (counted = true); if (calm()) { counted = true; now.textContent = nf.format(c.score.after); return; }
    const from = performance.now(); (function tick(t) {
      const part = Math.min(1, Math.max(0, (t - from) / 1000)), { before, after } = c.score, v = before + (after - before) * part, whole = Number.isInteger(before) && Number.isInteger(after);
      now.textContent = nf.format(part === 1 ? after : whole ? Math.round(v) : Math.round(v * 10) / 10); if (part < 1) requestAnimationFrame(tick); else counted = true;
    })(from);
  }
  dress();
  const wait = c.wait || 0; timers.push(setTimeout(() => { void pop.offsetWidth; pop.classList.remove('away'); }, wait + 30), setTimeout(() => { c.due = true; second(); }, wait + IN + FIRST));
  return { el: pop, x: c.x || null, get then() { return then; },
    update(more) { Object.assign(c, more); dress(); if (c.due) second(); },
    go(done) { timers.forEach(clearTimeout); pop.classList.add('going', 'away'); setTimeout(() => { pop.remove(); if (done) done(); }, calm() ? 0 : OUT); } };
}
const api = { make, time, tones, CSS, OUT };
if (typeof module === 'object' && module.exports) module.exports = api; else root.PopCard = api;
})(typeof window === 'object' ? window : globalThis);
