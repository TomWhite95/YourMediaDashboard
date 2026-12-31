'use strict';
// Makes a game fill the screen without holding it, so that pop-ups show over it.
//
// The way borders are taken off and the window is sized comes from "Ultimate Borderless" (github.com/kevin-courbet/borderless-gaming),
// MIT License, Copyright (c) 2024. Its licence is next to this file, in BORDERLESS-LICENCE.txt. Added here: telling a game that holds the
// whole screen from one that only fills it, asking such a game to let go of it, and leaving games with anti-cheat alone.
// Nothing is written into a game's folder, and nothing is put into the game: only its window is moved, the way Windows lets any program.
const fs = require('fs'), path = require('path');
const GWL_STYLE = -16, GWL_EXSTYLE = -20;
const CAPTION = 0x00C00000n, THICK = 0x00040000n, MINBOX = 0x00020000n, MAXBOX = 0x00010000n, MAXIMIZED = 0x01000000n;
const EDGES = 0x00000001n | 0x00000100n | 0x00000200n; // dialog frame, window edge, client edge
const SWP = { nosize: 1, nomove: 2, noz: 4, noact: 0x10, frame: 0x20, noowner: 0x200 };
const wait = ms => new Promise(r => setTimeout(r, ms));

let api = null, loadError = null;
function load() {
  if (api || loadError) return api;
  if (process.platform !== 'win32') { loadError = 'Borderless needs Windows.'; return null; }
  try {
    const koffi = require('koffi'), u = koffi.load('user32.dll'), k = koffi.load('kernel32.dll'), s = koffi.load('shell32.dll');
    const RECT = koffi.struct('BL_RECT', { left: 'int32', top: 'int32', right: 'int32', bottom: 'int32' });
    const INFO = koffi.struct('BL_MONITOR', { cbSize: 'uint32', rcMonitor: RECT, rcWork: RECT, dwFlags: 'uint32', szDevice: koffi.array('uint16', 32) });
    const CURSOR = koffi.struct('BL_CURSOR', { cbSize: 'uint32', flags: 'uint32', hCursor: 'void *', x: 'int32', y: 'int32' });
    const f = {
      cursor: u.func('int __stdcall GetCursorInfo(_Inout_ BL_CURSOR *c)'), clip: u.func('int __stdcall GetClipCursor(_Out_ BL_RECT *r)'), points: u.func('int __stdcall MapWindowPoints(void *a, void *b, _Inout_ BL_RECT *r, uint32 n)'), get: u.func('int64 __stdcall GetWindowLongPtrW(void *h, int i)'), set: u.func('int64 __stdcall SetWindowLongPtrW(void *h, int i, int64 v)'),
      pos: u.func('int __stdcall SetWindowPos(void *h, void *after, int x, int y, int cx, int cy, uint32 flags)'), rect: u.func('int __stdcall GetWindowRect(void *h, _Out_ BL_RECT *r)'),
      client: u.func('int __stdcall GetClientRect(void *h, _Out_ BL_RECT *r)'), adjust: u.func('int __stdcall AdjustWindowRectEx(_Inout_ BL_RECT *r, uint32 style, int menu, uint32 ex)'),
      menu: u.func('void * __stdcall GetMenu(void *h)'), setMenu: u.func('int __stdcall SetMenu(void *h, void *m)'), monitor: u.func('void * __stdcall MonitorFromWindow(void *h, uint32 f)'),
      info: u.func('int __stdcall GetMonitorInfoW(void *m, _Inout_ BL_MONITOR *i)'), mode: u.func('int __stdcall EnumDisplaySettingsW(const uint16 *dev, uint32 n, _Inout_ uint8 *mode)'),
      back: u.func('int32 __stdcall ChangeDisplaySettingsExW(const uint16 *dev, void *mode, void *h, uint32 flags, void *p)'), alive: u.func('int __stdcall IsWindow(void *h)'),
      show: u.func('int __stdcall ShowWindow(void *h, int n)'), key: u.func('void __stdcall keybd_event(uint8 vk, uint8 scan, uint32 flags, uintptr_t extra)'), down: u.func('int16 __stdcall GetAsyncKeyState(int vk)'),
      front: u.func('void * __stdcall GetForegroundWindow()'), pid: u.func('uint32 __stdcall GetWindowThreadProcessId(void *h, _Out_ uint32 *pid)'), clear: k.func('void __stdcall SetLastError(uint32 e)'), error: k.func('uint32 __stdcall GetLastError()'),
      open: k.func('void * __stdcall OpenProcess(uint32 a, int i, uint32 pid)'), image: k.func('int __stdcall QueryFullProcessImageNameW(void *h, uint32 f, _Out_ uint16 *n, _Inout_ uint32 *z)'), close: k.func('int __stdcall CloseHandle(void *h)'),
      busy: s.func('int32 __stdcall SHQueryUserNotificationState(_Out_ int32 *state)')
    };
    const CURRENT = 0xFFFFFFFF, SAVED = 0xFFFFFFFE;
    const size = (dev, n) => { const b = new Uint8Array(220), v = new DataView(b.buffer); v.setUint16(68, 220, true); return f.mode(dev, n, b) ? { w: v.getUint32(172, true), h: v.getUint32(176, true) } : null; };
    api = {
      pointer() { const c = { cbSize: koffi.sizeof(CURSOR), flags: 0, hCursor: null, x: 0, y: 0 }; return f.cursor(c) ? !!(c.flags & 1) : null; },
      clip() { const r = {}; return f.clip(r) ? { x: r.left, y: r.top, width: r.right - r.left, height: r.bottom - r.top } : null; },
      inside(h) { const r = {}; if (!h || !f.alive(h) || !f.client(h, r)) return null; f.points(h, null, r, 2); return { x: r.left, y: r.top, width: r.right - r.left, height: r.bottom - r.top }; },
      screenOf(h) {
        const i = { cbSize: koffi.sizeof(INFO), rcMonitor: {}, rcWork: {}, dwFlags: 0, szDevice: new Array(32).fill(0) }, m = f.monitor(h, 2);
        if (!m || !f.info(m, i)) return null;
        const dev = Uint16Array.from(i.szDevice), r = i.rcMonitor; return { x: r.left, y: r.top, w: r.right - r.left, h: r.bottom - r.top, dev, now: size(dev, CURRENT), usual: size(dev, SAVED) };
      },
      look(h) {
        const r = {}, c = {}; if (!h || !f.alive(h) || !f.rect(h, r)) return null; f.client(h, c);
        const st = [0], held = f.busy(st) === 0 ? st[0] : 0;
        return { style: BigInt(f.get(h, GWL_STYLE)), ex: BigInt(f.get(h, GWL_EXSTYLE)), rect: { x: r.left, y: r.top, w: r.right - r.left, h: r.bottom - r.top }, inside: { w: c.right, h: c.bottom }, held, menu: f.menu(h) };
      },
      style(h, style, ex) { f.clear(0); const a = f.set(h, GWL_STYLE, style), e = f.error(); f.set(h, GWL_EXSTYLE, ex); return !(BigInt(a) === 0n && e); },
      place(h, x, y, w, hi, flags) { return !!f.pos(h, null, x, y, w, hi, flags); },
      frame(w, h, style, ex) { const r = { left: 0, top: 0, right: w, bottom: h }; f.adjust(r, Number(style & 0xFFFFFFFFn), 0, Number(ex & 0xFFFFFFFFn)); return r; },
      menu: (h, m) => f.setMenu(h, m), usualScreen: dev => f.back(dev, null, null, 0, null) === 0, normal: h => f.show(h, 9), alive: h => !!f.alive(h),
      frontOf(pid) { const h = f.front(), p = [0]; if (!h) return null; f.pid(h, p); return p[0] === pid ? h : null; },
      held: () => [0x10, 0x11, 0x12, 0x5B, 0x5C, 0x4A].some(vk => f.down(vk) & 0x8000),
      altEnter() { f.key(0x12, 0x38, 0, 0); f.key(0x0D, 0x1C, 0, 0); return wait(60).then(() => { f.key(0x0D, 0x1C, 2, 0); f.key(0x12, 0x38, 2, 0); }); },
      folderOf(pid) { const h = f.open(0x1000, 0, pid); if (!h) return ''; const b = new Uint16Array(1024), n = [1024], ok = f.image(h, 0, b, n); f.close(h); return ok ? path.win32.dirname(String.fromCharCode(...b.subarray(0, n[0]))) : ''; }
    };
  } catch (e) { loadError = 'Borderless failed to load: ' + e.message; }
  return api;
}

