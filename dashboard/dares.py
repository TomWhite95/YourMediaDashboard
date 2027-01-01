"""Dares: sealed, silly things to do in a game, which turn up one at a time after an objective. Never any points.

They come from guide-builder/packs/dares-*.txt, whose top explains the format, or from the guide itself when an AI picked them for that game.
What kind of game it is comes from Wikipedia, then from the tags players give it on Steam, and otherwise from the person. What fits is worked
out here, by rules. app.py keeps the state of each guide as JSON in the table "dares"; nothing in here knows about the database.
Python standard library only.
"""
import html, json, math, random, re, time
from functools import lru_cache
from urllib.parse import quote

import lookup, packs, steam

LIMIT = 140
WAIT = 60   # seconds after the objective: the achievement goes first, and then there's a moment to play
# One dare for every so many objectives, with a least and a most.
OFTEN = {'regular': ('Regular, keep things fresh', 8, 3, 25), 'now': ('Every now and then', 15, 2, 12), 'rarely': ('Rarely', 30, 1, 6)}
SAID = {'any': 'Could be anything', 'world': 'Could be anything', 'shooter': 'It’s a shooter', 'platformer': 'It’s a platformer', 'fighting': 'It’s a fighting game', 'stealth': 'It’s a stealth game', 'horror': 'It’s a horror game', 'survival': 'It’s a survival game',
        'openworld': 'It’s an action game', 'adventure': 'It’s an adventure', 'puzzle': 'It’s a puzzle game', 'rpg': 'It’s an RPG', 'building': 'It’s a building game', 'life': 'It’s a life sim', 'driving': 'It’s a racing game', 'flying': 'It’s about flying',
        'strategy': 'It’s a strategy game', 'sport': 'It’s a sports game', 'shmup': 'It’s a shoot ’em up', 'lightgun': 'It’s a light gun game', 'online': 'It’s a competitive game', 'metroidvania': 'It’s a metroidvania', 'brawler': 'It’s a beat ’em up',
        'immersive': 'It’s an immersive sim', 'sandbox': 'It’s a sandbox', 'soulslike': 'It’s a soulslike', 'visualnovel': 'It’s a visual novel', 'pointclick': 'It’s a point and click', 'matching': 'It’s a matching game', 'jrpg': 'It’s a Japanese RPG',
        'roguelike': 'It’s a roguelike', 'tactics': 'It’s turn-based tactics', 'crawler': 'It’s a dungeon crawler', 'creature': 'It’s about collecting creatures', 'mmo': 'It’s an online RPG', 'zoo': 'It’s a zoo builder', 'city': 'It’s a city builder',
        'tycoon': 'It’s a business sim', 'farming': 'It’s a farming game', 'god': 'It’s a god game', 'pet': 'It’s a pet game', 'kart': 'It’s a kart racer', 'vehicular': 'It’s vehicle combat', 'lorry': 'It’s about driving for work', 'rtt': 'It’s real-time tactics',
        'grand': 'It’s grand strategy', 'towerdef': 'It’s tower defence', 'football': 'It’s football', 'golf': 'It’s golf', 'skate': 'It’s a skating game', 'ring': 'It’s wrestling or boxing', 'teamsports': 'It’s a team sport', 'manager': 'It’s a management game',
        'pubsports': 'It’s a pub sport', 'cards': 'It’s cards or a board game', 'rhythm': 'It’s a music game', 'party': 'It’s a party game', 'arcade': 'It’s an arcade game', 'idle': 'It’s an idle game', 'artwalk': 'It’s a walking sim'}
