"""Taking in a finished guide, however it arrives: a file with any ending, code copied out of a chat, or one waiting in Downloads.

find() looks only in Downloads and on the Desktop, only at web pages, text files and ZIPs from the last few days, and only
when Add one I already have is open, on this PC. Files are read to see whether they are guides, never changed or moved.
"""
import base64, hashlib, html, io, os, re, time, zipfile
from pathlib import Path

LIMIT, DAYS = 14 * 1024 * 1024, 4
SEEN = {}  # {path: (time, size, what it is)}, so an unchanged file is read once


class Problem(ValueError): pass


def folders():
    """Downloads and Desktop, wherever the person or OneDrive has put them."""
    if os.environ.get('MEDIA_LOOK_IN'): return [Path(os.environ['MEDIA_LOOK_IN'])]
    home = Path.home(); out = [home / 'Downloads', home / 'Desktop']
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                for name in ('{374DE290-123F-4565-9164-39C4925E467B}', 'Desktop'):
                    try: out.append(Path(os.path.expandvars(winreg.QueryValueEx(k, name)[0])))
                    except OSError: pass
        except OSError: pass
    return [p for p in dict.fromkeys(out) if p.is_dir()]


def as_text(raw):
    for mark, code in ((b'\xef\xbb\xbf', 'utf-8-sig'), (b'\xff\xfe', 'utf-16'), (b'\xfe\xff', 'utf-16')):
        if raw.startswith(mark): return raw.decode(code, 'replace')
    try: return raw.decode('utf-8')
    except UnicodeDecodeError: return raw.decode('cp1252', 'replace')


def join(first, second):
    """The rest of a page that came in pieces. An AI often repeats the last lines, so an overlap is only kept once."""
    first, second = first.rstrip(), re.sub(r'^\s*```[a-z]*\n?', '', second)
    second = second.lstrip('\n') if second[:1] == '\n' else second
    for size in range(min(4000, len(first), len(second)), 11, -1):
        if first.endswith(second[:size]): return first + second[size:]
    return first + '\n' + second


def page_in(text):
    """The web page inside whatever was pasted: with the chat around it, in a code block, or with its brackets escaped."""
    text = text.replace('\r\n', '\n').replace('\ufeff', '')
    if not re.search(r'<(?:!doctype html|html)\b', text, re.I) and re.search(r'&lt;(?:!doctype html|html)\b', text, re.I): text = html.unescape(text)
    # Guides also mention these tags inside their own scripts, so it has to be a real beginning.
    start = re.search(r'<!doctype html[^>]*>\s*(?:<!--.*?-->\s*)*<html\b|<html\b[^>]*>\s*(?:<!--|<head|<meta|<title|<body|<style)', text, re.I | re.S)
    if not start: return None
    text = text[start.start():]; ends = [m.end() for m in re.finditer(r'</html\s*>', text, re.I)]
    if ends: return text[:ends[-1]] + '\n'
    return re.split(r'\n```\s*(?:\n|$)', text)[0]  # cut off


def about(page):
    """What a guide says about itself: its game, and whether it keeps score."""
    top = page[:6000]; tag = re.search(r'<html\b[^>]*>', top, re.I); tag = tag.group() if tag else ''
    attr = lambda name: html.unescape(m.group(1)).strip() if (m := re.search(rf'\b{name}="([^"]{{1,200}})"', tag)) else ''
    title = re.search(r'<title[^>]*>(.*?)</title>', page[:200000], re.I | re.S)
    game = attr('data-game') or (html.unescape(re.sub(r'\s+', ' ', title.group(1))).strip() if title else '')
    game = re.sub(r'\s*(?:[-–—|:·]\s*)?\b(?:achievements?|tracker|guide|walkthrough|checklist|1000 ?g|logbook)\b.*$', '', game, flags=re.I).strip(' -–—|:·') or game
    return {'game': ' '.join(game.split())[:150] if game != 'Game Name' else '', 'code': attr('data-code'), 'show': attr('data-code').startswith('tv-') and 'id="episode-data"' in page, 'score': bool(re.search(r'gamerscore', page, re.I)), 'whole': bool(re.search(r'</html\s*>\s*$', page, re.I))}


