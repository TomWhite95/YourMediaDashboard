/* Your Overlay's borderless helper. Sits next to a game as d3d9.dll or d3d8.dll, hands everything on to Windows' own, and changes one
   thing: a game that asks for the whole screen gets a borderless window over the whole monitor. Remove the file and it's gone. */
#define WIN32_LEAN_AND_MEAN
#define CINTERFACE
#define COBJMACROS
#include <windows.h>
#include <windowsx.h>
#ifdef YDX8
#include <d3d8.h>
#define D3D IDirect3D8
#define DEV IDirect3DDevice8
#define SWP_ IDirect3DSwapChain8
#define FMT16(f) ((f) != D3DFMT_A8R8G8B8 && (f) != D3DFMT_X8R8G8B8)
#define SELF "d3d8.dll"
#else
#include <d3d9.h>
#define D3D IDirect3D9
#define DEV IDirect3DDevice9
#define SWP_ IDirect3DSwapChain9
#define FMT16(f) ((f) != D3DFMT_A8R8G8B8 && (f) != D3DFMT_X8R8G8B8 && (f) != D3DFMT_A2R10G10B10)
#define SELF "d3d9.dll"
#endif
#define OUT_ __declspec(dllexport)
OUT_ const char YourOverlayHelper[] = "YourOverlayBorderlessHelper 1";

static HMODULE me, real; static HWND win; static WNDPROC was; static int gw, gh, on, scaled, copies, dead; static RECT mon, pic; /* pic: where the picture goes, inside the window */
static HMODULE lib(void) {
  if (!real) { WCHAR p[MAX_PATH + 16]; UINT n = GetSystemDirectoryW(p, MAX_PATH); p[n] = L'\\';
    const char *s = SELF; int i = 0; for (; s[i]; i++) p[n + 1 + i] = s[i]; p[n + 1 + i] = 0; real = LoadLibraryW(p); }
  return real;
}
static void *fn(const char *n) { HMODULE m = lib(); return m ? (void *)GetProcAddress(m, n) : 0; }

/* ---- swapping one entry in a table of functions, remembering what was there */
typedef struct { void **slot; void *old, *mine; } Hook; static Hook hooks[64]; static int nhooks;
static void put(void **slot, void *v) { DWORD o; if (VirtualProtect(slot, sizeof *slot, PAGE_READWRITE, &o)) { *slot = v; VirtualProtect(slot, sizeof *slot, o, &o); } }
static void hook(void **slot, void *mine) {
  for (int i = 0; i < nhooks; i++) if (hooks[i].slot == slot) { if (*slot != mine) { hooks[i].old = *slot; put(slot, mine); } return; }
  if (*slot == mine || nhooks == 64) return;
  hooks[nhooks].slot = slot; hooks[nhooks].old = *slot; hooks[nhooks].mine = mine; nhooks++; put(slot, mine);
}
static void *old(void **slot) { for (int i = 0; i < nhooks; i++) if (hooks[i].slot == slot) return hooks[i].old; return 0; }
#define HOOK(o, m, f) hook((void **)&(o)->lpVtbl->m, (void *)(f))
#define OLD(o, m) ((typeof((o)->lpVtbl->m))old((void **)&(o)->lpVtbl->m))

/* ---- places: the game thinks in its own size, the monitor has another */
static int sx(int x) { return MulDiv(x, pic.right - pic.left, gw) + pic.left + mon.left; }
static int sy(int y) { return MulDiv(y, pic.bottom - pic.top, gh) + pic.top + mon.top; }
static int lim(int v, int m) { return v < 0 ? 0 : v >= m ? m - 1 : v; }
static int gx(int x) { return lim(MulDiv(x - mon.left - pic.left, gw, pic.right - pic.left), gw); }
static int gy(int y) { return lim(MulDiv(y - mon.top - pic.top, gh, pic.bottom - pic.top), gh); }
static BOOL mine(HWND h) { return on && scaled && h == win; }