# The 12 boxes, when it's wrong or nobody knows: name, the sections without a smaller kind, and the smaller kinds.
BOXES = [
    ('Shooting', ['shooter'], [('Light gun', 'lightgun'), ('Shoot ’em up', 'shmup'), ('Online', 'online'), ('Immersive sim', 'immersive')]),
    ('Fighting or sneaking', ['fighting', 'stealth'], [('Beat ’em up', 'brawler'), ('Wrestling or boxing', 'ring'), ('Stealth', 'stealth'), ('Commandos sort', 'rtt')]),
    ('Exploring and RPGs', ['openworld', 'rpg'], [('Open world', 'openworld'), ('Japanese RPG', 'jrpg'), ('Soulslike', 'soulslike'), ('Dungeons', 'crawler'), ('Creatures', 'creature'), ('Online RPG', 'mmo')]),
    ('Jumping about', ['platformer'], [('Metroidvania', 'metroidvania'), ('Roguelike', 'roguelike')]),
    ('Scary or surviving', ['horror', 'survival'], [('Horror', 'horror'), ('Survival', 'survival'), ('Minecraft sort', 'sandbox')]),
    ('Stories and puzzles', ['adventure', 'puzzle'], [('Point and click', 'pointclick'), ('Visual novel', 'visualnovel'), ('Puzzles', 'puzzle'), ('Matching', 'matching'), ('Just walking', 'artwalk')]),
    ('Building and looking after', ['building', 'life'], [('Zoo or theme park', 'zoo'), ('City', 'city'), ('Business', 'tycoon'), ('Farm', 'farming'), ('Pets', 'pet'), ('Playing God', 'god'), ('Everyday life', 'life')]),
    ('Driving or flying', ['driving', 'flying'], [('Karts', 'kart'), ('Car combat', 'vehicular'), ('Lorries and trains', 'lorry'), ('Planes and space', 'flying')]),
    ('Strategy', ['strategy'], [('Taking turns', 'tactics'), ('Commandos sort', 'rtt'), ('Empires', 'grand'), ('Tower defence', 'towerdef')]),
    ('Sport', ['sport'], [('Football', 'football'), ('Golf', 'golf'), ('Skating', 'skate'), ('Wrestling or boxing', 'ring'), ('Team sports', 'teamsports'), ('Manager', 'manager'), ('Pub sports', 'pubsports')]),
    ('Cards, music or party', ['cards', 'rhythm', 'party', 'arcade', 'idle'], [('Cards', 'cards'), ('Music', 'rhythm'), ('Party or quiz', 'party'), ('Arcade', 'arcade'), ('Idle', 'idle')]),
    ('No idea', [], [])]
# A genre that leads to two sections, one inside the other, is the bigger one unless the game itself says otherwise.
HINTS = {'zoo': r'zoo|theme park|amusement park|aquarium|roller ?coaster', 'tactics': r'tactics|tactical role', 'lorry': r'truck|lorry|lorries|train|bus|tractor|railway', 'online': r'multiplayer|online', 'puzzle': r'puzzle'}
# What players call things on Steam. Steam's own genres, such as Indie, say too little.
TAGS = {'fps': 'shooter', 'third-person shooter': 'shooter', 'shooter': 'shooter', 'tactical': '', 'arena shooter': 'shooter', 'boomer shooter': 'shooter', 'platformer': 'platformer', '2d platformer': 'platformer', '3d platformer': 'platformer', 'precision platformer': 'platformer', 'puzzle platformer': 'platformer', 'side scroller': '',
        'fighting': 'fighting', '2d fighter': 'fighting', '3d fighter': 'fighting', "beat 'em up": 'brawler', 'hack and slash': 'brawler', 'spectacle fighter': 'brawler', 'stealth': 'stealth', 'horror': 'horror', 'psychological horror': 'horror', 'survival horror': 'horror', 'survival': 'survival', 'open world survival craft': 'sandbox', 'sandbox': 'sandbox',
        'open world': 'openworld', 'action-adventure': 'openworld', 'adventure': '', 'point & click': 'pointclick', 'hidden object': 'pointclick', 'visual novel': 'visualnovel', 'interactive fiction': 'visualnovel', 'text-based': 'visualnovel', 'dating sim': 'visualnovel', 'puzzle': 'puzzle', 'logic': 'puzzle', 'match 3': 'matching', 'rpg': 'rpg', 'action rpg': 'rpg',
        'jrpg': 'jrpg', 'party-based rpg': 'rpg', 'crpg': 'rpg', 'souls-like': 'soulslike', 'metroidvania': 'metroidvania', 'roguelike': 'roguelike', 'roguelite': 'roguelike', 'action roguelike': 'roguelike', 'dungeon crawler': 'crawler', 'looter shooter': 'crawler', 'creature collector': 'creature', 'mmorpg': 'mmo', 'massively multiplayer': 'mmo',
        'city builder': 'city', 'colony sim': 'city', 'base building': 'building', 'building': 'building', 'management': 'tycoon', 'automation': 'tycoon', 'farming sim': 'farming', 'agriculture': 'farming', 'life sim': 'life', 'god game': 'god', 'racing': 'driving', 'automobile sim': 'driving', 'driving': 'driving', 'combat racing': 'vehicular', 'mechs': 'vehicular', 'tanks': 'vehicular',
        'flight': 'flying', 'space sim': 'flying', 'trains': 'lorry', 'transportation': 'lorry', 'strategy': 'strategy', 'rts': 'strategy', 'turn-based strategy': 'strategy', 'turn-based tactics': 'tactics', 'tactical rpg': 'tactics', 'real time tactics': 'rtt', 'grand strategy': 'grand', '4x': 'grand', 'tower defense': 'towerdef', 'auto battler': 'towerdef', 'sports': 'sport',
        'football (soccer)': 'football', 'soccer': 'football', 'golf': 'golf', 'mini golf': 'golf', 'skateboarding': 'skate', 'snowboarding': 'skate', 'bmx': 'skate', 'wrestling': 'ring', 'boxing': 'ring', 'basketball': 'teamsports', 'football (american)': 'teamsports', 'hockey': 'teamsports', 'baseball': 'teamsports', 'cricket': 'teamsports', 'rugby': 'teamsports',
        'tennis': 'pubsports', 'pool': 'pubsports', 'bowling': 'pubsports', 'snooker': 'pubsports', 'card game': 'cards', 'card battler': 'cards', 'deckbuilding': 'cards', 'board game': 'cards', 'gambling': 'cards', 'solitaire': 'cards', 'rhythm': 'rhythm', 'party game': 'party', 'trivia': 'party', 'typing': 'party', 'arcade': 'arcade', 'pinball': 'arcade',
        'idler': 'idle', 'clicker': 'idle', 'walking simulator': 'artwalk', "shoot 'em up": 'shmup', 'bullet hell': 'shmup', 'twin stick shooter': 'shmup', 'top-down shooter': 'shmup', 'battle royale': 'online', 'moba': 'online', 'hero shooter': 'online', 'immersive sim': 'immersive', 'on-rails shooter': 'lightgun'}