// ---------------------------------------------------------------- telling them apart
const covers = (r, s) => r.x <= s.x && r.y <= s.y && r.x + r.w >= s.x + s.w && r.y + r.h >= s.y + s.h;
// 'exclusive': it holds the whole screen, or has changed its resolution. 'borderless': it fills it. 'windowed': anything else.
function kindOf(l, s) {
  if (!l || !s) return null;
  if (!covers(l.rect, s)) return 'windowed';
  const changed = s.now && s.usual && (s.now.w !== s.usual.w || s.now.h !== s.usual.h);
  return l.held === 3 || changed ? 'exclusive' : 'borderless';
}

// Anti-cheat next to the game's program, or up to three folders above it. Those games are left alone.
const GUARD = /^(easyanticheat.*|start_protected_game\.exe|battleye|be(service|client|launcher)\w*\.(exe|dll)|eaanticheat.*|gameguard(\.des)?|xigncode|hshield|anticheatexpert|sguard\w*\.exe|equ8.*|vgk\.sys|punkbuster|pbcl\.dll|pbsv\.dll)$/i;
const TOPS = /^(steamapps|common|games|gog games|program files( \(x86\))?|epic games|[a-z]:)$/i;
function guarded(folder, list = d => fs.readdirSync(d)) {
  let at = folder;
  for (let i = 0; i < 4 && at; i++) {
    if (TOPS.test(path.win32.basename(at) || at) || at === path.win32.dirname(at)) break;
    let names; try { names = list(at); } catch (e) { names = []; }
    if (names.some(n => GUARD.test(n))) return true;
    at = path.win32.dirname(at);
  }
  return false;
}

