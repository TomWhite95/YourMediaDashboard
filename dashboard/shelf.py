"""Statuses, their colours, and your own categories. No network, no storage: app.py saves what comes out of here.

A status someone makes up always "counts as" one of the seven below, so totals, charts, the home page and friends
keep working whatever it is called. Categories are kept in each entry, as "Cosy, Co-op".
"""
import re, unicodedata

STATUSES = ('Completed', 'In-Progress', 'Up Next', 'Backlog', 'On Hold', 'Abandoned', 'Wishlist')
ALSO = {  # older wordings, and what other programs write
    'Completed': 'completed finished read watched played', 'In-Progress': 'in progress|currently reading|currently watching|currently playing',
    'Up Next': 'up next', 'Backlog': 'backlog|not started|unplayed|unread|unwatched|owned', 'On Hold': 'on hold', 'Abandoned': 'abandoned|dropped|did not finish|dnf', 'Wishlist': 'wishlist|watchlist|reading list'}
WAITING = {'games': 'Wishlist', 'books': 'Reading List', 'movies': 'Watchlist', 'shows': 'Watchlist'}  # one status, called what fits the library
ALSO = {word: status for status, words in ALSO.items() for word in (words.split('|') if '|' in words or status in ('Up Next', 'On Hold') else words.split())}

# name: (soft background, soft text, bold background with white text). Every pair has a contrast of at least 5 to 1.
TONES = {'green': ('#dff0e0', '#2b6a43', '#2f7d4f'), 'teal': ('#d8f0ee', '#1d6663', '#1f7773'), 'blue': ('#dcebfb', '#22568f', '#2c68ad'),
         'indigo': ('#e2e5fa', '#3d469c', '#4751b3'), 'purple': ('#ecdff8', '#6b3d96', '#7a47ab'), 'pink': ('#fbdfee', '#9a2f69', '#b23a7c'),
         'red': ('#fbdfdc', '#9c342c', '#b8423a'), 'orange': ('#fde3c8', '#8a4508', '#ad5410'), 'gold': ('#fbedb8', '#705206', '#866207'),
         'brown': ('#eee2d5', '#6b4a2c', '#7b5836'), 'grey': ('#e9e9e6', '#55574f', '#65675f'), 'slate': ('#dde4e9', '#3f5566', '#4b6476')}
NIGHT = {'green': ('#1d3b28', '#a6dcb6'), 'teal': ('#173b39', '#98d9d4'), 'blue': ('#1d3552', '#acd0f5'), 'indigo': ('#2a2f56', '#c1c8f7'), 'purple': ('#3a2652', '#dabdf3'), 'pink': ('#4a2038', '#f5b5d6'),
         'red': ('#4d2320', '#f7b9b2'), 'orange': ('#4a2c10', '#f7c390'), 'gold': ('#41350d', '#ecd27a'), 'brown': ('#3d2f22', '#dfc3a5'), 'grey': ('#363733', '#cfd0c9'), 'slate': ('#2b3842', '#bcd0de')}  # the soft pair after dark
SETS = {  # in the order of STATUSES
    'clear': ('Clear', 'soft', 'green blue gold grey purple red pink'), 'bold': ('Bold', 'bold', 'green blue gold grey purple red pink'),
    'warm': ('Warm', 'soft', 'green orange gold brown slate red pink'), 'cool': ('Cool', 'soft', 'green blue purple slate indigo grey pink'),
    'apart': ('No red against green', 'bold', 'teal orange gold grey purple brown blue')}
SETS = {key: {'name': name, 'style': style, 'tones': dict(zip(STATUSES, tones.split()))} for key, (name, style, tones) in SETS.items()}
MAX_OWN, MAX_NAME, MAX_CATEGORIES, MAX_TONED = 20, 30, 40, 300


def line(value, limit):
    text = ''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in str(value if value is not None else ''))
    return ' '.join(text.split())[:limit].strip()


def plain(value): return ' '.join(re.sub(r'[-_]+', ' ', str(value or '').lower()).split())


def clean(raw):
    """The statuses someone made: [{'name', 'like'}]."""
    out, seen = [], set(ALSO)
    for row in raw if isinstance(raw, list) else []:
        name = line(row.get('name'), MAX_NAME) if isinstance(row, dict) else ''
        if name and plain(name) not in seen and row.get('like') in STATUSES: seen.add(plain(name)); out.append({'name': name, 'like': row['like']})
    return out[:MAX_OWN]


def look(raw):
    """Which colours they wear, and which are kept out of sight: {'style', 'tones': {status: tone}, 'hidden': [status]}. Anything unknown falls back to the first set."""
    raw = raw if isinstance(raw, dict) else {}; tones = raw.get('tones') if isinstance(raw.get('tones'), dict) else {}
    own = {line(k, MAX_NAME): v for k, v in list(tones.items())[:60] if isinstance(k, str) and isinstance(v, str) and v in TONES}
    hidden = {plain(n): line(n, MAX_NAME) for n in (raw.get('hidden') if isinstance(raw.get('hidden'), list) else [])[:60] if isinstance(n, str) and line(n, MAX_NAME)}
    return {'style': 'bold' if raw.get('style') == 'bold' else 'soft', 'tones': {**SETS['clear']['tones'], **own}, 'hidden': list(hidden.values())}


