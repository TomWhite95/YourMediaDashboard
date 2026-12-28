'use strict';
// Controller hotkeys via XInput (Xbox and most PC controllers). Windows only; elsewhere it reports "unavailable".
// The combo logic is pure and exported for testing.

const BUTTONS = {
  DPAD_UP: 0x0001, DPAD_DOWN: 0x0002, DPAD_LEFT: 0x0004, DPAD_RIGHT: 0x0008,
  START: 0x0010, BACK: 0x0020, LEFT_THUMB: 0x0040, RIGHT_THUMB: 0x0080,
  LB: 0x0100, RB: 0x0200, A: 0x1000, B: 0x2000, X: 0x4000, Y: 0x8000,
  LT: 0x10000, RT: 0x20000 // triggers, treated as buttons past half-press
};
const LABELS = {
  DPAD_UP: 'D-pad ↑', DPAD_DOWN: 'D-pad ↓', DPAD_LEFT: 'D-pad ←', DPAD_RIGHT: 'D-pad →',
  START: 'Menu', BACK: 'View', LEFT_THUMB: 'L3', RIGHT_THUMB: 'R3', LB: 'LB', RB: 'RB',
  A: 'A', B: 'B', X: 'X', Y: 'Y', LT: 'LT', RT: 'RT'
};
const maskOf = combo => (combo || []).reduce((m, b) => m | (BUTTONS[b] || 0), 0);
const namesOf = mask => Object.keys(BUTTONS).filter(k => mask & BUTTONS[k]);
const label = combo => (combo || []).map(b => LABELS[b] || b).join(' + ');

// Fires once when every button in the combo has been held for holdMs; re-arms after release.
class ComboDetector {
  constructor() { this.since = 0; this.fired = false; }
  update(mask, now, combo, holdMs) {
    const need = maskOf(combo);
    if (need && (mask & need) === need) {
      if (!this.since) this.since = now;
      if (!this.fired && now - this.since >= holdMs) { this.fired = true; return true; }
      return false;
    }
    this.since = 0; this.fired = false;
    return false;
  }
}

// Records a combo: the union of buttons held together, accepted once everything is released
// and the full set was held for at least minHoldMs.
class ComboRecorder {
  constructor(minHoldMs = 300) { this.min = minHoldMs; this.union = 0; this.setAt = 0; this.best = 0; this.bestHeld = 0; }
  update(mask, now) {
    if (mask) {
      if ((mask | this.union) !== this.union) { this.union |= mask; this.setAt = now; }
      if (now - this.setAt >= this.min && this.union !== this.best) { this.best = this.union; }
      return null;
    }
    if (this.union) {
      const result = this.best === this.union ? namesOf(this.best) : null;
      this.union = 0; this.setAt = 0;
      if (result && result.length) return result;
      this.best = 0;
    }
    return null;
  }
}

// --------------------------------------------------------------------------- XInput backend
let backend = null, loadError = null;
function loadBackend() {
  if (backend || loadError) return backend;
  if (process.platform !== 'win32') { loadError = 'Controller hotkeys need Windows (XInput).'; return null; }
  try {
    const koffi = require('koffi');
    let lib = null;
    for (const dll of ['xinput1_4.dll', 'xinput1_3.dll', 'xinput9_1_0.dll']) {
      try { lib = koffi.load(dll); break; } catch (e) { /* try next */ }
    }
    if (!lib) throw new Error('No XInput DLL found');
    const GAMEPAD = koffi.struct('XINPUT_GAMEPAD', {
      wButtons: 'uint16', bLeftTrigger: 'uint8', bRightTrigger: 'uint8',
      sThumbLX: 'int16', sThumbLY: 'int16', sThumbRX: 'int16', sThumbRY: 'int16'
    });
    const STATE = koffi.struct('XINPUT_STATE', { dwPacketNumber: 'uint32', Gamepad: GAMEPAD });
    const getState = lib.func('uint32 __stdcall XInputGetState(uint32 dwUserIndex, _Out_ XINPUT_STATE *pState)');
    let setState = null; try { koffi.struct('XINPUT_VIBRATION', { l: 'uint16', r: 'uint16' }); setState = lib.func('uint32 __stdcall XInputSetState(uint32 dwUserIndex, _In_ XINPUT_VIBRATION *v)'); } catch (e) { /* no rumble then */ }
    backend = {
      buzz(i, l, r) { if (setState) setState(i, { l, r }); },
      read(i) {
        const s = {};
        const rc = getState(i, s);
        if (rc !== 0) return null; // 1167 = not connected
        const g = s.Gamepad;
        let m = g.wButtons;
        if (g.bLeftTrigger > 128) m |= BUTTONS.LT;
        if (g.bRightTrigger > 128) m |= BUTTONS.RT;
        return { m, lx: g.sThumbLX, ly: g.sThumbLY, rx: g.sThumbRX, ry: g.sThumbRY };
      }
    };
  } catch (e) { loadError = 'Controller support failed to load: ' + e.message; }
  return backend;
}

