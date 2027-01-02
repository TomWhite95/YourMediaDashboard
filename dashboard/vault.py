"""Keys and sign-ins for the services somebody connects: locked to their Windows account, like the Steam key, in a file of their own. They're never in
a backup, a log, a page or anything a friend sees."""
import json, os, threading
from pathlib import Path

import steam

_lock = threading.Lock()
FILE = Path(os.environ.get('MEDIA_DATA') or Path(__file__).resolve().parent / 'data') / 'connections.json'


def _all():
    try: d = json.loads(FILE.read_text(encoding='utf-8')); return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}


def get(name):
    """What was kept for this service, or {}. Also {} when it was locked by another Windows account."""
    try: d = json.loads(steam.unlock(_all().get(name, '')) or '{}'); return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError): return {}


def put(name, value):
    with _lock:
        d = _all()
        if value: d[name] = steam.lock(json.dumps(value))
        else: d.pop(name, None)
        FILE.parent.mkdir(parents=True, exist_ok=True); temp = FILE.with_suffix('.tmp'); temp.write_text(json.dumps(d), encoding='utf-8')
        try: temp.chmod(0o600)
        except OSError: pass
        temp.replace(FILE)
