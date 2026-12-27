"""What the home page and the calendar look like for this person: the order and contents of the current rotation, what the feed
shows, and how often release dates are looked up. Only cleaning here; app.py and the profile keep it."""
import re

LIBRARIES = ('games', 'shows', 'books', 'movies')     # the order a new rotation starts in
FACTS = ('sub', 'start', 'time', 'progress', 'next', 'left', 'platform', 'rating', 'categories', 'button')
WHICH = ('active', 'open', 'all')
EVERY = {'half': 12 * 3600, 'day': 24 * 3600, 'week': 7 * 24 * 3600, 'off': 0}
# Where a film or game comes out first differs per country. The numbers are Wikidata's.
COUNTRIES = {'GB': ('United Kingdom', 'Q145'), 'US': ('United States', 'Q30'), 'IE': ('Ireland', 'Q27'), 'CA': ('Canada', 'Q16'), 'AU': ('Australia', 'Q408'), 'NZ': ('New Zealand', 'Q664'),
             'DE': ('Germany', 'Q183'), 'FR': ('France', 'Q142'), 'NL': ('Netherlands', 'Q55'), 'BE': ('Belgium', 'Q31'), 'ES': ('Spain', 'Q29'), 'IT': ('Italy', 'Q38'), 'PT': ('Portugal', 'Q45'),
             'SE': ('Sweden', 'Q34'), 'NO': ('Norway', 'Q20'), 'DK': ('Denmark', 'Q35'), 'FI': ('Finland', 'Q33'), 'PL': ('Poland', 'Q36'), 'BR': ('Brazil', 'Q155'), 'IN': ('India', 'Q668'), 'JP': ('Japan', 'Q17')}


def ids(value): return list(dict.fromkeys(i for i in (value if isinstance(value, list) else [])[:5000] if type(i) is int and i > 0))


def rotation(raw):
    """[{'key', 'show', 'which', 'hidden', 'order', 'off'}] in the order the rows are shown. show None: the usual things."""
    out, seen = [], set()
    for row in (raw if isinstance(raw, list) else [])[:60]:
        key = row.get('key') if isinstance(row, dict) else None
        if not isinstance(key, str): continue
        if key not in LIBRARIES and not re.fullmatch(r'own-[a-z0-9]{4,16}', key):  # own-…: a library somebody made; see ownlibs.py
            if not key.startswith('cat:') or not key[4:].strip(): continue
            key = 'cat:' + ' '.join(key[4:].split())[:40]
        if key.lower() in seen: continue
        seen.add(key.lower())
        show = [f for f in FACTS if f in row['show']] if isinstance(row.get('show'), list) else None
        out.append({'key': key, 'show': show, 'which': row.get('which') if row.get('which') in WHICH else 'open', 'hidden': ids(row.get('hidden')), 'order': ids(row.get('order')), 'off': row.get('off') is True})
    return out[:30]


def renamed(rows, old, new):
    """The same rows after a category got another name, or lost it."""
    out = []
    for row in rows:
        if row['key'].lower() == 'cat:' + str(old).lower():
            if not new: continue
            row = {**row, 'key': 'cat:' + new}
        out.append(row)
    return rotation(out)


def calendar(raw):
    raw = raw if isinstance(raw, dict) else {}
    return {'every': raw.get('every') if raw.get('every') in EVERY else 'day', 'country': raw.get('country') if raw.get('country') in COUNTRIES else ''}


def feed(raw):
    """libraries None: every library that is switched on. who: a championship to show there instead of one friend."""
    raw = raw if isinstance(raw, dict) else {}; some = raw.get('libraries')
    return {'libraries': [k for k in LIBRARIES if k in some] if isinstance(some, list) else None, 'who': raw['who'] if isinstance(raw.get('who'), str) and re.fullmatch('[0-9a-f]{16}', raw['who']) else ''}
