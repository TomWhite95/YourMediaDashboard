"""Ready-made guides that people have shared, kept as issues in this project's own GitHub repository.

One issue per guide, with the label "guide", titled with the game, and with its guide type after a dash if it has one. The file is
attached to it, or kept in this repository and linked. Only the project's owner can give an issue that label. The whole list is fetched and searched here, so GitHub never learns what anyone looks for.
Nothing is asked until the page is opened, and nothing about the person is sent.
"""
import json, os, re, threading, time, unicodedata, urllib.error, urllib.request
from urllib.parse import unquote, urlsplit

import guidein, guides, playsync

REPO = 'TomWhite95/YourMediaDashboard'
HOME = f'https://github.com/{REPO}/issues/1'
_TEST = os.environ.get('MEDIA_READY_TEST', '')  # the tests' stand-in for GitHub, on this PC only
_TEST = _TEST if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', _TEST) else ''
API = (_TEST or 'https://api.github.com') + f'/repos/{REPO}/issues'
HOSTS = re.compile(r'(?:api\.)?github\.com|raw\.githubusercontent\.com|objects\.githubusercontent\.com|github-production-(?:repository-file|user-asset)-[0-9a-f]{4,12}\.s3\.amazonaws\.com')
FILE = re.compile(r'https://github\.com/(?:user-attachments|' + re.escape(REPO) + r')/files/(\d{1,15})/([\w.%+,~-]{1,300})', re.I)
KEPT = re.compile(r'https://github\.com/' + re.escape(REPO) + r'/(?:blob|raw)/([\w.-]{1,80})/((?:[\w.%+~-]{1,120}/){0,8}[\w.%+,~-]{1,200}\.(?:zip|html?|txt))(?=[)\s"\'>?#]|$)', re.I)  # a file in the repository itself
KINDS = ('zip', 'html', 'htm', 'txt')
LOCK = threading.Lock()
_list = {'at': 0, 'guides': None}


def allowed(url):
    if _TEST and url.startswith(_TEST + '/'): return True
    part = urlsplit(url); return part.scheme == 'https' and part.port in (None, 443) and not part.username and bool(HOSTS.fullmatch(part.hostname or ''))