static BOOL WINAPI my_GetCursorPos(POINT *p) { BOOL r = GetCursorPos(p); if (r && on && scaled) { p->x = gx(p->x); p->y = gy(p->y); } return r; }
static BOOL WINAPI my_SetCursorPos(int x, int y) { return on && scaled ? SetCursorPos(sx(x), sy(y)) : SetCursorPos(x, y); }
static BOOL WINAPI my_ScreenToClient(HWND h, POINT *p) { return mine(h) ? TRUE : ScreenToClient(h, p); }
static BOOL WINAPI my_ClientToScreen(HWND h, POINT *p) { return mine(h) ? TRUE : ClientToScreen(h, p); }
static BOOL WINAPI my_GetClientRect(HWND h, RECT *r) { return mine(h) && r ? SetRect(r, 0, 0, gw, gh) : GetClientRect(h, r); }
static BOOL WINAPI my_GetWindowRect(HWND h, RECT *r) { return mine(h) && r ? SetRect(r, 0, 0, gw, gh) : GetWindowRect(h, r); }
static BOOL WINAPI my_ClipCursor(const RECT *r) { if (r && on && scaled) { RECT c = { sx(r->left), sy(r->top), sx(r->right), sy(r->bottom) }; return ClipCursor(&c); } return ClipCursor(r); }
static int WINAPI my_GetSystemMetrics(int i) { if (on && scaled) { if (i == SM_CXSCREEN) return gw; if (i == SM_CYSCREEN) return gh; } return GetSystemMetrics(i); }
/* the monitor stays as it is, whatever the game asks */
static LONG WINAPI my_CDSA(DEVMODEA *m, DWORD f) { (void)m; (void)f; return DISP_CHANGE_SUCCESSFUL; }
static LONG WINAPI my_CDSW(DEVMODEW *m, DWORD f) { (void)m; (void)f; return DISP_CHANGE_SUCCESSFUL; }
static LONG WINAPI my_CDSEA(LPCSTR d, DEVMODEA *m, HWND h, DWORD f, LPVOID p) { (void)d; (void)m; (void)h; (void)f; (void)p; return DISP_CHANGE_SUCCESSFUL; }
static LONG WINAPI my_CDSEW(LPCWSTR d, DEVMODEW *m, HWND h, DWORD f, LPVOID p) { (void)d; (void)m; (void)h; (void)f; (void)p; return DISP_CHANGE_SUCCESSFUL; }
static const struct { const char *n; void *f; } swaps[] = {
  { "GetCursorPos", my_GetCursorPos }, { "SetCursorPos", my_SetCursorPos }, { "ScreenToClient", my_ScreenToClient }, { "ClientToScreen", my_ClientToScreen },
  { "GetClientRect", my_GetClientRect }, { "GetWindowRect", my_GetWindowRect }, { "ClipCursor", my_ClipCursor }, { "GetSystemMetrics", my_GetSystemMetrics },
  { "ChangeDisplaySettingsA", my_CDSA }, { "ChangeDisplaySettingsW", my_CDSW }, { "ChangeDisplaySettingsExA", my_CDSEA }, { "ChangeDisplaySettingsExW", my_CDSEW } };

