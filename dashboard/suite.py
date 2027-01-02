"""Who this dashboard belongs to and which parts are switched on.

Everything personal lives in data/profile.json (written by the installer or the
Settings page), so the code itself never needs editing.
"""
import base64, hashlib, html, json, re, threading, unicodedata
from pathlib import Path

import covers, guides, icons, layout, ownlibs, shelf, theme
from peers import image_type

LIBRARIES = ('games', 'books', 'movies', 'shows')
CARDS = ('start', 'abandoned', 'on_hold', 'hours')  # extra facts on your cards, all off until switched on


def cards(raw):
    """Which extra facts cards show. Hours that Steam filled in are the one thing that shows until it is switched off."""
    raw = raw if isinstance(raw, dict) else {}
    return {**{k: raw.get(k) is True for k in CARDS}, 'steam_hours': raw.get('steam_hours') is not False}

FEATURES = {'achievements': True, 'friends': False, 'overlay': False, 'gamevault': False}
LOCK = threading.Lock()


def text(value, limit, fallback=''):
    value = ''.join(c for c in str(value or '') if unicodedata.category(c)[0] != 'C')
    return ' '.join(value.split())[:limit] or fallback


class Profile:
    def __init__(self, data_dir, icons_dir):
        self.file = Path(data_dir) / 'profile.json'
        self.images = Path(data_dir) / 'profile'
        self.icons = Path(icons_dir)
        self.stamp = None; self.value = None

    def get(self):
        try: stamp = self.file.stat().st_mtime_ns
        except OSError: stamp = 0
        if self.value is None or stamp != self.stamp:
            try: raw = json.loads(self.file.read_text(encoding='utf-8-sig')) if stamp else {}
            except (OSError, ValueError): raw = {}
            self.value, self.stamp = self.clean(raw if isinstance(raw, dict) else {}), stamp
        return self.value

    @staticmethod
    def clean(raw):
        features = raw.get('features') if isinstance(raw.get('features'), dict) else {}
        chosen = raw.get('libraries') if isinstance(raw.get('libraries'), list) else []
        ports = raw.get('ports') if isinstance(raw.get('ports'), dict) else {}
        port = ports.get('gamevault')
        avatar = raw.get('avatar')
        return {'name': text(raw.get('name'), 40, 'My'), 'gamertag': text(raw.get('gamertag'), 40),
                'avatar': avatar if isinstance(avatar, str) and re.fullmatch(r'avatar-[0-9a-f]{12}\.(?:jpg|png|webp|gif)', avatar) else '',
                'libraries': [k for k in LIBRARIES if k in chosen] or list(LIBRARIES),
                'features': {k: bool(features.get(k, default)) for k, default in FEATURES.items()},
                'overlay_off': raw.get('overlay_off') is True,  # installed, but switched off in Settings: the background runner reads this
                'theme': theme.clean(raw.get('theme')), 'mode': theme.mode(raw.get('mode')), 'guide_colours': raw.get('guide_colours') is True, 'statuses': shelf.clean(raw.get('statuses')), 'status_look': shelf.look(raw.get('status_look')), 'category_tones': shelf.tones(raw.get('category_tones')), 'category_icons': shelf.icons(raw.get('category_icons')), 'cards': cards(raw.get('cards')), 'covers': covers.clean(raw.get('covers')), 'own': ownlibs.clean(raw.get('own')), 'share_notes': raw.get('share_notes') is True, 'share_guides': raw.get('share_guides') is not False, 'guide': guides.clean(raw.get('guide')), 'guide_ai': raw.get('guide_ai') if raw.get('guide_ai') in guides.AIS else 'claude', 'guide_where': 'app' if raw.get('guide_where') == 'app' else 'web',
                'rotation': layout.rotation(raw.get('rotation')), 'calendar': layout.calendar(raw.get('calendar')), 'feed': layout.feed(raw.get('feed')), 'home': layout.home(raw.get('home')), 'home_hide': shelf.categories('\n'.join(x for x in (raw.get('home_hide') if isinstance(raw.get('home_hide'), list) else []) if isinstance(x, str))), 'category_look': shelf.category_look(raw.get('category_look')), 'tell_updates': raw.get('tell_updates') is not False, 'learn_saves': raw.get('learn_saves') is not False,
                'completion': 'guide' if raw.get('completion') == 'guide' else 'score', 'completion_off': raw.get('completion_off') is True, 'score_hidden': raw.get('score_hidden') is True, 'icon_style': 'drawn' if raw.get('icon_style') == 'drawn' else 'emoji', 'tick_style': 'round' if raw.get('tick_style') == 'round' else 'square',  # how far a game is: by Gamerscore or by the guide's checklist, and whether covers show it
                'ports': {'gamevault': port} if type(port) is int and 0 < port < 65536 else {}}

    def save(self, changes):
        with LOCK:
            value = self.clean({**self.get(), **changes})
            self.file.parent.mkdir(parents=True, exist_ok=True)
            temp = self.file.with_suffix('.tmp')
            temp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding='utf-8'); temp.replace(self.file)
            self.value = None
        return self.get()

    def on(self, feature): return self.get()['features'][feature]

    # ---- names
    def display(self):
        p = self.get(); return p['gamertag'] or ('Player' if p['name'] == 'My' else p['name'])

    def owner(self):
        name = self.get()['name']
        if name == 'My': return 'Your'
        return name + ('’' if name.lower().endswith('s') else '’s')

    # ---- icon and avatar
    def letter(self):
        for char in unicodedata.normalize('NFKD', self.get()['name']).upper():
            if (self.icons / f'{char}.svg').is_file() and re.fullmatch('[A-Z0-9]', char): return char
            if char.isalnum(): break
        return 'star'

    def icon(self, ext):
        name = 'star' if self.get()['name'] == 'My' else self.letter()
        return self.icons / f'{name}.{ext}'

    def set_avatar(self, data_url):
        """data_url is a data: URL, or '' to go back to the letter avatar."""
        name = ''
        if data_url:
            match = re.match(r'^data:image/(?:jpeg|png|webp|gif);base64,', data_url if isinstance(data_url, str) else '')
            if not match or len(data_url) > 5 * 1024 * 1024: raise ValueError('Choose a JPG, PNG, GIF or WebP picture under 3 MB')
            try: raw = base64.b64decode(data_url[match.end():], validate=True)
            except ValueError: raise ValueError('That picture could not be read')
            ext = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif'}.get(image_type(raw))
            if not ext: raise ValueError('That file is not a picture')
            self.images.mkdir(parents=True, exist_ok=True)
            name = f'avatar-{hashlib.sha256(raw).hexdigest()[:12]}.{ext}'
            (self.images / name).write_bytes(raw)
        old = self.get()['avatar']; self.save({'avatar': name})
        if old and old != name: (self.images / old).unlink(missing_ok=True)

    def avatar_bytes(self):
        name = self.get()['avatar']
        try: return (self.images / name).read_bytes() if name else None
        except OSError: return None

    @staticmethod
    def letter_avatar(name):
        initial = html.escape((str(name).strip() or '?')[0].upper())
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
                '<stop stop-color="#274a3a"/><stop offset="1" stop-color="#82967a"/></linearGradient></defs><rect width="240" height="240" fill="url(#g)"/>'
                '<circle cx="120" cy="120" r="88" fill="none" stroke="#f2deaf" stroke-width="4" opacity=".7"/>'
                f'<text x="120" y="158" font-family="Georgia,serif" text-anchor="middle" font-size="110" fill="#fff8e7">{initial}</text></svg>').encode()

    def public(self):
        p = self.get()
        return {k: p[k] for k in ('name', 'gamertag', 'libraries', 'features', 'share_notes', 'share_guides', 'ports', 'guide', 'overlay_off', 'theme', 'mode', 'guide_colours', 'statuses', 'status_look', 'category_tones', 'category_icons', 'category_look', 'cards', 'covers', 'own', 'rotation', 'calendar', 'feed', 'learn_saves', 'tell_updates', 'completion', 'completion_off', 'score_hidden', 'icon_style', 'tick_style', 'home', 'home_hide')} | {'status_sets': shelf.SETS, 'tones': shelf.TONES, 'night_tones': shelf.NIGHT, 'waiting': shelf.WAITING, 'countries': {k: v[0] for k, v in layout.COUNTRIES.items()},
            'icon': {'key': icons.key(self), 'ready': icons.ready(self), 'sizes': [*icons.SIZES, icons.PHONE]}, 'creator': theme.CREATOR, 'display': self.display(), 'owner': self.owner(), 'has_avatar': bool(p['avatar']), 'avatar': '/api/profile/avatar?v=' + (p['avatar'] or hashlib.sha256(self.display().encode()).hexdigest()[:8])}

    def page(self, source):
        """Fill the {{…}} markers in index.html."""
        games_only = self.get()['libraries'] == ['games']
        kind = 'Games' if games_only else 'Media'
        how = self.get()['mode']
        values = {'SCHEME': {'light': 'light', 'dark': 'dark'}.get(how, 'light dark'), 'MODE': how, 'ICONS': self.get()['icon_style'], 'TICKS': self.get()['tick_style'], 'OWNER': self.owner(), 'OWNER_UPPER': self.owner().upper(), 'KIND': kind, 'KIND_UPPER': kind.upper(), 'ICON': icons.key(self) or self.icon('svg').stem,
                  'TAGLINE': 'All your games, walkthroughs and achievements in one place.' if games_only else 'Your world of games, pages and stories, all in one place.'}
        return re.sub(r'\{\{([A-Z_]+)\}\}', lambda m: html.escape(values.get(m.group(1), ''), quote=True), source)