// Polls connected pads every 20 ms; re-checks empty slots every 2 s (polling empty slots is slow).
// getBindings() returns [{ id, combo, holdMs, fire }] — e.g. one for the overlay and one for the badge.
// When one combo contains another (View+Menu+RB vs View+Menu), only the larger one fires.
// onFrame (optional) gets every tick's merged state {mask, lx, ly, rx, ry, now}; used for overlay navigation.
function start(getBindings, onStatus, onFrame) {
  const be = loadBackend();
  const status = { available: !!be, error: loadError, connected: [] };
  onStatus && onStatus(status);
  if (!be) return { stop() {}, record() { return Promise.reject(new Error(loadError)); }, buzz: async () => {}, status: () => status };
  const connected = [false, false, false, false];
  const dets = [0, 1, 2, 3].map(() => new Map());
  let recorder = null, recResolve = null, lastScan = 0;
  const tick = () => {
    const now = Date.now(), binds = getBindings().filter(b => b.combo && b.combo.length);
    let anyMask = 0, changed = false;
    const frame = { mask: 0, lx: 0, ly: 0, rx: 0, ry: 0, now };
    for (let i = 0; i < 4; i++) {
      if (!connected[i] && now - lastScan < 2000) continue;
      const raw = be.read(i);
      const isOn = raw !== null && raw !== undefined;
      const st = !isOn ? null : (typeof raw === 'number' ? { m: raw, lx: 0, ly: 0, rx: 0, ry: 0 } : raw);
      const m = st ? st.m : null;
      if (st) {
        frame.mask |= st.m;
        for (const k of ['lx', 'ly', 'rx', 'ry']) if (Math.abs(st[k]) > Math.abs(frame[k])) frame[k] = st[k];
      }
      if (isOn !== connected[i]) { connected[i] = isOn; changed = true; }
      if (!isOn) continue;
      anyMask |= m;
      if (recorder) continue;
      const held = binds.filter(b => (m & maskOf(b.combo)) === maskOf(b.combo));
      for (const b of binds) {
        if (!dets[i].has(b.id)) dets[i].set(b.id, new ComboDetector());
        const bigger = held.some(o => o !== b && maskOf(o.combo) !== maskOf(b.combo) && (maskOf(o.combo) & maskOf(b.combo)) === maskOf(b.combo));
        if (dets[i].get(b.id).update(bigger ? 0 : m, now, b.combo, b.holdMs)) b.fire();
      }
    }
    if (now - lastScan >= 2000) lastScan = now;
    if (onFrame && !recorder && connected.some(Boolean)) { try { onFrame(frame); } catch (e) {} }
    if (recorder) {
      const r = recorder.update(anyMask, now);
      if (r) { const res = recResolve; recorder = null; recResolve = null; res(r); }
    }
    if (changed) { status.connected = connected.map((v, i) => v ? i + 1 : 0).filter(Boolean); onStatus && onStatus(status); }
  };
  const timer = setInterval(tick, 20);
  return {
    stop() { clearInterval(timer); },
    record(timeoutMs = 10000) {
      recorder = new ComboRecorder(300);
      return new Promise((resolve, reject) => {
        recResolve = resolve;
        setTimeout(() => { if (recResolve === resolve) { recorder = null; recResolve = null; reject(new Error('No buttons pressed')); } }, timeoutMs);
      });
    },
    // A short nudge you can feel when nothing can be shown: [milliseconds on, off, on, ...]
    async buzz(beats) {
      if (!be.buzz) return; const all = connected.map((c, i) => c ? i : -1).filter(i => i >= 0);
      for (let n = 0; n < beats.length; n++) { for (const i of all) try { be.buzz(i, n % 2 ? 0 : 22000, n % 2 ? 0 : 30000); } catch (e) {} await new Promise(r => setTimeout(r, beats[n])); }
      for (const i of all) try { be.buzz(i, 0, 0); } catch (e) {}
    },
    status: () => status
  };
}

function _setBackendForTest(b) { backend = b; loadError = null; }
module.exports = { _setBackendForTest, BUTTONS, LABELS, label, maskOf, namesOf, ComboDetector, ComboRecorder, start };
