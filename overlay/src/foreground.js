'use strict';
// Which app is in front, and is it full-screen (including borderless)? Windows only, via user32/kernel32.
// Elsewhere it reports "unavailable" and the badge simply stays visible.

let api = null, loadError = null;
function load() {
  if (api || loadError) return api;
  if (process.platform !== 'win32') { loadError = 'Game detection needs Windows.'; return null; }
  try {
    const koffi = require('koffi');
    const user32 = koffi.load('user32.dll'), kernel32 = koffi.load('kernel32.dll');
    const RECT = koffi.struct('GSO_RECT', { left: 'int32', top: 'int32', right: 'int32', bottom: 'int32' });
    const MONITORINFO = koffi.struct('GSO_MONITORINFO', { cbSize: 'uint32', rcMonitor: RECT, rcWork: RECT, dwFlags: 'uint32' });
    const HWND = koffi.pointer('GSO_HWND', koffi.opaque());
    const GetForegroundWindow = user32.func('GSO_HWND __stdcall GetForegroundWindow()');
    const GetWindowRect = user32.func('int __stdcall GetWindowRect(GSO_HWND hWnd, _Out_ GSO_RECT *lpRect)');
    const MonitorFromWindow = user32.func('void * __stdcall MonitorFromWindow(GSO_HWND hwnd, uint32 dwFlags)');
    const GetMonitorInfoW = user32.func('int __stdcall GetMonitorInfoW(void *hMonitor, _Inout_ GSO_MONITORINFO *lpmi)');
    const GetWindowThreadProcessId = user32.func('uint32 __stdcall GetWindowThreadProcessId(GSO_HWND hWnd, _Out_ uint32 *lpdwProcessId)');
    const GetClassNameW = user32.func('int __stdcall GetClassNameW(GSO_HWND hWnd, _Out_ uint16 *lpClassName, int nMaxCount)');
    const GetWindowTextW = user32.func('int __stdcall GetWindowTextW(GSO_HWND hWnd, _Out_ uint16 *lpString, int nMaxCount)');
    const OpenProcess = kernel32.func('void * __stdcall OpenProcess(uint32 dwDesiredAccess, int bInheritHandle, uint32 dwProcessId)');
    const QueryFullProcessImageNameW = kernel32.func('int __stdcall QueryFullProcessImageNameW(void *hProcess, uint32 dwFlags, _Out_ uint16 *lpExeName, _Inout_ uint32 *lpdwSize)');
    const CloseHandle = kernel32.func('int __stdcall CloseHandle(void *hObject)');
    const SetForegroundWindow = user32.func('int __stdcall SetForegroundWindow(GSO_HWND hWnd)');
    const bringFront = user32.func('int __stdcall SetForegroundWindow(uintptr_t h)');
    const IsWindow = user32.func('int __stdcall IsWindow(GSO_HWND hWnd)');
    const IsIconic = user32.func('int __stdcall IsIconic(GSO_HWND hWnd)');
    const ShowWindow = user32.func('int __stdcall ShowWindow(GSO_HWND hWnd, int nCmdShow)');
    const keybd_event = user32.func('void __stdcall keybd_event(uint8 bVk, uint8 bScan, uint32 dwFlags, uintptr_t dwExtraInfo)');
    const ntdll = koffi.load('ntdll.dll');
    const NtSuspendProcess = ntdll.func('int32 __stdcall NtSuspendProcess(void *ProcessHandle)');
    const NtResumeProcess = ntdll.func('int32 __stdcall NtResumeProcess(void *ProcessHandle)');
    const withProc = (pid, fn) => { const h = OpenProcess(0x0800 /* PROCESS_SUSPEND_RESUME */, 0, pid); if (!h) return false; try { return fn(h) === 0; } finally { CloseHandle(h); } };
    const SKIP_CLASSES = new Set(['Progman', 'WorkerW', 'Shell_TrayWnd', 'Shell_SecondaryTrayWnd']);
    const exeCache = new Map();
    const exeOf = pid => {
      const known = exeCache.get(pid); if (known && Date.now() - known.at < 60000) return known.name; // Windows hands numbers out again
      let name = '';
      const h = OpenProcess(0x1000 /* PROCESS_QUERY_LIMITED_INFORMATION */, 0, pid);
      if (h) {
        const buf = new Uint16Array(1024), size = [1024];
        if (QueryFullProcessImageNameW(h, 0, buf, size)) name = String.fromCharCode(...buf.subarray(0, size[0])).split('\\').pop().toLowerCase();
        CloseHandle(h);
      }
      if (exeCache.size > 200) exeCache.clear();
      exeCache.set(pid, { name, at: Date.now() });
      return name;
    };
    api = {
      // Freeze / unfreeze a game process while the overlay is open (so controller presses can't reach it).
      suspend(pid) { try { return withProc(pid, NtSuspendProcess); } catch (e) { return false; } },
      resume(pid) { try { return withProc(pid, NtResumeProcess); } catch (e) { return false; } },
      // One of our own windows, by its number. Windows holds on to a game in front; a tap of Alt lifts that.
      front(n) { try { if (bringFront(n)) return true; keybd_event(0x12, 0, 0, 0); keybd_event(0x12, 0, 2, 0); return !!bringFront(n); } catch (e) { return false; } },
      // Hand keyboard/mouse focus back to a window (the game) after the overlay closes.
      focus(h) {
        try {
          if (!h || !IsWindow(h)) return false;
          if (IsIconic(h)) ShowWindow(h, 9 /* SW_RESTORE */);
          let ok = SetForegroundWindow(h);
          if (!ok) { keybd_event(0x12, 0, 0, 0); keybd_event(0x12, 0, 2, 0); ok = SetForegroundWindow(h); } // Alt tap lifts Windows' focus lock
          return !!ok;
        } catch (e) { return false; }
      },
      read() {
        const hwnd = GetForegroundWindow();
        if (!hwnd) return { fullscreen: false, exe: '', pid: 0, h: null };
        const cls = new Uint16Array(256), n = GetClassNameW(hwnd, cls, 256);
        const klass = String.fromCharCode(...cls.subarray(0, Math.max(0, n)));
        const pidOut = [0]; GetWindowThreadProcessId(hwnd, pidOut);
        const pid = pidOut[0];
        if (SKIP_CLASSES.has(klass)) return { fullscreen: false, exe: 'desktop', pid, h: hwnd };
        const exe = exeOf(pid);
        const r = {}; GetWindowRect(hwnd, r);
        const mi = { cbSize: koffi.sizeof(MONITORINFO), rcMonitor: {}, rcWork: {}, dwFlags: 0 };
        let full = false;
        const mon = MonitorFromWindow(hwnd, 2 /* MONITOR_DEFAULTTONEAREST */);
        if (mon && GetMonitorInfoW(mon, mi)) {
          const m = mi.rcMonitor;
          full = r.left <= m.left && r.top <= m.top && r.right >= m.right && r.bottom >= m.bottom;
        }
        return { fullscreen: full && exe !== 'explorer.exe', exe, pid, klass, h: hwnd };
      },
      // The words in a window's title bar: often the game's own name.
      title(h) {
        try { const buf = new Uint16Array(256), n = GetWindowTextW(h, buf, 256); return String.fromCharCode(...buf.subarray(0, Math.max(0, n))); } catch (e) { return ''; }
      }
    };
  } catch (e) { loadError = 'Game detection failed to load: ' + e.message; }
  return api;
}