/* only the game's own program and the parts that sit in its folder: what they call, not Windows itself */
static void imports(HMODULE m) {
  BYTE *b = (BYTE *)m; IMAGE_DOS_HEADER *d = (void *)b; if (d->e_magic != IMAGE_DOS_SIGNATURE) return;
  IMAGE_NT_HEADERS *n = (void *)(b + d->e_lfanew); if (n->Signature != IMAGE_NT_SIGNATURE) return;
  IMAGE_DATA_DIRECTORY dir = n->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT]; if (!dir.VirtualAddress || !dir.Size) return;
  HMODULE u = GetModuleHandleA("user32.dll");
  for (IMAGE_IMPORT_DESCRIPTOR *i = (void *)(b + dir.VirtualAddress); i->Name && i->FirstThunk; i++) {
    if (lstrcmpiA((char *)b + i->Name, "user32.dll")) continue;
    IMAGE_THUNK_DATA *names = i->OriginalFirstThunk ? (void *)(b + i->OriginalFirstThunk) : 0;
    for (void **t = (void **)(b + i->FirstThunk); *t; t++) {
      const char *name = names && names->u1.AddressOfData && !IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) ? (const char *)((IMAGE_IMPORT_BY_NAME *)(b + names->u1.AddressOfData))->Name : 0;
      for (unsigned k = 0; k < sizeof swaps / sizeof *swaps; k++) if (name ? !lstrcmpA(name, swaps[k].n) : *t == (void *)GetProcAddress(u, swaps[k].n)) { if (*t != swaps[k].f) put(t, swaps[k].f); break; }
      if (names) names++;
    }
  }
}
#include <tlhelp32.h>
static void imports_all(void) {
  WCHAR home[MAX_PATH]; DWORD n = GetModuleFileNameW(0, home, MAX_PATH); if (!n || n >= MAX_PATH) return; while (n && home[n - 1] != L'\\') n--;
  HANDLE s = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, 0); if (s == INVALID_HANDLE_VALUE) return;
  MODULEENTRY32W e; e.dwSize = sizeof e;
  if (Module32FirstW(s, &e)) do if (e.hModule != me && e.hModule != real && CompareStringW(LOCALE_INVARIANT, NORM_IGNORECASE, e.szExePath, n, home, n) == CSTR_EQUAL) imports(e.hModule); while (Module32NextW(s, &e));
  CloseHandle(s);
}

/* ---- the window */
static void bars(HDC dc) {
  RECT c; GetClientRect(win, &c); HBRUSH b = GetStockObject(BLACK_BRUSH); RECT r;
  if (pic.left > 0) { r = c; r.right = pic.left; FillRect(dc, &r, b); r = c; r.left = pic.right; FillRect(dc, &r, b); }
  if (pic.top > 0) { r = c; r.bottom = pic.top; FillRect(dc, &r, b); r = c; r.top = pic.bottom; FillRect(dc, &r, b); }
}
#define NOFRAME (WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU | WS_MAXIMIZE)
#define NOEDGE (WS_EX_DLGMODALFRAME | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE | WS_EX_WINDOWEDGE | WS_EX_TOPMOST)
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  if (on && h == win) {
    if (m == WM_WINDOWPOSCHANGING) { WINDOWPOS *p = (void *)l;
      if (!IsIconic(h) && !(p->flags & SWP_HIDEWINDOW) && p->x > -30000) { p->x = mon.left; p->y = mon.top; p->cx = mon.right - mon.left; p->cy = mon.bottom - mon.top; }
      if (p->hwndInsertAfter == HWND_TOPMOST) p->hwndInsertAfter = HWND_NOTOPMOST; }
    else if (m == WM_STYLECHANGING) { STYLESTRUCT *s = (void *)l; if ((int)w == GWL_STYLE) s->styleNew = (s->styleNew & ~NOFRAME) | WS_POPUP; else s->styleNew &= ~(NOEDGE & ~WS_EX_TOPMOST); }
    else if (m == WM_GETMINMAXINFO) { MINMAXINFO *i = (void *)l; i->ptMaxTrackSize.x = mon.right - mon.left + 64; i->ptMaxTrackSize.y = mon.bottom - mon.top + 64; return 0; }
    else if (m == WM_ERASEBKGND) { bars((HDC)w); return 1; }
    else if (scaled) {
      if (m == WM_SIZE && w != SIZE_MINIMIZED) l = MAKELPARAM(gw, gh);
      else if (m == WM_MOVE) l = 0;
      else if (m >= WM_MOUSEFIRST && m <= WM_XBUTTONDBLCLK && m != WM_MOUSEWHEEL && m != 0x20E) l = MAKELPARAM(gx(GET_X_LPARAM(l) + mon.left), gy(GET_Y_LPARAM(l) + mon.top));
      else if (m == WM_MOUSEWHEEL) l = MAKELPARAM(gx(GET_X_LPARAM(l)), gy(GET_Y_LPARAM(l)));
    }
  }
  if (m == WM_NCDESTROY && h == win) { WNDPROC o = was; SetWindowLongPtrA(h, GWLP_WNDPROC, (LONG_PTR)o); win = 0; was = 0; on = 0; return CallWindowProcA(o, h, m, w, l); }
  return IsWindowUnicode(h) ? CallWindowProcW(was, h, m, w, l) : CallWindowProcA(was, h, m, w, l);
}
static void cover(HWND h, int w, int hi) {
  if (!h || GetWindowLongPtrA(h, GWL_STYLE) & WS_CHILD) return;
  int mw = mon.right - mon.left, mh = mon.bottom - mon.top, ow = gw, oh = gh; gw = w > 0 ? w : mw; gh = hi > 0 ? hi : mh; scaled = gw != mw || gh != mh;
  SetRect(&pic, 0, 0, mw, mh);
  if (copies) { /* the picture keeps its shape, with black beside or above it */
    if ((LONGLONG)gw * mh < (LONGLONG)gh * mw) { int pw = MulDiv(gw, mh, gh); pic.left = (mw - pw) / 2; pic.right = pic.left + pw; }
    else { int ph = MulDiv(gh, mw, gw); pic.top = (mh - ph) / 2; pic.bottom = pic.top + ph; } }
  if (win && win != h && was && IsWindow(win)) SetWindowLongPtrA(win, GWLP_WNDPROC, (LONG_PTR)was);
  if (win != h) { win = h; was = (WNDPROC)(IsWindowUnicode(h) ? SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)proc) : SetWindowLongPtrA(h, GWLP_WNDPROC, (LONG_PTR)proc)); }
  on = 1; imports_all();
  if (GetMenu(h)) SetMenu(h, 0);
  SetWindowLongPtrA(h, GWL_STYLE, (GetWindowLongPtrA(h, GWL_STYLE) & ~NOFRAME) | WS_POPUP | WS_VISIBLE);
  SetWindowLongPtrA(h, GWL_EXSTYLE, GetWindowLongPtrA(h, GWL_EXSTYLE) & ~NOEDGE);
  SetWindowPos(h, HWND_NOTOPMOST, mon.left, mon.top, mw, mh, SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOACTIVATE);
  if (gw != ow || gh != oh) PostMessageA(h, WM_SIZE, SIZE_RESTORED, MAKELPARAM(gw, gh)); /* as it would hear when the screen itself changed */
  InvalidateRect(h, 0, TRUE);
}