def read(filename, raw, before=''):
    """{'filename', 'data', …what it is}. Raises Problem with what to do about it, in plain words."""
    name = str(filename or '').replace('\\', '/').split('/')[-1]
    if len(raw) > LIMIT: raise Problem('That file is too big to be a guide (14 MB at most).')
    if raw[:4] == b'PK\x03\x04':
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z: names = z.namelist(); pages = [n for n in names if n.lower().endswith(('.html', '.htm')) and '__MACOSX' not in n]; entry = next((n for n in pages if n.lower().split('/')[-1] == 'index.html'), pages[0] if pages else '')
            if any(n.startswith('word/') for n in names): raise Problem('That’s a Word document, which spoils the code. Go back to your AI, press Copy on the code, and paste it here instead.')
            if any(n.startswith('Guide Builder/') for n in names): raise Problem('That’s the guide builder you give to your AI, not the finished guide. The finished one ends in -tracker.html.')
            if not entry: raise Problem('There is no guide in that ZIP file.')
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo(entry).file_size > LIMIT: raise Problem('That file is too big to be a guide.')
                page = as_text(z.read(entry))
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError): raise Problem('That ZIP file is damaged. Download it again.') from None
        if len(pages) == 1 and len([n for n in names if not n.endswith('/') and '__MACOSX' not in n]) == 1: return read(entry, page.encode())
        return {'id': mark(raw), 'filename': 'guide.zip', 'data': base64.b64encode(raw).decode(), **about(page), 'whole': True}
    if raw[:5] == b'%PDF-': raise Problem('That’s a PDF, which can’t be ticked off. Ask your AI for the tracker as an HTML file, or copy its code and paste it here.')
    if raw[:4] in (b'\x89PNG', b'\xff\xd8\xff\xe0', b'\xff\xd8\xff\xe1', b'GIF8', b'RIFF'): raise Problem('That’s a picture. Look for the file that ends in -tracker.html.')
    text = as_text(raw)
    if before:
        if len(text.strip()) < 12 or not re.search(r'[<>{};]', text): raise Problem('That doesn’t look like the next part of the code. What you have so far is safe. Press Copy on the new code in your AI, then paste again.')
        text = join(before, text)
    page = page_in(text)
    if page is None:
        if text.lstrip()[:5] == '{\\rtf': raise Problem('That was saved as a rich text document, which spoils the code. Copy the code from your AI and paste it here instead.')
        if re.search(r'\bfunction\b|const |</div>|\{[^}]*:[^}]*;', text): raise Problem('The beginning is missing. A guide starts with <!DOCTYPE html>. In your AI, press the Copy button on the code, so you get all of it.')
        raise Problem('There’s no guide in that. Press the Copy button on the code in your AI, then paste it here.')
    if re.search(r'<html\b[^>]*=\s*[“”]|<(?:div|script|meta|button)\b[^>]*=[“”]', page[:60000]): raise Problem('The quotation marks were changed on the way, which happens in Word, Docs and some mail programs. Copy the code straight from your AI and paste it here.')
    if re.search(r'data-game="Game Name"', page[:4000]): raise Problem('That’s the example page from the guide builder, not a finished guide. Look for the file that ends in -tracker.html.')
    info = about(page)
    if re.search(r'(?:<!--|//|/\*)\s*(?:(?:\.{3}|…)\s*(?:the )?(?:rest|remaining|existing|same|more|other)\b|\[?(?:the )?(?:rest of|remaining|existing) (?:the )?(?:\w+ )?(?:code|script|styles?|css|achievements|entries|data|html)\b[^\n]{0,40}(?:same|here|unchanged|\.{3}|…))', page, re.I): info['gaps'] = True
    return {'id': mark(raw), 'filename': re.sub(r'[^\w. -]', '', Path(name).stem)[:60] + '.html' if name else 'guide.html', 'data': base64.b64encode(page.encode()).decode(), 'text': '' if info['whole'] else page, **info}


def mark(raw): return hashlib.sha256(raw).hexdigest()[:24]


HELD = re.compile(r'(<script\b[^>]*\bid=["\'](?:hero-art-data|play-sync)["\'][^>]*>).*?(</script>)', re.S | re.I)
_same = {}


def same(raw):
    """What tells one guide from another, whatever artwork or map of a save was put in after it was added."""
    page = page_in(as_text(raw)) or ''; return hashlib.sha256(re.sub(r'\s+', '', HELD.sub(r'\1\2', page)).encode()).hexdigest() if page else ''


def same_file(path):
    """The same for a guide a game has. Read once, for as long as it doesn't change."""
    try: s = os.stat(path); key = (s.st_mtime_ns, s.st_size)
    except OSError: return ''
    if _same.get(str(path), (None,))[0] != key:
        if len(_same) > 5000: _same.clear()
        try: _same[str(path)] = (key, same(Path(path).read_bytes()))
        except OSError: return ''
    return _same[str(path)][1]


def find(done=(), wanted=None, have=()):
    """Guides waiting in Downloads and on the Desktop, newest first, without those in have: a list, or something that gives one. With wanted, the contents of that one."""
    out, now, files = [], time.time(), []
    for folder in folders():
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    if not e.name.lower().endswith(('.html', '.htm', '.txt', '.zip')) or not e.is_file(follow_symlinks=False): continue
                    s = e.stat(follow_symlinks=False)
                    if 500 < s.st_size <= LIMIT and now - s.st_mtime < DAYS * 86400: files.append((s.st_mtime, s.st_size, e.path))
        except OSError: continue
    for changed, size, path in sorted(files, reverse=True)[:60]:
        kept = SEEN.get(path)
        if not kept or kept[:2] != (changed, size) or wanted and kept[2] and kept[2]['id'] == wanted:
            try: raw = Path(path).read_bytes()
            except OSError: continue  # still being written, or locked
            found = None
            try:
                got = read(path, raw)
                # An ordinary saved web page isn't a guide: guides carry a code, or keep score.
                if got['whole'] and (got['code'] or got['score']) and got['code'] != 'code': found = {'id': mark(raw), 'name': os.path.basename(path)[:120], 'folder': os.path.basename(os.path.dirname(path)), 'at': int(changed), 'game': got['game'], 'score': got['score'], 'same': same(base64.b64decode(got['data'])) if got['filename'].endswith('.html') else ''}
            except Problem: pass
            if len(SEEN) > 500: SEEN.clear()
            SEEN[path] = (changed, size, found)
            if wanted and found and found['id'] == wanted: return {**got, 'id': wanted}
        found = SEEN[path][2]
        if found and found['id'] not in done and all(o['id'] != found['id'] for o in out): out.append(found)
    if wanted: raise Problem('That file isn’t there any more. Choose it yourself, or download it again.')
    if out and callable(have): have = set(have())
    return [{k: v for k, v in f.items() if k != 'same'} for f in out if not f['same'] or f['same'] not in have][:8]
