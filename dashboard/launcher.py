"""Opens the person's own AI app and gets the guide builder ready for it. Windows only.

Normally it types nothing. It opens the app, puts the files on the clipboard, and the person presses
Ctrl+V and Enter. Claude's app has official links that also fill in the message.

There is an optional "paste and send for me", off unless the person ticks it and never used with Claude,
whose consumer terms rule out automated access. It checks before each keypress that the AI app is the
window in front, and stops if anything else is.

A program can only be chosen in a Windows dialog on this PC, never by a web page or over the network.
"""
import ctypes, json, os, re, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import quote

from guides import kind_of

WINDOWS = os.name == 'nt'
NO_WINDOW, BREAKAWAY = 0x08000000, 0x01000000
# Names in the Start menu that are AI chat apps.
KNOWN = ('Claude', 'ChatGPT', 'Copilot', 'Microsoft Copilot', 'Gemini', 'Google Gemini', 'Perplexity', 'Grok', 'Le Chat', 'Mistral', 'DeepSeek', 'Poe', 'LM Studio', 'Jan', 'Msty', 'Cherry Studio', 'AnythingLLM', 'Open WebUI', 'T3 Chat')
CLAUDE = [{'id': 'claude-chat', 'name': 'Claude', 'note': 'Fills in the message for you'}, {'id': 'claude-cowork', 'name': 'Claude Cowork', 'note': 'Adds the files and the message for you'}]