FLAT = re.compile(r'\b(?:side[- ]scroll(?:er|ing)|2(?:\.5)?d\b|top[- ]down|isometric|text[- ]based)', re.I)
STREET = re.compile(r'\b(?:street|indoor|five[- ]a[- ]side|futsal)\b', re.I)
# Words on the game's page that say it has something. Whole words, and one or many are the same.
CLUES = [(r'drives?|driving|cars?|vehicles?', ('vehicle', 'roads')), (r'squads?|teammates?|co-?op', ('friends',)), (r'animals?', ('animals',)), (r'horses?', ('animals', 'mount')), (r'swims?|swimming', ('water',)), (r'magic|spells?', ('magic',)), (r'costumes?|outfits?|disguises?', ('clothes',))]
LINE = re.compile(r'^c([12])\s+(.+?)\s+::\s+(.+?)\s+\|\s*(\w+)\s*\|\s*(.+?)\s*$')


@lru_cache(maxsize=1)
def sections():
    """{key: {'name', 'in', 'has', 'wiki', 'dares'}}"""
    out, now = {}, None
    for text in packs.files('dares-*.txt'):
        for raw in text.splitlines():
            raw = raw.strip()
            if not raw or raw.startswith('#'): continue
            if raw.startswith('=='):
                parts = [p.strip() for p in raw[2:].split('|')]; named = {k: [w.strip() for w in v.split(',') if w.strip() not in ('', '-')] for k, _, v in (p.partition(':') for p in parts[2:])}
                now = out.setdefault(parts[0], {'name': parts[1] if len(parts) > 1 else parts[0], 'in': [k for k in named.get('in', []) if k != parts[0]], 'has': set(named.get('has', [])), 'wiki': [w.lower() for w in named.get('wiki', [])], 'dares': []}); key = parts[0]
            elif now is not None and (m := LINE.match(raw)):
                needs = [n for n in (x.strip() for x in m[5].split(',')) if n not in ('', '-')]
                now['dares'].append({'id': f'{key}:{packs.slug(m[2])}', 'title': packs.line(m[2], 60), 'text': packs.line(m[3], 200), 'size': int(m[1]), 'long': m[4], 'needs': needs})
    return out


@lru_cache(maxsize=1)
def known():
    """{title and text: dare}, to see whether one that says it's from the pack really is."""
    return {(packs.key(d['title']), packs.key(d['text'])): d for s in sections().values() for d in s['dares']}


def groups_of(keys):
    """The bigger groups these sections are in, and the groups those are in."""
    out, todo = [], list(keys)
    while todo:
        for up in sections().get(todo.pop(0), {}).get('in', []):
            if up != 'any' and up not in keys and up not in out: out.append(up); todo.append(up)
    return out


