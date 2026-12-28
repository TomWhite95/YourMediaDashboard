'use strict';
// Some old games claim the keyboard, and then Windows doesn't pass shortcuts on to anyone. While a game is in front, the keys of the
// overlay's own shortcuts are looked at directly as well: only those keys, only whether they are down, and nothing is kept.
const MODS = { Control: 0x11, Shift: 0x10, Alt: 0x12, Super: 0x5B };
const NAMES = { Space: 0x20, Tab: 0x09, Enter: 0x0D, Return: 0x0D, Escape: 0x1B, Esc: 0x1B, Backspace: 0x08, Delete: 0x2E, Insert: 0x2D, Home: 0x24, End: 0x23, PageUp: 0x21, PageDown: 0x22, Up: 0x26, Down: 0x28, Left: 0x25, Right: 0x27, PrintScreen: 0x2C };
const ALIAS = { Ctrl: 'Control', CommandOrControl: 'Control', CmdOrCtrl: 'Control', Meta: 'Super', Option: 'Alt' };
// 'Control+Shift+G' -> { mods: ['Control', 'Shift'], key: 0x47 }. A key whose place depends on the keyboard (; [ and so on) is left to Windows.
function parse(acc) {
  const p = String(acc || '').split('+').map(x => x.trim()).filter(Boolean).map(x => ALIAS[x] || x); if (!p.length) return null;
  const k = p[p.length - 1], mods = p.slice(0, -1); if (mods.some(m => !MODS[m])) return null;
  const f = /^F(\d{1,2})$/.exec(k), key = /^[A-Z0-9]$/i.test(k) ? k.toUpperCase().charCodeAt(0) : f && +f[1] >= 1 && +f[1] <= 24 ? 0x6F + +f[1] : NAMES[k];
  return key ? { mods, key } : null;
}
// One shortcut. It counts when the keys are let go, so that the game doesn't keep them pressed while it's paused; or after a second.
class Watch {
  constructor(acc, fire) { this.acc = acc; this.want = parse(acc); this.fire = fire; this.since = 0; this.spent = true; this.heard = 0; }
  windows(now) { this.heard = now; } // Windows did pass it on
  look(down, now) {
    const w = this.want; if (!w) return;
    const key = down(w.key), any = key || w.mods.some(m => down(MODS[m]));
    if (!this.since) {
      if (!key) { this.spent = false; return; }
      if (this.spent) return; // already down when we started looking, or used
      if (w.mods.every(m => down(MODS[m])) && !Object.keys(MODS).some(m => !w.mods.includes(m) && down(MODS[m]))) this.since = now; else this.spent = true;
      return;
    }
    if (any && now - this.since < 1000) return;
    const mine = this.heard < this.since - 100; this.since = 0; this.spent = true; if (mine) this.fire();
  }
  rest() { this.since = 0; this.spent = true; }
}
let api = null, failed = false;
function load() {
  if (api || failed || process.platform !== 'win32') return api;
  try { const f = require('koffi').load('user32.dll').func('int16 __stdcall GetAsyncKeyState(int vk)'); api = { down: vk => !!(f(vk) & 0x8000) }; } catch (e) { failed = true; }
  return api;
}
module.exports = { parse, Watch, load };
