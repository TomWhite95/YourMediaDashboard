'use strict';
// The colours you chose for your dashboard, in the overlay too. Every crimson in the overlay's own stylesheets keeps how light it is, and takes the hue
// and the strength of your main colour, so text stays as readable as it was. Friends' blue, gold and green have a meaning, and stay. As theme.py does it.
const OWN = '#a3304f', TOKEN = /#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(\s*,[^)]*)?\)/g;
const lin = x => { const c = x / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; }, bytes = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
function toLch(rgb) {
  const [r, g, b] = rgb.map(lin), c = Math.cbrt, l = c(.4122214708 * r + .5363325363 * g + .0514459929 * b), m = c(.2119034982 * r + .6806995451 * g + .1073969566 * b), s = c(.0883024619 * r + .2817188376 * g + .6299787005 * b);
  const a = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, z = .0259040371 * l + .7827717662 * m - .808675766 * s;
  return [.2104542553 * l + .793617785 * m - .0040720468 * s, Math.hypot(a, z), (Math.atan2(z, a) * 180 / Math.PI + 360) % 360];
}
function toRgb(L, C, H) {
  for (;;) { // less strong until a screen can show it
    const a = C * Math.cos(H * Math.PI / 180), b = C * Math.sin(H * Math.PI / 180), l = (L + .3963377774 * a + .2158037573 * b) ** 3, m = (L - .1055613458 * a - .0638541728 * b) ** 3, s = (L - .0894841775 * a - 1.291485548 * b) ** 3;
    const out = [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s];
    if (C < .002 || out.every(v => v >= -.0005 && v <= 1.0005)) return out.map(v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? 12.92 * v : 1.055 * Math.max(v, 0) ** (1 / 2.4) - .055))));
    C *= .94;
  }
}
const seen = rgb => { const [r, g, b] = rgb.map(lin); return .2126 * r + .7152 * g + .0722 * b; };
function shift(rgb, main) {
  const [L0, C0, H] = toLch(rgb); if (C0 < .004 || (H > 32 && H < 325)) return rgb;
  const [, strength, hue] = toLch(bytes(main)), base = toLch(bytes(OWN))[1], C = Math.min(C0 * Math.min(strength / base, 2), .2);
  let low = Math.max(0, L0 - .16), high = Math.min(1, L0 + .16), out = rgb; const want = seen(rgb);
  for (let n = 0; n < 14; n++) { const L = (low + high) / 2; out = toRgb(L, C, hue); if (seen(out) < want) low = L; else high = L; }
  return out;
}
function recolour(css, main) {
  if (!/^#[0-9a-f]{6}$/i.test(main || '')) return css;
  const done = new Map(), swap = rgb => { const k = rgb.join(); if (!done.has(k)) done.set(k, shift(rgb, main)); return done.get(k); };
  return css.replace(TOKEN, (found, r, g, b, rest) => {
    if (found[0] !== '#') { const rgb = [+r, +g, +b], now = Math.max(...rgb) < 256 ? swap(rgb) : rgb; return now === rgb ? found : `${found.slice(0, found.indexOf('('))}(${now.join()}${rest || ''})`; }
    let d = found.slice(1); if (d.length < 5) d = [...d].map(c => c + c).join(''); const rgb = bytes('#' + d.slice(0, 6)), now = swap(rgb);
    return now === rgb ? found : '#' + now.map(v => v.toString(16).padStart(2, '0')).join('') + d.slice(6);
  });
}
module.exports = { recolour, shift, seen, OWN };