# ---------------------------------------------------------------- what kind of game is it

def plain_genre(text): return re.sub(r'\b(?:video )?games?\b', '', str(text).lower()).replace('-', ' ').replace('  ', ' ').strip()


BARE = {'wrestling', 'boxing', 'golf', 'pool', 'darts', 'dance', 'rally', 'rugby', 'snooker', 'bowling', 'soccer', 'poker', 'stealth', 'mecha', 'clicker', 'educational', 'esports', 'mixed martial arts', 'professional wrestling'}   # in a sentence these can be about anything


@lru_cache(maxsize=1)
def phrases():
    """[(the words, whether "game" has to follow, the sections)], the longest first, so a light gun shooter isn't a shooter as well."""
    out = {}
    for key, s in sections().items():
        for phrase in s['wiki']: out.setdefault((plain_genre(phrase), 'game' in phrase or phrase in BARE), []).append(key)
    return sorted(((p, game, keys) for (p, game), keys in out.items() if len(p) > 1), key=lambda x: (-len(x[0]), x[1]))


def sections_in(text, parts=False):
    """{section: score}. parts: a list of genres, in which "Action" alone is an action game. In a sentence the word "game" has to follow."""
    score = {}
    for low in ([p.strip() for p in str(text).split(',')] if parts else [str(text)]):
        low = ' ' + re.sub(r"[^a-z0-9' ]+", ' ', low.lower().replace('’', "'").replace('-', ' ')) + ' '; low = re.sub(r' +', ' ', low)
        for phrase, game, keys in phrases():
            pattern = rf" {re.escape(phrase)}(?= (?:video )?games? )" if game and not (parts and low.strip() in (phrase, f'{phrase} game', f'{phrase} video game')) else rf' {re.escape(phrase)}(?= )'
            if not re.search(pattern, low): continue
            low = re.sub(pattern, ' |', low)
            for key in keys:
                inside = any(other != key and other in groups_of([key]) for other in keys)
                if (inside or len(keys) > 1 and key in HINTS) and not re.search(HINTS.get(key, r'(?!)'), text, re.I): continue
                score[key] = score.get(key, 0) + 1 + len(phrase) / 20
    return score


def choose(score):
    """At most three. A bigger group isn't named next to a smaller one that is in it: its dares come along anyway."""
    ups = {u for k in score for u in groups_of([k])}; return sorted((k for k in score if k not in ups), key=lambda k: -score[k])[:3]


def clues_in(text): return sorted({n for words, needs in CLUES if re.search(rf'\b(?:{words})\b', text, re.I) for n in needs})


def from_wikipedia(title):
    """What its article says, or None when there is none, or none about a game with this name."""
    asked = set(packs.key(title).split()); found = None
    for page in lookup.pages('games', title)[:5]:
        have = set(packs.key(lookup.bare(str(page.get('title', '')))).split())
        if asked and have == asked: found = page; break
        if found is None and asked and len(asked & have) / len(asked | have) >= .75: found = page
    if not found: return None
    name = str(found.get('title', '')); genre = ''
    if not re.search(r'game', f'{found.get("description") or ""} {name}', re.I): return None
    try: genre = lookup.details('games', found['pageprops']['wikibase_item'], name)['attrs'].get('genre', '')
    except (ValueError, KeyError): pass
    data = lookup.get(lookup.WIKIPEDIA, {'action': 'query', 'titles': name, 'prop': 'extracts', 'explaintext': 1, 'redirects': 1})
    text = next((str(p.get('extract') or '') for p in data.get('query', {}).get('pages', [])), ''); top = f'{found.get("description") or ""}. {text[:420]}'
    return read(genre, top, text, 'Wikipedia says so')


def read(genre, top, text, why):
    score = {k: v * 3 for k, v in sections_in(genre, True).items()}
    for k, v in sections_in(top).items():   # its first lines can say it more exactly, but not turn it into something else
        if not genre or not score or k in score or set(groups_of([k])) & set(score): score[k] = score.get(k, 0) + v
    for k, words in HINTS.items():   # "construction and management simulation", and its first line says zoo
        if k not in score and any(u in score for u in sections()[k]['in']) and k in ('zoo',) and re.search(words, top, re.I): score[k] = max(score.values()) + 1
    keys = choose(score)
    return {'keys': keys, 'why': why, 'flat': bool(FLAT.search(f'{genre} {top}')), 'street': bool(STREET.search(f'{genre} {top}')), 'clues': clues_in(text), 'told': False} if keys else None


