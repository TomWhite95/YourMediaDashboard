'use strict';
// For games that can't be told to let go of the screen: a small file next to the game (d3d9.dll or d3d8.dll, made from overlay/helper/helper.c) that has
// Direct3D open them in a borderless window from the start. Games that only draw in 2D (DirectDraw) get cnc-ddraw by FunkyFr3sh instead, which
// is two files: ddraw.dll, and ddraw.ini with its settings. Only added when you say so, never over a file that is there already, never
// next to anti-cheat, and taken out again when you say so.
const fs = require('fs'), path = require('path'), os = require('os'), crypto = require('crypto'), { spawn } = require('child_process');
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
// 32 or 64: written at the start of every program.
function bits(file) {
  let d = null; try { d = fs.openSync(file, 'r'); const b = Buffer.alloc(4096); fs.readSync(d, b, 0, 4096, 0); const at = b.readUInt32LE(0x3C); if (at > 4000 || b.toString('latin1', at, at + 2) !== 'PE') return 0; return { 0x14C: 32, 0x8664: 64 }[b.readUInt16LE(at + 4)] || 0; } catch (e) { return 0; } finally { if (d !== null) fs.closeSync(d); }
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
// { ok, exe, folder, kind, bits, file, there } or { ok: false, why }
function inspect(pid, guarded = () => false, about = null) {
  if (!about && !load()) return { ok: false, why: 'locked' };
  const a = about || api.about(pid); if (!a) return { ok: false, why: 'admin' };
  const folder = path.dirname(a.exe), kind = drawnBy(a.files), wide = bits(a.exe);
  for (const k of KINDS) if (whose(path.join(folder, k + '.dll')) === 'ours') return { ok: true, there: true, exe: a.exe, folder, kind: k, drawn: kind, bits: wide, file: path.join(folder, k + '.dll') };
  if (guarded(folder) || listed(folder)) return { ok: false, why: 'anticheat', kind, bits: wide, folder, exe: a.exe };
  if (!KINDS.includes(kind)) return { ok: false, why: kind === 'old3d' ? 'older' : 'locked', kind, bits: wide, folder, exe: a.exe };
  if (!wide || kind !== 'd3d9' && wide !== 32) return { ok: false, why: 'locked' };
  const file = path.join(folder, kind + '.dll'), ini = iniOf(file); if (whose(file) || ini && iniWhose(ini) === 'other') return { ok: false, why: 'taken', kind, bits: wide, folder, exe: a.exe };
  return { ok: true, there: false, exe: a.exe, folder, kind, bits: wide, file };
}
const dll = i => path.join(__dirname, 'helper', `${i.kind}-${i.bits}.dll`), sum = b => crypto.createHash('sha256').update(b).digest('hex'), q = s => `'${String(s).replace(/['\u2018\u2019\u201a\u201b]/g, c => c + c)}'`;
// Windows guards some folders. Then it asks you first, in its own window, and only this one file is copied or removed.
function asWindows(script) {
  return new Promise(done => {
    const inner = Buffer.from(script, 'utf16le').toString('base64');
    const p = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command', `try{$p=Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList '-NoProfile','-NonInteractive','-EncodedCommand','${inner}';exit $p.ExitCode}catch{exit 9}`], { windowsHide: true, stdio: 'ignore' });
    const t = setTimeout(() => { try { p.kill(); } catch (e) {} done(false); }, 120000); p.on('error', () => { clearTimeout(t); done(false); }); p.on('exit', c => { clearTimeout(t); done(c === 0); });
  });
}
const barred = e => ['EPERM', 'EACCES', 'EROFS'].includes(e.code);
async function add(i, ask = asWindows) {
  const b = fs.readFileSync(dll(i)), ini = iniOf(i.file), t = ini && fs.readFileSync(path.join(__dirname, 'helper', INI)), good = () => whose(i.file) === 'ours' && (!ini || iniWhose(ini) === 'ours');
  try { if (ini && !iniWhose(ini)) fs.writeFileSync(ini, t, { flag: 'wx' }); fs.writeFileSync(i.file, b, { flag: 'wx' }); return good() ? { ok: true } : { ok: false, why: 'gone' }; }
  catch (e) {
    if (e.code === 'EEXIST') return { ok: false, why: 'taken' }; if (!barred(e)) return { ok: false, why: 'refused' };
    const tmp = path.join(os.tmpdir(), `your-overlay-helper-${process.pid}.dll`); fs.writeFileSync(tmp, b); if (ini) fs.writeFileSync(tmp + '.ini', t);
    try { await ask(`$ErrorActionPreference='Stop';$f=${q(tmp)};$t=${q(i.file)};if(Test-Path -LiteralPath $t){exit 3};$b=[IO.File]::ReadAllBytes($f);$h=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($b)) -replace '-','').ToLower();if($h -ne '${sum(b)}'){exit 4};[IO.File]::WriteAllBytes($t,$b)${ini ? `;$i=${q(ini)};if(-not(Test-Path -LiteralPath $i)){Copy-Item -LiteralPath ${q(tmp + '.ini')} -Destination $i}` : ''}`); } finally { for (const f of [tmp, tmp + '.ini']) try { fs.unlinkSync(f); } catch (e2) {} }
    return good() ? { ok: true } : { ok: false, why: 'refused' };
  }
}
// Only a file of ours. While the game runs Windows keeps it: 'busy', and it's tried again once the game has gone.
async function remove(file, ask = null) {
  const w = whose(file); if (!w) return 'gone'; if (w !== 'ours' || !KINDS.includes(path.basename(file, '.dll').toLowerCase())) return 'other';
  const ini = iniOf(file), too = ini && iniWhose(ini) === 'ours' ? ini : '';
  try { fs.unlinkSync(file); if (too) fs.unlinkSync(too); return 'gone'; } catch (e) { if (!ask) return 'busy'; await ask(`$ErrorActionPreference='Stop';foreach($f in ${[file, too].filter(Boolean).map(q).join(',')}){if(Test-Path -LiteralPath $f){Remove-Item -LiteralPath $f}}`); return whose(file) ? 'busy' : 'gone'; }
}
module.exports = { inspect, add, remove, whose, bits, drawnBy, listed, asWindows, KINDS };