class Redirects(urllib.request.HTTPRedirectHandler):
    """GitHub hands files over from an address of its own. Nowhere else is followed."""
    def redirect_request(self, request, fp, code, message, headers, url):
        if not allowed(url): raise ValueError('GitHub pointed to another website for that file, so it was not fetched.')
        return super().redirect_request(request, fp, code, message, headers, url)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': 'YourMediaDashboard', 'Accept': 'application/vnd.github+json' if '/issues' in url else '*/*'})
    try:
        with urllib.request.build_opener(Redirects).open(request, timeout=25) as r: raw = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        if e.code == 429 or e.code == 403 and e.headers.get('x-ratelimit-remaining') == '0':
            reset = e.headers.get('x-ratelimit-reset') or ''
            raise ValueError('GitHub allows only so many questions an hour from one connection. Try again ' + (time.strftime('after %H:%M.', time.localtime(int(reset) + 60)) if re.fullmatch(r'\d{9,11}', reset) else 'later.'))
        if e.code in (404, 410): raise ValueError('That isn’t on GitHub any more.')
        raise ValueError(f'GitHub returned an error ({e.code}). Try again later.')
    except OSError: raise ValueError('Could not reach GitHub from this PC. Check its internet connection.')
    if len(raw) > limit: raise ValueError('That file is too big to be a guide.')
    return raw


# ---------------------------------------------------------------- understanding an issue

def line(text, limit=200):
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', str(text or ''))  # a link keeps its words
    text = ''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in re.sub(r'<[^>]*>', '', text))
    return ' '.join(re.sub(r'[*_`]{1,3}(?=\S)|(?<=\S)[*_`]{1,3}', '', text).split())[:limit]


def plain(text): return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKD', str(text or '').lower().replace('’', '').replace("'", ''))))


def pick(options, text):
    """'Main Story' -> 'Main Story Only'. '' when it is none of them."""
    word = plain(text)
    return next((name for name, _ in options.values() if word and (plain(name) == word or plain(name).startswith(word + ' ') or word.startswith(plain(name)))), '')


LABELS = {'game and platform': 'both', 'game': 'game', 'platform': 'platform', 'guide type': 'type', 'type': 'type', 'voice': 'voice', 'made by': 'by', 'author': 'by', 'creator': 'by',
          'needs dlc or online play': 'needs', 'needs dlc': 'needs', 'dlc': 'needs', 'score': 'score', 'artwork': 'artwork', 'dlc or online play': 'needs', 'sources': 'sources', 'source': 'sources', 'online or offline': 'online', 'controller support': 'pad', 'cover': 'cover'}


def details(body):
    """The details under their names, whether written as "**Voice:** Epic", in a list, or under headings."""
    out, now = {'about': []}, None
    for row in re.sub(r'<!--.*?-->', '', str(body or '')[:60000], flags=re.S).splitlines():
        bare = re.sub(r'^\s*(?:[-*+]\s+|#{1,6}\s+|>\s*)*', '', row).strip()
        if not bare:
            if now and out[now]: now = None  # a detail ends at an empty line; the file link comes after
            continue
        name, colon, value = re.sub(r'\*\*|__', '', bare).partition(':'); key = LABELS.get(plain(name))
        if key and (colon or row.lstrip().startswith(('#', '**', '- **', '* **'))): now = key; out.setdefault(key, []); bare = value.strip()
        elif row.lstrip().startswith('#'): now = None
        if now and bare and '_No response_' not in bare and not FILE.search(bare): out[now].append(bare)
        # The first ordinary words, before any detail, say what the guide is.
        elif not now and len(out) == 1 and not out['about'] and not re.match(r'\s*(?:#|[-*+]\s|!\[|---|\||```)', row) and not FILE.search(row) and not KEPT.search(row): out['about'].append(bare)
    return out


def cells(row): return [line(x, 400) for x in row.strip().strip('|').split('|')]


def table(body):
    """{name: value} from the small tables on a guide's page: one name per row in bold, or the names on top with one row under them."""
    rows = [l for l in re.sub(r'<!--.*?-->', '', str(body or '')[:60000], flags=re.S).splitlines()]; out = {}
    for i, row in enumerate(rows):
        if not row.lstrip().startswith('|'): continue
        side = re.match(r'\s*\|\s*\*\*([^|*]{1,60})\*\*\s*\|(.*)', row)
        if side: out.setdefault(plain(side.group(1)), cells(side.group(2))[0]); continue
        if i + 2 < len(rows) and re.fullmatch(r'\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*', rows[i + 1]) and rows[i + 2].lstrip().startswith('|') and '**' not in rows[i + 2].split('|')[1]:
            for name, value in zip(cells(row), cells(rows[i + 2])):
                if name: out.setdefault(plain(name), value)
    return out


TESTED = ('hardly', 'partly', 'mostly', 'finished')   # in docs/AUTOMATIC-GUIDES.md, from least to most


def yes(text): word = (plain(text).split() or [''])[0]; return True if word == 'yes' else False if word in ('no', 'none') else None


def automatic(facts):
    """What the page of a guide that ticks itself says about that."""
    words = plain(facts.get('tested')).split(); done = re.match(r'\D{0,20}(\d{1,5}) of (\d{1,5})', facts.get('ticks itself', ''))
    return {'tested': next((t for t in TESTED if t in words[:2]), ''), 'ticks': [int(n) for n in done.groups()] if done and int(done.group(1)) <= int(done.group(2)) else None,
            **{key: facts.get(name, '')[:limit] for key, name, limit in (('was', 'what was tested', 300), ('left', 'not tested yet', 300), ('version', 'exact version', 200), ('others', 'other versions', 200), ('hand', 'still by hand', 400), ('mods', 'needs mods or a port', 200), ('known', 'known problems', 300), ('checked', 'last checked', 80))}}


def understand(issue):
    """One entry of the list, or None when it isn't one. Everything here was typed by other people, so it is only ever shown as text."""
    if not isinstance(issue, dict) or 'pull_request' in issue or type(issue.get('number')) is not int: return None
    if not any(isinstance(l, dict) and str(l.get('name', '')).lower() == 'guide' for l in issue.get('labels') or []): return None
    body = str(issue.get('body') or ''); got = details(body); one = lambda key, limit=200: line(' '.join(got.get(key, [])[:3]), limit)
    title = line(issue.get('title')); parts = re.split(r'\s+[-–—:|]\s+(?=[^-–—:|]*$)', title); kind = pick(guides.TYPES, parts[1]) if len(parts) == 2 else ''
    game, platform = (parts[0] if kind else title), one('platform', 80)
    if not platform and got.get('both'):
        both = one('both'); rest = both[len(game):] if both.lower().startswith(game.lower()) else (re.split(r',|\(| on | [-–—|] ', both, maxsplit=1) + [''])[1]
        platform = re.sub(r'^(?:on|for)\b', '', rest.strip(' ,()-–—|/:')).strip(' ,()')[:80]
    files = [(m.group(0), unquote(m.group(2))) for m in FILE.finditer(body)]
    # Files kept in the repository are only ever read from this repository, never from an address someone typed.
    files += [(f'https://raw.githubusercontent.com/{REPO}/{m.group(1)}/{m.group(2)}', unquote(m.group(2).split('/')[-1])) for m in KEPT.finditer(body) if '..' not in unquote(m.group(2)).split('/')]
    files = [f for kind_ in KINDS for f in files if f[1].lower().endswith('.' + kind_)]
    needs = one('needs', 160); user = issue.get('user') if isinstance(issue.get('user'), dict) else {}
    marks = {str(l.get('name', '')).lower() for l in issue['labels'] if isinstance(l, dict)}; checked = 'guide-verified' in marks  # only the project's owner can add labels
    facts = table(body); auto = automatic(facts) if checked and 'guide-automatic' in marks else None  # a guide nobody checked can't read a save
    # Where the achievements come from, and what ticks them (docs/AUTOMATIC-GUIDES.md). None of these: all custom, and by hand.
    ways = [way for way in ('steam', 'retro', 'blended') if f'guide-{way}' in marks]
    pad = yes(facts.get('controller support') or one('pad')); pad = True if pad is None and re.search(r'\b(?:use|with) a controller in this guide|controller support built in', body[:60000], re.I) else pad
    many = re.search(r'\b(\d{1,5}) achievements\b', one('about', 600).replace(',', '')); online = plain(facts.get('online or offline') or one('online')); likes = (issue.get('reactions') or {}).get('+1') if isinstance(issue.get('reactions'), dict) else 0
    return {'n': issue['number'], 'verified': checked, 'game': (one('game') or game)[:150], 'platform': platform, 'type': kind or pick(guides.TYPES, one('type')), 'voice': pick(guides.VOICES, one('voice')) or one('voice', 60),
            'by': one('by', 80) or line(user.get('login'), 80), 'needs': '' if re.match(r'(?:no|none|n a)\b', plain(needs)) else needs, 'cover': one('cover', 600), 'sources': '' if plain(one('sources')) == 'listed inside the guide' else one('sources', 300), 'score': one('score', 120), 'about': one('about', 300), 'at': str(issue.get('created_at') or '')[:10],
            'auto': auto, 'steam': 'steam' in ways, 'retro': 'retro' in ways, 'blended': 'blended' in ways, 'count': int(many.group(1)) if many else auto['ticks'][1] if auto and auto['ticks'] else 0, 'pad': pad, 'offline': True if online.startswith('offline') else False if online else None, 'likes': likes if type(likes) is int and 0 < likes < 10 ** 7 else 0,
            'file': files[0][0] if files else '', 'name': files[0][1][:200] if files else ''}


# ---------------------------------------------------------------- what the page asks for

def listing(fresh=False):
    """Every shared guide, by game. Kept for ten minutes, and kept on when GitHub can't be reached."""
    with LOCK:
        if _list['guides'] is None or time.time() - _list['at'] > (20 if fresh else 600):
            try:
                rows = []
                for page in range(1, 11):
                    part = json.loads(fetch(f'{API}?labels=guide&state=all&per_page=100&page={page}', 12 * 1024 * 1024))
                    if not isinstance(part, list): raise ValueError('GitHub sent an unreadable reply. Try again later.')
                    rows += part
                    if len(part) < 100: break
                _list.update(at=time.time(), guides=sorted(filter(None, map(understand, rows)), key=lambda g: (plain(g['game']), -g['n'])))
            except ValueError as error:
                if _list['guides'] is None or fresh: raise ValueError(str(error) if 'JSON' not in type(error).__name__ else 'GitHub sent an unreadable reply. Try again later.')
        return _list['guides']


def public(guide): return {**{k: v for k, v in guide.items() if k not in ('file', 'name')}, 'ready': bool(guide['file']), 'url': f'https://github.com/{REPO}/issues/{guide["n"]}'}


def raw_of(number):
    """(what the list says about a guide, its file as it is)."""
    guide = next((g for g in listing() if g['n'] == number), None)
    if not guide: raise ValueError('That guide isn’t in the list any more.')
    if not guide['file']: raise ValueError('That guide has no file that can be used. Open its page on GitHub to see more.')
    raw = fetch(re.sub(r'^https://(?:raw\.githubusercontent|github)\.com', _TEST, guide['file']) if _TEST else guide['file'], guidein.LIMIT)
    return guide, raw


def take(number):
    """Fetch one guide and look at it the same way as a file someone chose."""
    guide, raw = raw_of(number); out = guidein.read(guide['name'], raw)
    if not out['whole']: raise ValueError('The end of that guide is missing, so it was not added. Its page on GitHub may say more.')
    playsync.came_from(raw, guide['verified'])  # a map from a guide nobody has checked is not used
    return {**out, 'game': out['game'] or guide['game'], 'by': guide['by']}