def steam_app(title, appid=0):
    """Its number on Steam, from the shop's own search. Only one with the same name."""
    if appid: return appid
    found = json.loads(steam.fetch(f'https://store.steampowered.com/api/storesearch/?term={quote(title[:120])}&l=english&cc=GB'))
    return next((int(g['id']) for g in found.get('items') or [] if isinstance(g, dict) and g.get('type') == 'app' and packs.key(g.get('name')) == packs.key(title)), 0)


def from_steam(title, appid=0):
    appid = steam_app(title, appid)
    if not appid: return None
    page = steam.fetch(f'https://store.steampowered.com/apphoverpublic/{int(appid)}?l=english').decode('utf-8', 'replace')
    tags = [html.unescape(t).strip() for t in re.findall(r'class="app_tag"[^>]*>\s*([^<]{1,40}?)\s*<', page)][:20]; score = {}
    for n, t in enumerate(tags):
        key = TAGS.get(t.lower())
        if key: score[key] = score.get(key, 0) + 1 - n * .03
    if 'zoo' not in score and ({'building', 'tycoon'} & set(score)) and re.search(HINTS['zoo'], title + ' '.join(tags), re.I): score['zoo'] = 3
    keys = choose(score); said = ', '.join(tags)
    return {'keys': keys, 'why': 'Steam says so', 'flat': bool(FLAT.search(said)), 'street': bool(STREET.search(f'{said} {title}')), 'clues': clues_in(said), 'told': False} if keys else None


_asked = {}


def kind_of(title, appid=0):
    """Wikipedia first, then Steam. None when neither knows, and ValueError only when neither could be asked."""
    key = (packs.key(title), appid)
    if key in _asked and time.time() - _asked[key][0] < 86400: return _asked[key][1]
    wrong = 0; found = None
    for ask in (lambda: from_wikipedia(title), lambda: from_steam(title, appid)):
        try: found = ask()
        except (ValueError, KeyError, TypeError, AttributeError): wrong += 1; continue   # a SteamError is a ValueError
        if found: break
    if found or not wrong:
        if len(_asked) > 300: _asked.clear()
        _asked[key] = (time.time(), found)
    return found


def told(box, small=None):
    """What the person said it is."""
    name, keys, smaller = BOXES[box]; one = next(((n, k) for n, k in smaller if n == small), None)
    return {'keys': [one[1]] if one else list(keys), 'said': one[0] if one else 'Could be anything' if box == len(BOXES) - 1 else name, 'why': 'Because you said so', 'box': box, 'small': one[0] if one else '', 'flat': False, 'street': False, 'clues': [], 'told': True}


def box_of(kind):
    """The box that fits what was worked out, to start "My mistake" from."""
    if kind and kind.get('told'): return kind['box']
    first = ((kind or {}).get('keys') or [''])[0]
    if first == 'immersive': return 0
    return next((n for n, (_, keys, smaller) in enumerate(BOXES) if first in keys or first in [k for _, k in smaller]), -1)


def says(kind): return kind.get('said') or SAID.get((kind.get('keys') or ['any'])[0], 'Could be anything')


# ---------------------------------------------------------------- dealing

def how_many(often, objectives):
    _, every, least, most = OFTEN[often]; return max(least, min(most, math.floor(objectives / every + .5)))


def table(kind, off=(), yes=()):
    """What can be dealt for this kind of game: [(dare, pile, sure)]. pile: own, group or any."""
    own = [k for k in kind['keys'] if k in sections()]; ups = [k for k in groups_of(own) if not (k == 'world' and kind.get('flat'))]
    has = set().union(*(sections()[k]['has'] for k in [*own, *ups])) if own or ups else set()
    has = (has | set(kind.get('clues') or ()) | set(yes)) - set(off); never = set(off) | {'fullpitch' if kind.get('street') else 'street'}; fine = has | {'street' if kind.get('street') else 'fullpitch'}
    return [(d, pile, set(d['needs']) <= fine) for pile, keys in (('own', own), ('group', ups), ('any', ['any'])) for k in keys for d in sections()[k]['dares'] if not set(d['needs']) & never]