class Launcher:
    def __init__(self, folder):
        self.config = Path(folder) / 'ai.json'      # this PC only, so not part of backups
        self.packs = Path(folder) / 'guide-builder'
        self.lock = threading.Lock(); self.found = None; self.found_at = 0
        self.job = {'state': 'idle'}; self.ready = None; self.dialog = threading.Lock()

    # ------------------------------------------------------------ which AI
    def chosen(self):
        try: value = json.loads(self.config.read_text(encoding='utf-8'))
        except (OSError, ValueError): return None
        return value if isinstance(value, dict) and value.get('id') and value.get('name') else None

    def public(self):
        value = self.chosen()
        return {'id': value['id'], 'name': value['name'], 'kind': kind_of(value['name'])} if value else None

    def remember(self, value):
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8'); return self.public()

    def apps(self):
        """AI apps in the Start menu, including Microsoft Store ones that have no .exe a person could pick."""
        if not WINDOWS: return []
        if self.found is None or time.time() - self.found_at > 300:
            self.found, self.found_at = start_menu(), time.time()
        claude = next((a for a in self.found if a['name'] == 'Claude'), None)
        links = CLAUDE if protocol_known('claude') else CLAUDE[:1] if claude else []
        return [{**(claude or {}), **c} for c in links] + [a for a in self.found if a is not claude]

    def pick(self, wanted):
        app = next((a for a in self.apps() if a['id'] == wanted), None)
        if not app: raise ValueError('That app was not found on this PC.')
        return self.remember({k: app[k] for k in ('id', 'name', 'appid') if k in app})

    def ask_program(self, caption, programs=True):
        """The program somebody picks in a Windows dialog on this PC, or None when they close it."""
        if not WINDOWS: raise ValueError('Choosing a program works on Windows only.')
        if not self.dialog.acquire(blocking=False): raise ValueError('The window for choosing a program is already open. Look behind your browser.')
        try: path = open_dialog(caption, programs)
        finally: self.dialog.release()
        if not path: return None
        if not path.lower().endswith('.exe') or not Path(path).is_file(): raise ValueError('Choose a program that ends in .exe.')
        return path

    def ask_file(self, caption):
        """Any file somebody picks in a Windows dialog on this PC, or None when they close it."""
        if not WINDOWS: raise ValueError('Choosing a file works on Windows only.')
        if not self.dialog.acquire(blocking=False): raise ValueError('The window for choosing a file is already open. Look behind your browser.')
        try: path = open_dialog(caption, False, True)
        finally: self.dialog.release()
        return path if path and Path(path).is_file() else None

    def choose_program(self):
        path = self.ask_program('Choose your AI app')
        if not path: return None
        stem = Path(path).stem
        if stem.lower() == 'claude': return self.remember({**CLAUDE[0], 'path': path})
        return self.remember({'id': 'exe', 'name': re.sub(r'[_-]+', ' ', stem)[:60], 'path': path})

    # ------------------------------------------------------------ making a guide
    def prepare(self, pack_name, pack_bytes, separate, message):
        """Write the files the AI gets. Only the latest set is kept."""
        self.packs.mkdir(parents=True, exist_ok=True)
        for old in self.packs.rglob('*'):
            if old.is_file():
                try: old.unlink()
                except OSError: pass  # still open in the AI app
        if separate:
            folder = self.packs / 'files'; folder.mkdir(exist_ok=True); paths = []
            for name, contents in separate.items(): (folder / name).write_bytes(contents); paths.append(folder / name)
        else: paths = [self.packs / pack_name]; paths[0].write_bytes(pack_bytes)
        self.ready = {'paths': paths, 'message': message}

    def start(self, pack_name, pack_bytes, separate, message, automatic=False):
        app = self.chosen()
        if not WINDOWS: raise ValueError('Opening your AI works on Windows only. Download the ZIP and copy the message instead.')
        if not app: raise ValueError('Choose your AI first.')
        with self.lock:
            if self.job['state'] == 'working': raise ValueError('Your AI is already being opened.')
            self.job = {'state': 'working', 'step': f'Opening {app["name"]}', 'app': app['name']}
        try: self.prepare(pack_name, pack_bytes, separate, message)
        except OSError:
            self.job = {'state': 'idle'}; raise ValueError('The guide builder files could not be saved. Close the last guide chat and try again.')
        threading.Thread(target=self.work, args=(app, automatic and kind_of(app['name']) != 'claude'), daemon=True).start()

    def ready_for_web(self, pack_name, pack_bytes, separate, message):
        """The files on the clipboard, for pasting into a website."""
        try: self.prepare(pack_name, pack_bytes, separate, message); copy_files(self.ready['paths'])
        except OSError: raise ValueError('The clipboard is busy. Try again.')

    def work(self, app, automatic):
        name = app['name']
        def step(text): self.job = {'state': 'working', 'step': text, 'app': name}
        try:
            if app['id'] == 'claude-cowork':
                # Claude's own link opens a task with the file and the message filled in. It never sends by itself.
                url = 'claude://cowork/new?q=' + quote(self.ready['message'], safe='') + ''.join('&file=' + quote(str(p), safe='') for p in self.ready['paths'])
                run_apart(url); self.job = {'state': 'done', 'app': name, 'text': 'Claude is open with everything filled in. Check it, then press Enter to begin.'}; return
            prefilled = app['id'] == 'claude-chat' and protocol_known('claude')
            text = self.ready['message']
            match = Match(Path(app['path']).stem if app.get('path') else name, app.get('path', ''), app.get('appid', '')); running = match.windows()
            if prefilled: run_apart('claude://claude.ai/new?q=' + quote(text, safe=''))
            elif app.get('path'): run_program(app['path'])
            elif app.get('appid'): run_apart('shell:AppsFolder\\' + app['appid'])
            else: raise Fallback('That app is no longer on this PC. Choose your AI again.')
            if not automatic:
                copy_files(self.ready['paths'])
                try: to_front(match.wait(25))
                except Fallback: pass
                self.job = {'state': 'paste', 'app': name, 'prefilled': prefilled}; return
            window = match.wait(45)
            step(f'Waiting for {name} to be ready'); time.sleep(4 if running else 10)  # a window appears long before the chat in it does
            match.front(window)
            step('Adding the guide builder'); copy_files(self.ready['paths']); keys(0x11, 0x56)       # Ctrl+V
            time.sleep(5 + len(self.ready['paths']) * .4)
            match.front(window)
            step('Writing the message'); copy_text(text); time.sleep(.2); keys(0x11, 0x56); time.sleep(1.5)
            match.front(window); keys(0x0D)
            self.job = {'state': 'done', 'app': name, 'text': f'{name} has the guide builder and your message. If it hasn’t started, press Enter there.'}
        except Fallback as problem:
            try: copy_files(self.ready['paths'])
            except OSError: pass
            self.job = {'state': 'manual', 'app': name, 'text': str(problem)}
        except Exception as error:
            print('Make a guide:', repr(error)); self.job = {'state': 'manual', 'app': name, 'text': f'{name} could not be opened.'}

    def clipboard(self, what):
        if not WINDOWS or not self.ready: raise ValueError('Nothing to copy yet.')
        try: copy_text(self.ready['message']) if what == 'message' else copy_files(self.ready['paths'])
        except OSError: raise ValueError('The clipboard is busy. Try again.')