// ---------------------------------------------------------------- doing it
const before = new Map(); // pid -> how its window was
function look(h) { const a = load(); if (!a) return null; const l = a.look(h), s = l && a.screenOf(h); return l && s ? { ...l, screen: s, kind: kindOf(l, s) } : null; }

function strip(a, h, l, s) {
  const style = l.style & ~(CAPTION | THICK | MINBOX | MAXBOX | MAXIMIZED), ex = l.ex & ~EDGES;
  if (!a.style(h, style, ex)) return false;
  if (l.menu) a.menu(h, null);
  a.place(h, 0, 0, 0, 0, SWP.frame | SWP.nomove | SWP.nosize | SWP.noz | SWP.noowner | SWP.noact);
  const now = a.look(h) || l, r = a.frame(s.w, s.h, now.style, now.ex); // the part a game draws in fills the screen exactly, so the mouse stays right
  return a.place(h, s.x + r.left, s.y + r.top, r.right - r.left, r.bottom - r.top, SWP.frame | SWP.noz | SWP.noowner | SWP.noact);
}

// { ok, w, h } or { ok: false, why: 'anticheat' | 'admin' | 'locked' | 'gone' | 'none' }. h and pid: the game's window.
async function force(h, pid, { patience = 3500 } = {}) {
  const a = load(); if (!a) return { ok: false, why: 'none' };
  if (guarded(a.folderOf(pid))) return { ok: false, why: 'anticheat' };
  let l = look(h); if (!l) return { ok: false, why: 'gone' };
  const was = { h, style: l.style, ex: l.ex, rect: l.rect, menu: l.menu, kind: l.kind }; let asked = false;
  if (l.kind === 'exclusive') {
    // Alt + Enter is how nearly every game that can be in a window is told so. Your own keys have to be up first, or it'd be another shortcut.
    for (let i = 0; i < 40 && a.held(); i++) await wait(50);
    if (!a.frontOf(pid)) return { ok: false, why: 'gone' };
    asked = true; await a.altEnter();
    for (const t = Date.now(); Date.now() - t < patience;) {
      await wait(200); h = a.frontOf(pid) || h; const n = look(h); if (n && n.kind !== 'exclusive') { l = n; break; }
    }
    if (l.kind === 'exclusive') {
      l = look(h) || l; const s = l.screen;
      // It isn't Direct3D that holds the screen: the game only changed the resolution. That can be put back from here.
      if (l.held !== 3 && a.usualScreen(s.dev)) { await wait(700); h = a.frontOf(pid) || h; l = look(h) || l; }
      if (l.kind === 'exclusive') return { ok: false, why: 'locked' };
    }
    await wait(300); l = look(h) || l;
  }
  if (!a.alive(h)) return { ok: false, why: 'gone' };
  if (l.style & MAXIMIZED) { a.normal(h); await wait(150); l = look(h) || l; }
  if (!strip(a, h, l, l.screen)) return { ok: false, why: 'admin' };
  // Some games put their window back once or twice while they start.
  let n = null;
  for (let i = 0; i < 6; i++) { await wait(350); n = look(h); if (!n) return { ok: false, why: 'gone' }; if (n.kind !== 'borderless' || n.style & CAPTION) { if (n.kind === 'exclusive') return { ok: false, why: 'locked' }; strip(a, h, n, n.screen); } else if (i > 1) break; }
  n = look(h); if (!n || n.kind !== 'borderless') return { ok: false, why: 'locked' };
  if (!before.has(pid)) before.set(pid, { ...was, h, asked, windowed: { style: l.style, ex: l.ex, rect: l.rect, menu: l.menu } });
  return { ok: true, w: n.screen.w, h: n.screen.h, asked };
}