def deal(kind, n, had=(), off=(), yes=(), seed=None, without=()):
    """A hand of n. Out of five: three from the game's own sections, one from the bigger groups and one from "any". The first is always sure."""
    luck = random.Random(seed); all_ = table(kind, off, yes); had = set(had); names = {packs.key(t) for t in without}; out = []
    piles = {p: [x for x in all_ if x[1] == p] for p in ('own', 'group', 'any')}; order = ['own', 'own', 'group', 'own', 'any'] if piles['group'] else ['own', 'own', 'own', 'own', 'any']
    def draw(pile, sure):
        for where in dict.fromkeys((pile, 'own', 'group', 'any')):
            fits = [x for x in piles[where] if x[2] == sure and packs.key(x[0]['title']) not in names]
            if fits:
                new = [x for x in fits if x[0]['id'] not in had]; d = luck.choice(new or fits); names.add(packs.key(d[0]['title'])); return d
        return None
    maybes = 0
    for at in range(n):
        want_maybe = at > 0 and order[at % 5] != 'any' and maybes < math.floor((at + 1) * .4) and luck.random() < .55; got = draw(order[at % 5], not want_maybe) or draw(order[at % 5], True) or draw(order[at % 5], False)
        if not got: break
        maybes += not got[2]; out.append(card(got[0], got[2]))
    for c in out:   # a spare for everybody's one swap, always a sure one
        got = draw('own', True); c['spare'] = card(got[0], True) if got else None
    return out


def card(d, sure): return {'id': d['id'], 'title': d['title'], 'text': d['text'], 'needs': d['needs'], 'sure': bool(sure), 'after': None, 'from': 'pack', 'state': 'sealed', 'swapped': False, 'at': 0}


# ---------------------------------------------------------------- the ones an AI picked, in the guide itself

def in_guide(raw):
    """(the dares in a guide that pass the checks, what was wrong with the others)."""
    found = re.search(rb'<script\b[^>]*\bid=["\']guide-dares["\'][^>]*>(.*?)</script>', raw, re.S | re.I); wrong = []; out = []; seen = set()
    if not found: return [], []
    try: rows = json.loads(found[1].decode('utf-8', 'replace'))['dares']
    except (ValueError, KeyError, TypeError, RecursionError): return [], ['The dares in this guide can’t be read.']
    def one(d):
        if not isinstance(d, dict): return None, 'not a dare'
        title, text = (d.get(k) if isinstance(d.get(k), str) else '' for k in ('title', 'text')); title, text = title.strip(), text.strip()
        if not title or not text: return None, 'no title or text'
        if len(text) > LIMIT or len(title) > 60: return None, 'too long'
        if re.search(r'[<>{}`]|https?:|\n|&\w+;', title + text): return None, 'not plain text'
        if packs.key(title) in seen: return None, 'the same title twice'
        pack = known().get((packs.key(title), packs.key(text)))
        if d.get('from') == 'pack' and not pack: return None, 'says it’s from the pack, and isn’t'
        seen.add(packs.key(title)); return {**card(pack or {'id': 'own:' + packs.slug(title), 'title': title, 'text': text, 'needs': []}, True), 'title': title, 'text': text, 'from': 'pack' if pack else 'new'}, ''
    for d in rows[:60] if isinstance(rows, list) else []:
        got, why = one(d)
        if not got: wrong.append(why); continue
        got['after'] = d['after'].strip()[:200] if isinstance(d.get('after'), str) and d['after'].strip() else None; spare, _ = one(d.get('spare')) if d.get('spare') else (None, ''); got['spare'] = spare; out.append(got)
    if sum(d['from'] == 'new' for d in out) > max(1, len(out) / 5): wrong.append('more than one in five is new')
    return out, wrong


def spread(rows, n):
    """n of them, evenly out of the whole list."""
    if n >= len(rows): return list(rows)
    return [rows[int((i + .5) * len(rows) / n)] for i in range(n)]


# ---------------------------------------------------------------- while somebody plays

def start(often, objectives, done, hand, kind, picked, old=None):
    """The state of one guide's dares. What was done before stays done."""
    kept = [d for d in (old or {}).get('hand', []) if d['state'] in ('done', 'no', 'skipped')]; n = len(hand); left = max(n, objectives - done)
    return {'v': 1, 'on': True, 'often': often, 'objectives': objectives, 'kind': kind, 'picked': picked, 'hand': kept + hand, 'kept': len(kept), 'when': [0] * len(kept) + [max(1, round((i + .5) * left / n)) for i in range(n)] if n else [],
            'count': 0, 'high': done, 'off': list((old or {}).get('off', [])), 'yes': list((old or {}).get('yes', [])), 'miss': dict((old or {}).get('miss', {}))}


