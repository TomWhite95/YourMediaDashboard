'use strict';
// What a game draws with, which says whether it can be asked to let go of the screen. Until 6.3 a small file could be put next to old games
// (d3d9.dll, d3d8.dll, or ddraw.dll with ddraw.ini). It kept some from starting, so nothing is added any more, and what's still there is taken out.
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const MARK = Buffer.from('YourOverlayBorderlessHelper'), KINDS = ['d3d9', 'd3d8', 'ddraw'], INI = 'ddraw.ini', MINE = '; Put here by Your Overlay';
let api = null, failed = false;
function load() {
  if (api || failed || process.platform !== 'win32') return api;
  try {
    const koffi = require('koffi'), k = koffi.load('kernel32.dll');
    const f = {
      open: k.func('void * __stdcall OpenProcess(uint32 a, int i, uint32 pid)'), close: k.func('int __stdcall CloseHandle(void *h)'),
      image: k.func('int __stdcall QueryFullProcessImageNameW(void *h, uint32 f, _Out_ uint16 *n, _Inout_ uint32 *z)'),
      list: k.func('int __stdcall K32EnumProcessModulesEx(void *h, _Out_ uint64 *m, uint32 size, _Out_ uint32 *need, uint32 which)'),
      name: k.func('uint32 __stdcall K32GetModuleFileNameExW(void *h, uint64 m, _Out_ uint16 *n, uint32 size)')
    };
    api = {
      // The program's own file, and the files it has loaded: which Direct3D it uses shows in those.
      about(pid) {
        const h = f.open(0x1000, 0, pid); if (!h) return null; const b = new Uint16Array(1024), z = [1024], ok = f.image(h, 0, b, z); f.close(h); if (!ok) return null;
        const out = { exe: String.fromCharCode(...b.subarray(0, z[0])), files: [] }, r = f.open(0x0410, 0, pid);
        if (r) { try { const m = new BigUint64Array(1024), need = [0]; if (f.list(r, m, m.byteLength, need, 3)) for (let i = 0; i < Math.min(m.length, need[0] / 8); i++) { const n = new Uint16Array(520), len = f.name(r, m[i], n, 520); if (len) out.files.push(String.fromCharCode(...n.subarray(0, len))); } } finally { f.close(r); } }
        return out;
      }
    };
  } catch (e) { failed = true; }
  return api;
}
// What draws the picture. Windows' own copies count, also when Steam or a driver loads more next to them.
function drawnBy(files) {
  const has = n => files.some(x => path.win32.basename(x).toLowerCase() === n + '.dll');
  return has('d3d8') ? 'd3d8' : has('d3d9') ? 'd3d9' : has('d3dim') || has('d3dim700') || has('d3dimm') ? 'old3d' : has('ddraw') && !has('opengl32') ? 'ddraw' : has('d3d11') || has('d3d12') || has('d3d10') ? 'new' : has('opengl32') ? 'gl' : '';
}
function whose(file) { try { const s = fs.statSync(file); return s.size < 900000 && fs.readFileSync(file).includes(MARK) ? 'ours' : 'other'; } catch (e) { return e.code === 'ENOENT' ? '' : 'other'; } }
// The settings file that goes with ddraw.dll. It may have been changed since: its first line says it came from here.
const iniOf = file => path.basename(file).toLowerCase() === 'ddraw.dll' ? path.join(path.dirname(file), INI) : '';
const iniWhose = file => { try { return fs.readFileSync(file, 'latin1').startsWith(MINE) ? 'ours' : 'other'; } catch (e) { return e.code === 'ENOENT' ? '' : 'other'; } };
const plain = s => String(s || '').normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, '').toLowerCase();
let known = null;
function listed(folder) { // games with any anti-cheat, also the kind that only looks at online play
  if (!known) { try { known = new Set(JSON.parse(fs.readFileSync(path.join(__dirname, 'anticheat.json'), 'utf8')).games.map(g => plain(g[0])).filter(x => x.length > 2)); } catch (e) { known = new Set(); } }
  return folder.split(/[\\/]/).slice(-4).some(p => known.has(plain(p)));
}
// { exe, folder, why }: why it won't let go is 'older' (early 3D), 'flat' (2D), 'locked', 'anticheat' or 'admin'
function inspect(pid, guarded = () => false, about = null) {
  if (!about && !load()) return { why: 'locked' };
  const a = about || api.about(pid); if (!a) return { why: 'admin' };
  const folder = path.dirname(a.exe), kind = drawnBy(a.files);
  const why = guarded(folder) || listed(folder) ? 'anticheat' : kind === 'old3d' ? 'older' : kind === 'ddraw' ? 'flat' : 'locked';
  return { why, exe: a.exe, folder };
}
const q = s => `'${String(s).replace(/['\u2018\u2019\u201a\u201b]/g, c => c + c)}'`;
// Windows guards some folders. Then it asks you first, in its own window, and only this one file is removed.
function asWindows(script) {
  return new Promise(done => {
    const inner = Buffer.from(script, 'utf16le').toString('base64');
    const p = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command', `try{$p=Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList '-NoProfile','-NonInteractive','-EncodedCommand','${inner}';exit $p.ExitCode}catch{exit 9}`], { windowsHide: true, stdio: 'ignore' });
    const t = setTimeout(() => { try { p.kill(); } catch (e) {} done(false); }, 120000); p.on('error', () => { clearTimeout(t); done(false); }); p.on('exit', c => { clearTimeout(t); done(c === 0); });
  });
}
// Only a file of ours. While the game runs Windows keeps it: 'busy', and it's tried again once the game has gone.
async function remove(file, ask = null) {
  const w = whose(file); if (!w) return 'gone'; if (w !== 'ours' || !KINDS.includes(path.basename(file, '.dll').toLowerCase())) return 'other';
  const ini = iniOf(file), too = ini && iniWhose(ini) === 'ours' ? ini : '';
  try { fs.unlinkSync(file); if (too) fs.unlinkSync(too); return 'gone'; } catch (e) { if (!ask) return 'busy'; await ask(`$ErrorActionPreference='Stop';foreach($f in ${[file, too].filter(Boolean).map(q).join(',')}){if(Test-Path -LiteralPath $f){Remove-Item -LiteralPath $f}}`); return whose(file) ? 'busy' : 'gone'; }
}
module.exports = { inspect, remove, whose, drawnBy, listed, asWindows, KINDS };