class Fallback(Exception): pass


# ---------------------------------------------------------------- Windows
if WINDOWS:
    from ctypes import wintypes as w
    user32, kernel32, shell32 = (ctypes.WinDLL(n, use_last_error=True) for n in ('user32', 'kernel32', 'shell32'))
    P = ctypes.c_void_p
    for function, result, *arguments in (
            (user32.GetForegroundWindow, w.HWND), (user32.GetWindowThreadProcessId, w.DWORD, w.HWND, P), (user32.IsWindowVisible, w.BOOL, w.HWND), (user32.IsIconic, w.BOOL, w.HWND),
            (user32.ShowWindow, w.BOOL, w.HWND, ctypes.c_int), (user32.SetForegroundWindow, w.BOOL, w.HWND), (user32.GetWindowTextLengthW, ctypes.c_int, w.HWND), (user32.GetWindowTextW, ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int),
            (user32.GetWindow, w.HWND, w.HWND, w.UINT), (user32.OpenClipboard, w.BOOL, w.HWND), (user32.EmptyClipboard, w.BOOL), (user32.SetClipboardData, P, w.UINT, P), (user32.CloseClipboard, w.BOOL), (user32.RegisterClipboardFormatW, w.UINT, w.LPCWSTR),
            (user32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4, w.HWND, P, P, P), (user32.DestroyWindow, w.BOOL, w.HWND), (user32.SendInput, w.UINT, w.UINT, P, ctypes.c_int),
            (kernel32.GlobalAlloc, P, w.UINT, ctypes.c_size_t), (kernel32.GlobalLock, P, P), (kernel32.GlobalUnlock, w.BOOL, P), (kernel32.GlobalFree, P, P), (kernel32.OpenProcess, w.HANDLE, w.DWORD, w.BOOL, w.DWORD), (kernel32.CloseHandle, w.BOOL, w.HANDLE),
            (kernel32.QueryFullProcessImageNameW, w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, P)):
        function.restype, function.argtypes = result, arguments
    EACH_WINDOW = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    class KeyInput(ctypes.Structure): _fields_ = [('vk', w.WORD), ('scan', w.WORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]
    class MouseInput(ctypes.Structure): _fields_ = [('dx', w.LONG), ('dy', w.LONG), ('data', w.DWORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]
    class AnyInput(ctypes.Union): _fields_ = [('key', KeyInput), ('mouse', MouseInput)]
    class Input(ctypes.Structure): _fields_ = [('kind', w.DWORD), ('value', AnyInput)]


def run_apart(target):
    """Open a link or Store app from a helper that is not tied to the dashboard, so stopping the dashboard never closes the AI."""
    helper = [sys.executable, '-c', 'import os,sys;os.startfile(sys.argv[1])', target]
    try: subprocess.Popen(helper, creationflags=NO_WINDOW | BREAKAWAY)
    except OSError: subprocess.Popen(helper, creationflags=NO_WINDOW)


def open_manager(path, arguments):
    """The setup program stops the dashboard while it works, so it must not be tied to it."""
    try: subprocess.Popen([path, *arguments], cwd=str(Path(path).parent), creationflags=BREAKAWAY)
    except PermissionError: subprocess.Popen([path, *arguments], cwd=str(Path(path).parent))


def run_program(path):
    if not Path(path).is_file(): raise Fallback('That program has moved. Choose your AI again.')
    try: subprocess.Popen([path], cwd=str(Path(path).parent), creationflags=BREAKAWAY)
    except PermissionError: subprocess.Popen([path], cwd=str(Path(path).parent))


def start_menu():
    script = '[Console]::OutputEncoding=[Text.Encoding]::UTF8;Get-StartApps|Select-Object Name,AppID|ConvertTo-Json -Compress'
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, timeout=25, creationflags=NO_WINDOW).stdout
        rows = json.loads(out.decode('utf-8', 'replace') or '[]')
    except (OSError, ValueError, subprocess.SubprocessError): return []
    rows = rows if isinstance(rows, list) else [rows]; known = {k.lower() for k in KNOWN}; apps = []
    for row in rows:
        name, appid = str(row.get('Name') or ''), str(row.get('AppID') or '')
        if name.lower() in known and appid and '://' not in appid and name not in [a['name'] for a in apps]: apps.append({'id': 'app:' + appid, 'name': name, 'appid': appid})
    return sorted(apps, key=lambda a: a['name'].lower())


def protocol_known(name):
    if not WINDOWS: return False
    size = ctypes.c_ulong(0)
    # ASSOCF_IS_PROTOCOL; ask for the command, then the Store app id. S_FALSE (1) means "exists, and is this long".
    return any(ctypes.windll.shlwapi.AssocQueryStringW(0x1000, kind, name, None, None, ctypes.byref(size)) in (0, 1) and size.value > 1 for kind in (1, 21))


def open_dialog(caption, programs=True, any_file=False):
    class Ask(ctypes.Structure):
        _fields_ = [('size', w.DWORD), ('owner', w.HWND), ('instance', P), ('filter', P), ('custom', P), ('customSize', w.DWORD), ('filterIndex', w.DWORD), ('file', P), ('fileSize', w.DWORD), ('title', P), ('titleSize', w.DWORD),
                    ('folder', w.LPCWSTR), ('caption', w.LPCWSTR), ('flags', w.DWORD), ('offset', w.WORD), ('extension', w.WORD), ('defaultExtension', w.LPCWSTR), ('data', w.LPARAM), ('hook', P), ('template', P), ('reserved', P), ('reserved2', w.DWORD), ('flags2', w.DWORD)]
    file, kinds = ctypes.create_unicode_buffer(4096), ctypes.create_unicode_buffer('All files (*.*)\0*.*\0' if any_file else 'Programs (*.exe)\0*.exe\0')
    # An invisible topmost owner keeps the dialog in front of the browser that asked for it.
    owner = user32.CreateWindowExW(0x8 | 0x80, 'STATIC', 'Your Media Dashboard', 0x80000000, 200, 200, 0, 0, None, None, None, None)
    folder = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs')
    ask = Ask(size=ctypes.sizeof(Ask), owner=owner, filter=ctypes.cast(kinds, P), filterIndex=1, file=ctypes.cast(file, P), fileSize=4096, folder=folder if programs and os.path.isdir(folder) else None,
              caption=caption[:80], flags=0x1000 | 0x800 | 0x8 | 0x4 | 0x80000 | (0x10000000 if any_file else 0))  # must exist, keep the working folder, hide read-only
    to_front(owner)
    try:
        dialog = ctypes.WinDLL('comdlg32').GetOpenFileNameW; dialog.argtypes = [P]; dialog.restype = w.BOOL
        return file.value if dialog(ctypes.byref(ask)) else None
    finally: user32.DestroyWindow(owner)


def to_front(window):
    # Windows only lets the program with the latest input change the front window; an empty mouse event counts.
    nudge = Input(kind=0); user32.SendInput(1, ctypes.byref(nudge), ctypes.sizeof(Input)); user32.SetForegroundWindow(window)


def program_of(window):
    pid = w.DWORD(); user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle: return '', ''
    try:
        size = w.DWORD(2048); buffer = ctypes.create_unicode_buffer(2048)
        path = buffer.value if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)) else ''
        appid = ''
        try:
            ask = kernel32.GetApplicationUserModelId; ask.argtypes = [w.HANDLE, P, w.LPWSTR]; ask.restype = w.LONG
            size = w.DWORD(512); buffer = ctypes.create_unicode_buffer(512)
            if ask(handle, ctypes.byref(size), buffer) == 0: appid = buffer.value
        except AttributeError: pass
        return path, appid
    finally: kernel32.CloseHandle(handle)