def current(s): return next((d for d in s['hand'] if d['state'] in ('offered', 'taken')), None)


def ticked(s, done, ids=lambda i: True, first=False):
    """Objectives were ticked. The state changes, and what has to be shown comes back: 'new', 'ask' or ''. ids(i): is that one ticked?
    Only what is ticked while somebody plays counts. A first sync, or a great many at once, deals nothing."""
    more = done - s['high']
    if more <= 0: return ''
    s['high'] = done
    if first or more > 5: return ''
    s['count'] += more; now = current(s)
    if now:
        if now['state'] != 'taken': return 'new'
        now['since'] = time.time(); return 'ask'
    due = [d for d, at in zip(s['hand'], s['when']) if d['state'] == 'sealed' and at <= s['count']]; waiting = [d for d in s['hand'] if d['state'] == 'sealed']
    if not due: return ''
    # One that only makes sense later lets another go first.
    nxt = next((d for d in waiting if not d['after'] or ids(d['after'])), None)
    if not nxt: return ''
    if nxt is not due[0]: a, b = s['hand'].index(due[0]), s['hand'].index(nxt); s['hand'][a], s['hand'][b] = nxt, due[0]
    nxt['state'] = 'offered'; nxt['at'] = s['count']; nxt['since'] = time.time(); return 'new'


def press(s, what, had=()):
    """Somebody pressed a key or a button. What has to be shown next: 'new' after a swap, or ''."""
    d = current(s)
    if not d: return ''
    if what == 'ignore':   # nobody answered a new one: it's theirs to do, and nothing is learnt about the game
        if d['state'] == 'offered': d['state'] = 'taken'; d['at'] = s['count']
        return ''
    if what == 'yes' and d['state'] == 'offered':
        d['state'] = 'taken'; d['at'] = s['count']
        if not d['sure']: s['yes'] = sorted(set(s['yes']) | set(d['needs'])); d['sure'] = True; again(s)
        return ''
    if what == 'yes': d['state'] = 'done'; return ''
    if what == 'no': d['state'] = 'no' if d['state'] == 'taken' else 'skipped'; return ''
    if what == 'swap':
        at = s['hand'].index(d)
        if not d['sure'] and not s['picked']:
            # Free. And when the same thing is missing for the second time, the game hasn't got it.
            lacks = [x for x in d['needs'] if x not in table_has(s)]
            for x in lacks: s['miss'][x] = s['miss'].get(x, 0) + 1
            gone = {x for x in lacks if s['miss'][x] >= 2} - set(s['off'])
            if gone: s['off'] = sorted(set(s['off']) | gone)
            got = deal(s['kind'], 1, had, s['off'], s['yes'], without=titles(s)); new = got[0] if got else d.get('spare')
            if gone: clear(s, gone, had)
            swapped = d['swapped']
        else:
            if d['swapped'] or not d.get('spare'): return ''
            new = d['spare']; swapped = True
        if not new: return ''
        s['hand'][at] = {**new, 'spare': new.get('spare') if not swapped else None, 'state': d['state'], 'swapped': swapped, 'at': s['count'], 'after': None}; return 'new'   # one that was taken on already stays taken on
    return ''


def titles(s): return [t for d in s['hand'] for t in (d['title'], (d.get('spare') or {}).get('title', '')) if t]


def table_has(s):
    own = [k for k in s['kind']['keys'] if k in sections()]; ups = [k for k in groups_of(own) if not (k == 'world' and s['kind'].get('flat'))]
    return (set().union(*(sections()[k]['has'] for k in [*own, *ups])) if own or ups else set()) | set(s['kind'].get('clues') or ()) | set(s['yes'])


def again(s):
    """Something turned out to be in the game, so what needs only that is sure as well."""
    has = table_has(s)
    for d in s['hand']:
        if d['state'] == 'sealed' and not d['sure'] and set(d['needs']) <= has: d['sure'] = True


def clear(s, gone, had):
    """Something isn't in the game: what still waits and needs it makes way."""
    for n, d in enumerate(s['hand']):
        if d['state'] == 'sealed' and set(d['needs']) & gone:
            got = deal(s['kind'], 1, had, s['off'], s['yes'], without=titles(s))
            if got: s['hand'][n] = got[0]