function start(onChange, ownPids) {
  const a = load();
  if (!a) return { available: false, error: loadError, stop() {}, current: () => null, foreground: () => null, lastExternal: () => null, focusWindow: () => false, suspend: null, resume: null };
  let last = '';
  let cur = { fullscreen: false, exe: '', pid: 0 };
  let external = null; // the most recent window in front that isn't ours (normally the game)
  const tick = () => {
    try {
      const r = a.read();
      if (ownPids().includes(r.pid)) return; // our own badge/overlay/settings in front: keep the previous state
      cur = r;
      if (r.h && r.exe !== 'desktop') external = { h: r.h, pid: r.pid, exe: r.exe };
      const sig = r.fullscreen + '|' + r.exe;
      if (sig !== last) { last = sig; onChange(r); }
    } catch (e) { /* ignore a failed read */ }
  };
  const t = setInterval(tick, 800); tick();
  return {
    available: true, error: null, stop() { clearInterval(t); }, current: () => cur,
    foreground: () => { try { return a.read(); } catch (e) { return null; } },
    lastExternal: () => external,
    title: () => cur.h ? a.title(cur.h) : '',
    focusWindow: h => a.focus(h),
    front: n => a.front(n),
    suspend: pid => a.suspend(pid),
    resume: pid => a.resume(pid)
  };
}

// Resume a process left frozen by an earlier run (e.g. the app was force-closed while a game was frozen).
function resumeOnce(pid) { const a = load(); return a ? a.resume(pid) : false; }
module.exports = { start, load, resumeOnce };