def title_of(window):
    size = user32.GetWindowTextLengthW(window); buffer = ctypes.create_unicode_buffer(size + 1); user32.GetWindowTextW(window, buffer, size + 1); return buffer.value


class Match:
    """Recognises the AI app's window by its program, never by a title that a web page could copy."""
    def __init__(self, name, path='', appid=''):
        self.name, self.path, self.appid = re.sub(r'\W', '', name).lower(), os.path.normcase(path), appid.lower()

    def fits(self, window):
        path, appid = program_of(window); stem = re.sub(r'\W', '', Path(path).stem).lower() if path else ''
        if self.path and os.path.normcase(path) == self.path: return True
        if self.appid and appid.lower() == self.appid: return True
        if stem == 'applicationframehost': return re.sub(r'\W', '', title_of(window)).lower() == self.name
        # Squirrel-style apps start through a small launcher next to the real program of the same name.
        return bool(stem) and stem == self.name

    def windows(self):
        found = []
        def each(window, _):
            if user32.IsWindowVisible(window) and not user32.GetWindow(window, 4) and user32.GetWindowTextLengthW(window) and self.fits(window): found.append(window)
            return True
        user32.EnumWindows(EACH_WINDOW(each), 0); return found

    def wait(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            found = self.windows()
            if found: return found[0]
            time.sleep(.4)
        raise Fallback('Your AI’s window did not appear.')

    def front(self, window):
        """Make sure keys can only reach the AI app."""
        for attempt in range(12):
            front = user32.GetForegroundWindow()
            if front and self.fits(front): return
            window = window if user32.IsWindowVisible(window) else self.wait(5)
            if user32.IsIconic(window): user32.ShowWindow(window, 9)
            to_front(window); time.sleep(.3)
        raise Fallback('Your AI is open, but another window stayed in front of it.')


def keys(*codes):
    for held in (0x10, 0x11, 0x12, 0x5B):  # wait for the person to let go of Shift, Ctrl, Alt and Windows
        for _ in range(40):
            if not user32.GetAsyncKeyState(held) & 0x8000: break
            time.sleep(.05)
        else: raise Fallback('A key was being held down.')
    presses = [(c, 0) for c in codes] + [(c, 2) for c in reversed(codes)]
    events = (Input * len(presses))(*[Input(kind=1, value=AnyInput(key=KeyInput(vk=c, scan=user32.MapVirtualKeyW(c, 0), flags=f))) for c, f in presses])
    if user32.SendInput(len(events), events, ctypes.sizeof(Input)) != len(events): raise Fallback('Windows did not allow the keypress.')


def put_clipboard(items):
    for _ in range(25):
        if user32.OpenClipboard(None): break
        time.sleep(.08)
    else: raise OSError('clipboard busy')
    try:
        user32.EmptyClipboard()
        for kind, data in items:
            memory = kernel32.GlobalAlloc(0x42, len(data)); ctypes.memmove(kernel32.GlobalLock(memory), data, len(data)); kernel32.GlobalUnlock(memory)
            if not user32.SetClipboardData(kind, memory): kernel32.GlobalFree(memory); raise OSError('clipboard refused')
    finally: user32.CloseClipboard()


def copy_text(text): put_clipboard([(13, (text.replace('\n', '\r\n') + '\0').encode('utf-16-le'))])


def copy_files(paths):
    header = (20).to_bytes(4, 'little') + bytes(12) + (1).to_bytes(4, 'little')  # DROPFILES: names start at byte 20, in Unicode
    put_clipboard([(15, header + ('\0'.join(str(p) for p in paths) + '\0\0').encode('utf-16-le')), (user32.RegisterClipboardFormatW('Preferred DropEffect'), (1).to_bytes(4, 'little'))])