/* ---- Direct3D */
static void monitor_of(HMONITOR m) { MONITORINFO i; i.cbSize = sizeof i; if (m && GetMonitorInfoA(m, &i)) mon = i.rcMonitor; else SetRect(&mon, 0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)); }
/* the whole screen becomes a window, with what Direct3D allows in one */
static void windowed(D3DPRESENT_PARAMETERS *p, D3DFORMAT desk) {
  p->Windowed = TRUE; p->FullScreen_RefreshRateInHz = 0;
  if (FMT16(p->BackBufferFormat)) p->BackBufferFormat = desk;
  LONGLONG a = (LONGLONG)p->BackBufferWidth * (mon.bottom - mon.top) - (LONGLONG)p->BackBufferHeight * (mon.right - mon.left); if (a < 0) a = -a;
  copies = a > (LONGLONG)p->BackBufferHeight * (mon.right - mon.left) / 100 && p->MultiSampleType == D3DMULTISAMPLE_NONE && p->BackBufferWidth;
#ifdef YDX8
  p->FullScreen_PresentationInterval = 0; p->SwapEffect = p->MultiSampleType ? D3DSWAPEFFECT_DISCARD : copies ? D3DSWAPEFFECT_COPY_VSYNC : p->SwapEffect;
  if (copies) p->BackBufferCount = 1;
#else
  if (p->PresentationInterval != D3DPRESENT_INTERVAL_IMMEDIATE && p->PresentationInterval != D3DPRESENT_INTERVAL_DEFAULT) p->PresentationInterval = D3DPRESENT_INTERVAL_ONE;
  if (copies) { p->SwapEffect = D3DSWAPEFFECT_COPY; p->BackBufferCount = 1; } else if (p->SwapEffect > D3DSWAPEFFECT_COPY) p->SwapEffect = D3DSWAPEFFECT_DISCARD;
#endif
}
static void tell(D3DPRESENT_PARAMETERS *to, const D3DPRESENT_PARAMETERS *p) { to->BackBufferWidth = p->BackBufferWidth; to->BackBufferHeight = p->BackBufferHeight; to->BackBufferCount = p->BackBufferCount; }
static void device(DEV *d);
static HWND focus; static D3DFORMAT desk = D3DFMT_X8R8G8B8;
static HRESULT STDMETHODCALLTYPE my_Reset(DEV *d, D3DPRESENT_PARAMETERS *p) {
  typeof(d->lpVtbl->Reset) o = OLD(d, Reset); HRESULT r;
  if (!p || p->Windowed || dead) { if (p && p->Windowed) on = 0; r = o(d, p); device(d); return r; }
  D3DPRESENT_PARAMETERS q = *p; windowed(&q, desk); r = o(d, &q);
  if (SUCCEEDED(r)) { tell(p, &q); cover(q.hDeviceWindow ? q.hDeviceWindow : focus, q.BackBufferWidth, q.BackBufferHeight); }
  device(d); return r;
}
static void tidy(void) { static unsigned n; if (copies && win && !(n++ % 90)) { HDC dc = GetDC(win); if (dc) { bars(dc); ReleaseDC(win, dc); } } }
static HRESULT STDMETHODCALLTYPE my_Present(DEV *d, const RECT *s, const RECT *t, HWND h, const RGNDATA *g) {
  typeof(d->lpVtbl->Present) o = OLD(d, Present); if (on && copies && !t && (!h || h == win)) { tidy(); HRESULT r = o(d, s, &pic, h, g); device(d); return r; }
  HRESULT r = o(d, s, t, h, g); device(d); return r;
}
static HRESULT STDMETHODCALLTYPE my_Additional(DEV *d, D3DPRESENT_PARAMETERS *p, SWP_ **c) {
  if (p && !p->Windowed) { D3DPRESENT_PARAMETERS q = *p; int k = copies; windowed(&q, desk); copies = k; return OLD(d, CreateAdditionalSwapChain)(d, &q, c); }
  return OLD(d, CreateAdditionalSwapChain)(d, p, c);
}
static void STDMETHODCALLTYPE my_CursorAt(DEV *d, int x, int y, DWORD f) { if (on) { x = sx(x); y = sy(y); } OLD(d, SetCursorPosition)(d, x, y, f); }
#ifndef YDX8
static HRESULT STDMETHODCALLTYPE my_ChainPresent(SWP_ *c, const RECT *s, const RECT *t, HWND h, const RGNDATA *g, DWORD f) {
  if (on && copies && !t && (!h || h == win)) { tidy(); t = &pic; } return OLD(c, Present)(c, s, t, h, g, f);
}
static HRESULT STDMETHODCALLTYPE my_ResetEx(IDirect3DDevice9Ex *d, D3DPRESENT_PARAMETERS *p, D3DDISPLAYMODEEX *m) {
  typeof(d->lpVtbl->ResetEx) o = OLD(d, ResetEx); if (!p || p->Windowed || dead) { if (p && p->Windowed) on = 0; return o(d, p, m); }
  D3DPRESENT_PARAMETERS q = *p; windowed(&q, desk); HRESULT r = o(d, &q, 0); if (SUCCEEDED(r)) { tell(p, &q); cover(q.hDeviceWindow ? q.hDeviceWindow : focus, q.BackBufferWidth, q.BackBufferHeight); } return r;
}
static HRESULT STDMETHODCALLTYPE my_PresentEx(IDirect3DDevice9Ex *d, const RECT *s, const RECT *t, HWND h, const RGNDATA *g, DWORD f) {
  if (on && copies && !t && (!h || h == win)) { tidy(); t = &pic; } return OLD(d, PresentEx)(d, s, t, h, g, f);
}
#endif
static void device(DEV *d) { HOOK(d, Reset, my_Reset); HOOK(d, Present, my_Present); HOOK(d, CreateAdditionalSwapChain, my_Additional); HOOK(d, SetCursorPosition, my_CursorAt); }
static void device_new(DEV *d) {
  device(d);
#ifndef YDX8
  SWP_ *c = 0; if (SUCCEEDED(IDirect3DDevice9_GetSwapChain(d, 0, &c)) && c) { HOOK(c, Present, my_ChainPresent); IDirect3DSwapChain9_Release(c); }
#endif
}
static void before(D3D *x, UINT a, HWND f) {
  D3DDISPLAYMODE m; focus = f;
#ifdef YDX8
  if (SUCCEEDED(IDirect3D8_GetAdapterDisplayMode(x, a, &m))) desk = m.Format; monitor_of(IDirect3D8_GetAdapterMonitor(x, a));
#else
  if (SUCCEEDED(IDirect3D9_GetAdapterDisplayMode(x, a, &m))) desk = m.Format; monitor_of(IDirect3D9_GetAdapterMonitor(x, a));
#endif
}
static HRESULT STDMETHODCALLTYPE my_CreateDevice(D3D *x, UINT a, D3DDEVTYPE t, HWND f, DWORD b, D3DPRESENT_PARAMETERS *p, DEV **d) {
  typeof(x->lpVtbl->CreateDevice) o = OLD(x, CreateDevice); HRESULT r;
  if (!p || !d) return o(x, a, t, f, b, p, d);
  before(x, a, f);
  if (p->Windowed) { r = o(x, a, t, f, b, p, d); if (SUCCEEDED(r) && *d) device_new(*d); return r; } /* it may still ask for the whole screen later */
  D3DPRESENT_PARAMETERS q = *p; windowed(&q, desk);
#ifndef YDX8
  b &= ~D3DCREATE_ADAPTERGROUP_DEVICE;
#endif
  r = o(x, a, t, f, b, &q, d);
  if (FAILED(r)) { dead = 1; copies = 0; return o(x, a, t, f, b, p, d); } /* not this one: exactly what it asked for */
  dead = 0; tell(p, &q); device_new(*d); cover(q.hDeviceWindow ? q.hDeviceWindow : f, q.BackBufferWidth, q.BackBufferHeight); return r;
}

