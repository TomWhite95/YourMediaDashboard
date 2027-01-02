"""Covers for the list of ready-made guides, also for games somebody doesn't have. Each guide's page says where its cover is: a Steam number, or an
address. Nothing is ever searched for. One picture per guide, a few at a time, and only for the cards that are on the screen. They're kept on this PC,
apart from the library, and left out of backups.
"""
import json, re, threading, time
from pathlib import Path

import artwork

AGAIN, FEW = 3 * 86400, threading.Semaphore(3)
_locks, _lock = {}, threading.Lock()


def place(text):
    """What the page says: ('steam', 620), ('at', address) or None."""
    text = str(text or ''); m = re.search(r'(?:store\.steampowered\.com/app/|\bsteam\b\D{0,12})(\d{1,9})', text, re.I)
    if m: return 'steam', int(m[1])
    m = re.search(r'https://[^\s)>\]"\']{8,500}', text)
    return ('at', m[0]) if m and artwork.allowed(m[0]) else None


def kind_of(raw): return 'image/jpeg' if raw[:3] == b'\xff\xd8\xff' else 'image/png' if raw[:8] == b'\x89PNG\r\n\x1a\n' else 'image/webp' if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' else ''


def source_of(url):
    return next((k for k, hosts in (('steam', ('steamstatic.com',)), ('steamgriddb', ('steamgriddb.com',)), ('openlibrary', ('covers.openlibrary.org', 'archive.org')), ('tvmaze', ('static.tvmaze.com',)), ('tmdb', ('image.tmdb.org',))) if artwork.allowed(url, hosts)), 'wikipedia')


def get(data, guide, steam):
    """(picture, its type) or None. guide: {'n', 'game', 'cover'}."""
    where = place(guide.get('cover'))
    if not where: return None
    folder = Path(data) / 'guide-covers'; file = folder / f'{int(guide["n"])}-{re.sub("[^a-z0-9]", "", str(where[1]).lower())[-40:]}'; none = file.with_suffix('.none')
    with _lock: lock = _locks.setdefault(file.name, threading.Lock())
    with lock:
        if file.is_file(): raw = file.read_bytes(); return (raw, kind_of(raw)) if kind_of(raw) else None
        if none.is_file() and time.time() - none.stat().st_mtime < AGAIN: return None
        with FEW:
            again = False
            if where[0] == 'steam': raw, again = steam.sure_cover(where[1], guide.get('game', ''))
            else:
                try: raw = artwork.download(where[1], artwork.MAX_IMAGE, source_of(where[1]))
                except ValueError as e: raw, again = None, bool(re.search(r'Could not reach|limiting', str(e)))
        if raw and not kind_of(raw): raw = None
        if again: return None  # asked again the next time
        folder.mkdir(parents=True, exist_ok=True)
        if raw: temp = file.with_suffix('.tmp'); temp.write_bytes(raw); temp.replace(file); none.unlink(missing_ok=True); return raw, kind_of(raw)
        none.write_bytes(b''); return None