def public(s, show=''):
    """What the page and the overlay may know. What is sealed stays sealed."""
    if not s: return None
    d = current(s) if s['on'] else None
    return {'on': s['on'], 'often': s['often'], 'n': len(s['hand']), 'done': sum(x['state'] == 'done' for x in s['hand']), 'left': sum(x['state'] in ('sealed', 'offered', 'taken') for x in s['hand']), 'objectives': s['objectives'], 'kind': says(s['kind']) if s.get('kind') else '', 'picked': s['picked'],
            'past': [{'title': x['title'], 'text': x['text'], 'done': x['state'] == 'done'} for x in s['hand'] if x['state'] in ('done', 'no', 'skipped')],
            'now': {'title': d['title'], 'text': d['text'], 'ask': show == 'ask' or show != 'new' and d['state'] == 'taken' and s['count'] > d['at'], 'taken': d['state'] == 'taken', 'maybe': not d['sure'] and not s['picked'], 'swap': not d['sure'] and not s['picked'] or not d['swapped'] and bool(d.get('spare')),
                    'wait': min(WAIT, max(0, math.ceil(d.get('since', 0) + WAIT - time.time()))), 'turn': s['count']} if d else None}


# ---------------------------------------------------------------- for the AI

def for_ai(kind):
    """{name: text} that goes into a guide pack: the part of the dares this game needs, or all of it in small files when nobody knows what kind it is."""
    def text(keys): return '\n'.join(f'== {sections()[k]["name"]}' + ''.join(f'\n{d["title"]} :: {d["text"]}' + (f'   (needs: {", ".join(d["needs"])})' if d['needs'] else '') for d in sections()[k]['dares']) + '\n' for k in keys)
    if kind and kind['keys']:
        keys = [*kind['keys'], *(k for k in groups_of(kind['keys']) if not (k == 'world' and kind.get('flat'))), 'any']; return {'Dares.txt': text([k for k in dict.fromkeys(keys) if k in sections()])}
    names = '\n'.join(f'- {k}.txt: {s["name"]}' for k, s in sections().items()); return {'dares/START-HERE.txt': f'The dashboard couldn’t work out what kind of game this is. You can: read only the files that fit this game, and any.txt.\n\n{names}\n', **{f'dares/{k}.txt': text([k]) for k in sections()}}


TELL = '''

## Dares

You have a list of dares{where}. They are small, silly things to do while playing. They have nothing to do with the achievements or the score.

1. Work out how many: one for every 8 objectives, at least 3 and at most 25. Pick that many, and a spare for each.
2. Go through the list first. Pick the ones that are funniest in THIS game. Skip any that need something the game hasn't got. Check the version for the player's own console{console}: it can be a different game.
3. Copy the ones you pick word for word, with `"from": "pack"`.
4. You may write up to one in five yourself (one in a hand of three to nine), and only when it's funnier than what's left in the list. Make it about something only this game has. Mark it `"from": "new"`. If the list really runs out of ones that fit, you may write more. Writing none is fine.
5. If a dare only works later in the game, put the id of the objective it should come after in `"after"`. If not, use null.
6. Mix them up: some to do in the game, some out loud, quick and slow. No two alike, and none the same as an achievement.
7. A new dare is one plain sentence, under 140 characters, in the same dry British voice as the list. You must be sure it can be done.
8. Never: real money, bothering people online, anything that could lose or spoil a save, anything unsafe in real life, or a story spoiler.
9. They are sealed. Don't list, quote or hint at them in the chat, and don't show them in the guide. Only say how many there are.

Do this after your research and before you build the page. They go in the guide in one block, once, just before its main script. My dashboard deals them out:

```html
<script type="application/json" id="guide-dares" data-guide>
{{"v":1,"dares":[
  {{"title":"Hero Walk","text":"Walk away from the next finished job slowly, in the middle of the frame","from":"pack","after":"m03",
   "spare":{{"title":"Public Nuisance","text":"Cause a very small problem, then leave","from":"pack"}}}},
  {{"title":"...","text":"...","from":"new","after":null,"spare":{{"title":"...","text":"...","from":"new"}}}}
]}}
</script>
```
'''


def tell(kind, platform=''):
    return TELL.format(where=' in `Dares.txt`' if kind and kind['keys'] else ' in the folder `dares`. Read `START-HERE.txt` first', console=f' ({packs.line(platform, 60)})' if str(platform or '').strip() else '')