def tones(raw):
    """The colours chosen for categories: {name in small letters: tone}. The rest are grey."""
    return dict([(line(k, MAX_NAME + 10).lower(), v) for k, v in (raw.items() if isinstance(raw, dict) else ()) if isinstance(k, str) and line(k, MAX_NAME + 10) and isinstance(v, str) and v in TONES and v != 'grey'][:MAX_TONED])


_ONE = r'(?:[\u203c\u2049\u2122\u2139\u00a9\u00ae\u2190-\u2bff\u3030\u303d\u3297\u3299]|[\U0001F000-\U0001F1E5\U0001F200-\U0001FAFF])[\ufe0e\ufe0f]?[\U0001F3FB-\U0001F3FF]?[\U000E0020-\U000E007F]*'
EMOJI = re.compile(rf'[\U0001F1E6-\U0001F1FF]{{2}}|[0-9#*]\ufe0f?\u20e3|{_ONE}(?:\u200d{_ONE})*')


def icon(value):
    """The first emoji in what was typed or pasted, whole: a flag, a family and a skin colour are one emoji each. '' when there is none."""
    found = EMOJI.search(str(value or '')[:200]); return found.group(0) if found and len(found.group(0)) <= 40 else ''


def icons(raw):
    """The emoji chosen for categories: {name in small letters: emoji}. The rest have the plain sign."""
    return dict([(line(k, MAX_NAME + 10).lower(), icon(v)) for k, v in (raw.items() if isinstance(raw, dict) else ()) if isinstance(k, str) and line(k, MAX_NAME + 10) and isinstance(v, str) and icon(v)][:MAX_TONED])


def base(value, own=()):
    """Which of the seven a status counts as, or '' for a word nobody knows."""
    word = plain(value)
    return ALSO.get(word) or next((s['like'] for s in own if plain(s['name']) == word), '')


def named(value, own=()):
    """The status with exactly this name, written the way it is written in the list, or ''."""
    word = plain(value)
    return next((s for s in (*STATUSES, 'Watchlist', 'Reading List', *(o['name'] for o in own)) if plain(s) == word), '')


def fit(value, kind):
    """The waiting list under the name it has in this library: a book is never on a Wishlist. Anything else stays as it is."""
    return WAITING[kind] if kind in WAITING and plain(value) in {plain(w) for w in WAITING.values()} else value


def category_look(value):
    """For each library: the categories that are the only ones to be seen, and the ones out of sight. A dash stands for entries without one."""
    out = {}
    for lib, look in list(value.items())[:60] if isinstance(value, dict) else ():
        if not isinstance(lib, str) or not re.fullmatch(r'[a-z0-9-]{1,40}', lib) or not isinstance(look, dict): continue
        show, hide = (categories('\n'.join(x for x in look[k] if isinstance(x, str))) if isinstance(look.get(k), list) else [] for k in ('show', 'hide'))
        hide = [h for h in hide if h.casefold() not in {s.casefold() for s in show}]
        if show or hide: out[lib] = {'show': show, 'hide': hide}
    return out


def category_renamed(look, old, new):
    """The same, after a category got another name, or is gone."""
    swap = lambda names: [x for n in names if (x := new if n.casefold() == str(old).casefold() else n)]
    return {lib: {k: swap(v) for k, v in l.items()} for lib, l in look.items()}


def categories(value):
    """'Cosy, co-op; Cosy' -> ['Cosy', 'co-op']"""
    out = {}
    for part in re.split(r'[,;|\n]', str(value or '')):
        if name := line(part, MAX_NAME + 10): out.setdefault(name.casefold(), name)
    return list(out.values())[:MAX_CATEGORIES]


def join(names): return ', '.join(categories('\n'.join(names)))
def day(value): return value if isinstance(value, str) and re.fullmatch(r'(19|20)\d\d(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?', value) else ''


KEEP = ('status', 'categories', 'start_date', 'completed_date', 'date_unknown', 'private')  # all that editing several at once can change


def change(attrs, want, own, known):
    """One entry's fields after an edit of several at once. known: {'here', 'got', 'played', 'first', 'last'}, the days we can tell.
    date_unknown: somebody said they don't know when they finished it, so nobody asks again."""
    out = dict(attrs)
    if status := named(want.get('status'), own): out['status'] = status
    drop = {c.casefold() for c in categories(join(want.get('remove') or []))}; now = categories(out.get('categories'))
    kept = [c for c in now if c.casefold() not in drop]
    if want.get('add') or kept != now: out['categories'] = join(kept + [str(c) for c in want.get('add') or []])
    if want.get('private') in ('yes', 'no'): out['private'] = 'yes' if want['private'] == 'yes' else ''
    for field, allowed in (('completed_date', ('played', 'last')), ('start_date', ('here', 'got', 'first'))):
        how = want.get(field) if isinstance(want.get(field), dict) else {}
        if field == 'completed_date' and base(out.get('status'), own) != 'Completed': continue
        if how.get('how') == 'clear':
            out[field] = ''
            if field == 'completed_date': out['date_unknown'] = 'yes'
            continue
        found = day(out.get('completed_date')) if how.get('how') == 'same' and field == 'start_date' else day(known.get(how['how'])) if how.get('how') in allowed else str(out.get('year') or '') if how.get('how') == 'year' and re.fullmatch(r'(?:19|20)\d\d', str(out.get('year') or '')) else day(how.get('day')) if how.get('how') == 'day' else ''
        if found and not (want.get('keep') is not False and str(out.get(field) or '').strip()):
            out[field] = found
            if field == 'completed_date': out.pop('date_unknown', None)
    return out