// For a game that goes on drawing at its own size, whatever its window is: the frame goes, and the picture sits in the middle instead of a corner.
async function centre(h, pid) {
  const a = load(); if (!a) return { ok: false, why: 'none' }; if (guarded(a.folderOf(pid))) return { ok: false, why: 'anticheat' };
  const l = look(h); if (!l) return { ok: false, why: 'gone' };
  const r = a.frame(0, 0, l.style, l.ex), w = l.rect.w - (r.right - r.left), hi = l.rect.h - (r.bottom - r.top), s = l.screen;
  if (l.kind !== 'windowed' || w < 200 || hi < 150 || w >= s.w * .97) return force(h, pid);
  if (!a.style(h, l.style & ~(CAPTION | THICK | MINBOX | MAXBOX | MAXIMIZED), l.ex & ~EDGES)) return { ok: false, why: 'admin' };
  a.place(h, s.x + Math.round((s.w - w) / 2), s.y + Math.round((s.h - hi) / 2), w, hi, SWP.frame | SWP.noz | SWP.noowner | SWP.noact);
  if (!before.has(pid)) before.set(pid, { h, style: l.style, ex: l.ex, rect: l.rect, menu: l.menu, kind: l.kind, asked: false, windowed: { style: l.style, ex: l.ex, rect: l.rect, menu: l.menu } });
  return { ok: true, small: true, w, h: hi, full: { w: s.w, h: s.h } };
}

// Back to how the window was. A game that held the screen gets Alt + Enter again.
async function undo(pid) {
  const a = load(), b = before.get(pid); if (!a || !b) return false; before.delete(pid);
  if (!a.alive(b.h)) return false; const w = b.windowed;
  a.style(b.h, w.style, w.ex); if (w.menu) a.menu(b.h, w.menu);
  a.place(b.h, w.rect.x, w.rect.y, w.rect.w, w.rect.h, SWP.frame | SWP.noz | SWP.noowner | SWP.noact);
  if (b.asked && a.frontOf(pid)) { for (let i = 0; i < 40 && a.held(); i++) await wait(50); await wait(200); await a.altEnter(); }
  return true;
}
const done = pid => before.has(pid);
// Where shops put their games. Known once for each running program.
const SHOPS = /[\\/](steamapps[\\/]common|gog galaxy[\\/]games|gog games|epic games|xboxgames|ea games|origin games|ubisoft game launcher[\\/]games|riot games|games)[\\/]/i, shopped = new Map();
const inShop = folder => SHOPS.test(String(folder || '') + '\\');
function fromShop(pid) { const a = load(); if (!a) return false; if (!shopped.has(pid)) { if (shopped.size > 300) shopped.clear(); let y = false; try { y = inShop(a.folderOf(pid)); } catch (e) {} shopped.set(pid, y); } return shopped.get(pid); }
// Is there a mouse pointer to click with? A game that hides it keeps the clicks for itself.
function pointer() { const a = load(); try { return a ? a.pointer() : null; } catch (e) { return null; } }
const safely = name => (...x) => { const a = load(); try { return a ? a[name](...x) : null; } catch (e) { return null; } };
module.exports = { pointer, clip: safely('clip'), inside: safely('inside'), fromShop, inShop, load, look, force, centre, undo, done, kindOf, guarded, covers, error: () => loadError };