#ifdef YDX8
OUT_ IDirect3D8 *WINAPI Direct3DCreate8(UINT v) { IDirect3D8 *(WINAPI *f)(UINT) = fn("Direct3DCreate8"); IDirect3D8 *x = f ? f(v) : 0; if (x) HOOK(x, CreateDevice, my_CreateDevice); return x; }
OUT_ HRESULT WINAPI ValidateVertexShader(DWORD *a, DWORD *b, D3DCAPS8 *c, BOOL d, char **e) { HRESULT(WINAPI *f)(DWORD *, DWORD *, D3DCAPS8 *, BOOL, char **) = fn("ValidateVertexShader"); return f ? f(a, b, c, d, e) : E_FAIL; }
OUT_ HRESULT WINAPI ValidatePixelShader(DWORD *a, D3DCAPS8 *c, BOOL d, char **e) { HRESULT(WINAPI *f)(DWORD *, D3DCAPS8 *, BOOL, char **) = fn("ValidatePixelShader"); return f ? f(a, c, d, e) : E_FAIL; }
OUT_ void WINAPI DebugSetMute(void) { void(WINAPI *f)(void) = fn("DebugSetMute"); if (f) f(); }
#else
static HRESULT STDMETHODCALLTYPE my_CreateDeviceEx(IDirect3D9Ex *x, UINT a, D3DDEVTYPE t, HWND f, DWORD b, D3DPRESENT_PARAMETERS *p, D3DDISPLAYMODEEX *m, IDirect3DDevice9Ex **d) {
  typeof(x->lpVtbl->CreateDeviceEx) o = OLD(x, CreateDeviceEx); if (!p || !d) return o(x, a, t, f, b, p, m, d);
  before((IDirect3D9 *)x, a, f); HRESULT r; D3DPRESENT_PARAMETERS q = *p; int full = !p->Windowed; if (full) windowed(&q, desk);
  r = o(x, a, t, f, b, &q, full ? 0 : m, d); if (FAILED(r) && full) { dead = 1; copies = 0; return o(x, a, t, f, b, p, m, d); }
  if (SUCCEEDED(r)) { device_new((IDirect3DDevice9 *)*d); HOOK(*d, ResetEx, my_ResetEx); HOOK(*d, PresentEx, my_PresentEx); if (full) { tell(p, &q); cover(q.hDeviceWindow ? q.hDeviceWindow : f, q.BackBufferWidth, q.BackBufferHeight); } }
  return r;
}
OUT_ IDirect3D9 *WINAPI Direct3DCreate9(UINT v) { IDirect3D9 *(WINAPI *f)(UINT) = fn("Direct3DCreate9"); IDirect3D9 *x = f ? f(v) : 0; if (x) HOOK(x, CreateDevice, my_CreateDevice); return x; }
OUT_ HRESULT WINAPI Direct3DCreate9Ex(UINT v, IDirect3D9Ex **x) { HRESULT(WINAPI *f)(UINT, IDirect3D9Ex **) = fn("Direct3DCreate9Ex"); HRESULT r = f ? f(v, x) : D3DERR_NOTAVAILABLE; if (SUCCEEDED(r) && x && *x) { HOOK((IDirect3D9 *)*x, CreateDevice, my_CreateDevice); HOOK(*x, CreateDeviceEx, my_CreateDeviceEx); } return r; }
OUT_ int WINAPI D3DPERF_BeginEvent(D3DCOLOR c, LPCWSTR n) { int(WINAPI *f)(D3DCOLOR, LPCWSTR) = fn("D3DPERF_BeginEvent"); return f ? f(c, n) : -1; }
OUT_ int WINAPI D3DPERF_EndEvent(void) { int(WINAPI *f)(void) = fn("D3DPERF_EndEvent"); return f ? f() : -1; }
OUT_ void WINAPI D3DPERF_SetMarker(D3DCOLOR c, LPCWSTR n) { void(WINAPI *f)(D3DCOLOR, LPCWSTR) = fn("D3DPERF_SetMarker"); if (f) f(c, n); }
OUT_ void WINAPI D3DPERF_SetRegion(D3DCOLOR c, LPCWSTR n) { void(WINAPI *f)(D3DCOLOR, LPCWSTR) = fn("D3DPERF_SetRegion"); if (f) f(c, n); }
OUT_ BOOL WINAPI D3DPERF_QueryRepeatFrame(void) { BOOL(WINAPI *f)(void) = fn("D3DPERF_QueryRepeatFrame"); return f ? f() : FALSE; }
OUT_ void WINAPI D3DPERF_SetOptions(DWORD o) { void(WINAPI *f)(DWORD) = fn("D3DPERF_SetOptions"); if (f) f(o); }
OUT_ DWORD WINAPI D3DPERF_GetStatus(void) { DWORD(WINAPI *f)(void) = fn("D3DPERF_GetStatus"); return f ? f() : 0; }
OUT_ void *WINAPI Direct3DShaderValidatorCreate9(void) { void *(WINAPI *f)(void) = fn("Direct3DShaderValidatorCreate9"); return f ? f() : 0; }
OUT_ void WINAPI DebugSetMute(void) { void(WINAPI *f)(void) = fn("DebugSetMute"); if (f) f(); }
OUT_ int WINAPI DebugSetLevel(void) { int(WINAPI *f)(void) = fn("DebugSetLevel"); return f ? f() : 0; }
#endif

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) {
  (void)r; if (why == DLL_PROCESS_ATTACH) { me = h; DisableThreadLibraryCalls(h); SetProcessDPIAware(); }
  return TRUE;
}
