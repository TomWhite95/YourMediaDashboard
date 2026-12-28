"""Deal me a guide: dares for every kind of game, and packs of names for the games somebody has written one for.

Everything comes from plain text files in guide-builder/packs. Nothing here understands a game. It puts names into sentences that were
written beforehand, so a guide is only as good as its pack, its deck and the person playing. How to write them: docs/MAKING-A-GOOD-GUIDE.md
Python standard library only.
"""
import random, re, unicodedata
from functools import lru_cache
from pathlib import Path

import guides, lookup

FOLDER = guides.ROOT / 'packs'
LISTS = ('levels', 'bosses', 'collect', 'weapons', 'powers', 'enemies', 'friends', 'places', 'goals', 'dares')
KIND = {'s': 'side', 'c': 'challenge', 'o': 'collect', 'b': 'build', 'n': 'online'}
SPARE = {'level': 'a level', 'boss': 'a boss', 'weapon': 'main weapon', 'power': 'your best ability', 'enemy': 'enemies', 'friend': 'a companion',
         'place': 'somewhere new', 'collect': 'hidden things', 'collect_one': 'hidden thing', 'hero': 'your character', 'hard': 'a harder setting'}
AREAS = ('openworld', 'soulslike', 'metroidvania', 'creature', 'crawler', 'mmo', 'horror')  # a place there is as good as a level
WALK = ('platformer', 'shooter', 'thirdperson', 'openworld', 'rpg', 'jrpg', 'soulslike', 'metroidvania', 'stealth', 'horror', 'survival', 'adventure', 'story', 'immersive', 'crawler', 'mmo', 'creature', 'brawler', 'farming')  # you're somebody, somewhere
HOUSE = ('any', 'world')  # decks that aren't a kind of game
DARE = re.compile(r'^([scobn])([123])\s+(.+?)\s+::\s+(.+?)(?:\s+\^\^\s+(.+))?$')
SLOT = re.compile(r'\{(\w+)\}')
MOST = {'levels': 120, 'bosses': 80, 'collect': 12, 'goals': 40, 'dares': 60}
SEALS = 12


def line(value, limit):
    return ' '.join(re.sub(r'[\x00-\x1f\x7f\u2028\u2029]', ' ', value if isinstance(value, str) else '').split())[:limit].strip()


def key(title):
    """The same name however it's typed: Pokémon Red and pokemon red, Claw and CLAW (1997)."""
    text = ''.join(c for c in unicodedata.normalize('NFKD', str(title)) if not unicodedata.combining(c)).lower().replace('&', ' and ')
    text = re.sub(r'[™®©]|\((?:19|20)\d\d\)', ' ', text); text = re.sub(r"[’']", '', text)
    return ' '.join(w for w in re.findall(r'\w+', text) if w not in ('the', 'a', 'an'))


def slug(text): return re.sub(r'[^a-z0-9]+', '-', key(text)).strip('-')[:60] or 'x'


# ---------------------------------------------------------------- reading the files

def files(pattern):
    try: return [p.read_text(encoding='utf-8') for p in sorted(FOLDER.glob(pattern))]
    except OSError: return []


def dare(text, source):
    m = DARE.match(line(text, 700))
    return {'id': f'{source}:{slug(m[3])}', 'kind': KIND[m[1]], 'worth': int(m[2]), 'title': line(m[3], 90), 'desc': line(m[4], 180), 'hard': line(m[5], 180)} if m else None


@lru_cache(maxsize=1)
def decks():
    """{id: {'name', 'words', 'spare', 'dares'}}"""
    out, now = {}, None
    for text in files('decks-*.txt'):
        for raw in text.splitlines():
            raw = raw.strip()
            if not raw or raw.startswith('#'): continue
            if raw.startswith('=='):
                name, title, words, spare = (raw[2:] + '|||').split('|')[:4]; name = name.strip()
                now = out.setdefault(name, {'name': title.strip(), 'words': [w.strip().lower() for w in words.split(',') if w.strip()],
                                            'spare': {**SPARE, **{k.strip(): v.strip() for k, v in (p.split('=', 1) for p in spare.split(';') if '=' in p)}}, 'dares': []})
            elif now is not None and (found := dare(raw, name)): now['dares'].append(found)
    return out


@lru_cache(maxsize=1)
def lines():
    """{voice: {mood: [line]}}"""
    out, now = {}, None
    for text in files('lines.txt'):
        for raw in text.splitlines():
            raw = raw.strip()
            if not raw or raw.startswith('#'): continue
            if m := re.match(r'^==\s*(\S+)\s+(\S+)$', raw): now = out.setdefault(m[1], {}).setdefault(m[2], [])
            elif now is not None: now.append(raw)
    return out


def listed(text, limit, most):
    """'a | b' or one on each line."""
    parts = text if isinstance(text, list) else re.split(r'\s*\|\s*|\n', text if isinstance(text, str) else '')
    return list(dict.fromkeys(p for p in (line(p, limit) for p in parts) if p))[:most]


def facts_of(d):
    """What is known about a game, checked. d: the fields of a pack, or of the form on the page, as text."""
    d = d if isinstance(d, dict) else {}; out = {'title': line(d.get('title'), 150), 'platform': line(d.get('platform') or d.get('on'), 60), 'hero': line(d.get('hero'), 60), 'part': line(d.get('part'), 24).lower() or 'level', 'hard': line(d.get('hard'), 60)}
    out['kinds'] = [k for k in listed(d.get('kinds') or d.get('kind'), 30, 12) if k in decks() and k not in HOUSE][:4]
    for name in ('weapons', 'powers', 'enemies', 'friends', 'places'): out[name] = listed(d.get(name), 60, 60)
    out['levels'] = []
    for text in listed(d.get('levels'), 130, MOST['levels']):
        name, _, joke = text.partition(' = '); out['levels'].append({'name': line(name, 80), 'joke': line(joke, 80)})
    out['bosses'] = []
    for text in listed(d.get('bosses'), 100, MOST['bosses']):
        m = re.match(r'^(.*?)\s*(?:@\s*(\d{1,3}))?\s*(!)?$', text); at = int(m[2] or 0)
        if m[1]: out['bosses'].append({'name': line(m[1], 70), 'at': at if at <= len(out['levels']) else 0, 'final': bool(m[3])})
    out['collect'] = []
    for text in listed(d.get('collect'), 100, MOST['collect']):
        m = re.match(r'^(.*?)(?:\s+x\s*(\d{1,5}))?$', text); one, _, many = m[1].partition('/'); one = one.strip()
        if not many.strip(): many = one; one = re.sub(r'ies$', 'y', one) if re.search(r'[^aeiou]ies$', one) else re.sub(r'(?<=[^s])s$', '', one)
        if one: out['collect'].append({'one': line(one, 50), 'many': line(many, 50), 'n': int(m[2] or 0)})
    out['goals'] = []
    for text in listed_lines(d.get('goals') or d.get('goal'), 280, MOST['goals']):
        name, sep, about = text.partition('::'); out['goals'].append({'title': line(name, 90), 'desc': line(about, 180)})
    out['goals'] = [g for g in out['goals'] if g['title']]
    out['dares'] = [found for text in listed_lines(d.get('dares') or d.get('dare'), 600, MOST['dares']) if (found := dare(text, 'pack'))]
    return out


def listed_lines(value, limit, most): return [t for t in (line(v, limit) for v in (value if isinstance(value, list) else str(value or '').split('\n'))) if t][:most]


def blocks(text):
    """The packs in a file, as raw fields."""
    now = None
    for raw in str(text or '')[:400_000].splitlines():
        raw = raw.strip().lstrip('\ufeff')
        if not raw or raw.startswith('#'): continue
        if raw.startswith('=='):
            if now: yield now
            now = {'title': raw.strip('= ').strip(), 'goal': [], 'dare': []}
        elif now is not None and (m := re.match(r'^([a-z]+)\s*:\s*(.*)$', raw)):
            if m[1] in ('goal', 'dare'): now[m[1]].append(m[2])
            else: now[m[1]] = m[2]
    if now: yield now


@lru_cache(maxsize=1)
def shelf():
    """{name: the raw pack}, under every name each one goes by."""
    out = {}
    for text in files('games/*.txt'):
        for pack in blocks(text):
            for name in [pack['title'], *listed(re.sub(r'\s*,\s*', '|', pack.get('also', '')), 150, 40)]: out.setdefault(key(name), pack)
    return out


def count(): return len({id(p) for p in shelf().values()})


def titles(): return sorted({p['title'] for p in shelf().values()}, key=str.lower)


EDITION = re.compile(r"\b(?:remastered|remaster|definitive edition|game of the year(?: edition)?|goty(?: edition)?|complete edition|enhanced edition|special edition|legendary edition|anniversary(?: edition)?|directors cut|hd|collection|deluxe(?: edition)?|ultimate edition|gold edition)\b")


def find(title):
    """The pack for a game, or None. Never a guess: Dark Souls II isn't Dark Souls."""
    wanted = key(title)
    if not wanted: return None
    found = shelf().get(wanted) or shelf().get(' '.join(EDITION.sub(' ', wanted).split()))
    return found


def as_form(facts):
    """Facts, as the text boxes on the page show them."""
    f = facts
    return {'title': f['title'], 'platform': f['platform'], 'hero': f['hero'], 'part': f['part'], 'hard': f['hard'], 'kinds': f['kinds'],
            'levels': '\n'.join(l['name'] + (f' = {l["joke"]}' if l['joke'] else '') for l in f['levels']),
            'bosses': '\n'.join(b['name'] + (f' @{b["at"]}' if b['at'] else '') + (' !' if b['final'] else '') for b in f['bosses']),
            'collect': '\n'.join((c['one'] if c['one'] == c['many'] else f'{c["one"]}/{c["many"]}') + (f' x{c["n"]}' if c['n'] else '') for c in f['collect']),
            **{k: '\n'.join(f[k]) for k in ('weapons', 'powers', 'enemies', 'friends', 'places')},
            'goals': '\n'.join(f'{g["title"]} :: {g["desc"]}' if g['desc'] else g['title'] for g in f['goals']),
            'dares': '\n'.join(as_dare(d) for d in f['dares'])}


def as_dare(d): return f'{next(k for k, v in KIND.items() if v == d["kind"])}{d["worth"]} {d["title"]} :: {d["desc"]}' + (f' ^^ {d["hard"]}' if d['hard'] else '')


def as_pack(facts, made_by=''):
    """A pack file, ready to share."""
    form = as_form(facts); flat = lambda t: ' | '.join(t.split('\n'))
    out = [f'== {facts["title"] or "Name of the game"}']
    for name, value in (('on', form['platform']), ('kind', ' | '.join(form['kinds'])), ('part', form['part'] if form['part'] != 'level' else ''), ('hero', form['hero']), ('hard', form['hard'])):
        if value: out.append(f'{name}: {value}')
    out += [f'{name}: {flat(form[name])}' for name in ('levels', 'bosses', 'collect', 'weapons', 'powers', 'enemies', 'friends', 'places') if form[name]]
    out += [f'goal: {t}' for t in form['goals'].split('\n') if t] + [f'dare: {t}' for t in form['dares'].split('\n') if t]
    if made_by: out.append(f'by: {line(made_by, 60)}')
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------- what Wikipedia can say

COUNTED = {w: n for n, w in enumerate('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(), 1)}
WEAPONS = ('pistol', 'pistols', 'shotgun', 'machine gun', 'submachine gun', 'assault rifle', 'sniper rifle', 'rocket launcher', 'grenade launcher', 'flamethrower', 'chainsaw', 'sword', 'swords', 'bow', 'crossbow', 'axe', 'hammer', 'knife', 'whip', 'boomerang', 'spear', 'staff', 'crowbar', 'katana', 'dynamite', 'grenades', 'laser', 'railgun', 'plasma rifle', 'baseball bat', 'shield')
POWERS = {'double jump': 'the double jump', 'wall jump': 'the wall jump', 'grappling hook': 'the grappling hook', 'jetpack': 'the jetpack', 'invisibility': 'invisibility', 'telekinesis': 'telekinesis', 'bullet time': 'bullet time', 'slow motion': 'slow motion', 'magic': 'magic', 'dash': 'the dash', 'glide': 'the glide', 'time travel': 'time travel', 'catnip': 'catnip', 'stealth': 'stealth'}
THINGS = ('gems', 'coins', 'stars', 'crystals', 'emeralds', 'rings', 'treasures', 'artifacts', 'relics', 'keys', 'orbs', 'medals', 'trophies', 'feathers', 'tapes', 'audio logs', 'notes', 'documents', 'cards', 'masks', 'runes', 'souls', 'eggs', 'collectibles', 'puzzle pieces', 'hidden packages', 'bananas', 'badges', 'fossils')
CAPS = r"(?:(?:Captain|Dr\.|Doctor|Mr\.|Mrs\.|Ms\.|General|King|Queen|Lord|Lady|Professor|Sir|Count|Baron|Colonel|Agent)\s+)?[A-Z][\w’'-]+(?:\s+(?:of|the|von|van|de|la|Le|La)\s+[A-Z][\w’'-]+|\s+[A-Z][\w’'-]+){0,3}"
NOT_NAMES = {'The', 'He', 'She', 'They', 'It', 'His', 'Her', 'After', 'When', 'In', 'On', 'At', 'As', 'If', 'While', 'Once', 'During', 'However', 'There', 'Each', 'Some', 'Players', 'Player', 'This', 'These', 'Although', 'Then', 'With', 'Upon', 'But', 'And', 'To', 'By', 'From', 'For', 'Both', 'Many', 'Most', 'Its', 'Their', 'One', 'Boss', 'Xbox', 'PlayStation', 'Nintendo', 'Windows', 'Steam', 'PC', 'Wii', 'IGN', 'GameSpot', 'Edge'}


def read_article(text, title=''):
    """Names out of an encyclopaedia article, by rules. It will miss some and get some wrong, so a person looks it over."""
    text = re.split(r'\n==\s*(?:Development|Reception|Release|Legacy|Soundtrack|Music|References|Sequels?|Critical reception|See also|Notes)\b', str(text or '')[:60_000], flags=re.I)[0]
    low = text.lower(); mine = set(key(title).split()); out = {'levels': '', 'part': '', 'bosses': [], 'weapons': [], 'powers': [], 'collect': [], 'hero': '', 'count': 0}
    if m := re.search(rf'\b(\d{{1,3}}|{"|".join(COUNTED)})\s+(?:\w+\s+){{0,2}}?(levels|missions|chapters|stages|worlds|episodes|tracks|courses|cases|zones|dungeons)\b', low):
        out['count'] = min(COUNTED.get(m[1]) or int(m[1]), 60); out['part'] = {'cases': 'case'}.get(m[2], m[2][:-1])
    seen = {}
    for sentence in re.split(r'(?<=[.!?])\s+|\n', text):
        for m in re.finditer(rf"\b(?:defeats?|defeated|defeating|fights?|fighting|battles?|battling|kills?|killed|killing|confronts?|confronting|slays?|boss(?:es)?(?: such as| like|, including|:)?|against)\s+(?:(?:his|her|their|the|its)\s+(?:[a-z-]+,?\s+){{0,4}})?({CAPS})", sentence):
            name = m[1].strip(" '’"); name = re.sub(r"['’]s$", '', name)
            if name.split()[0] in NOT_NAMES or set(key(name).split()) <= mine or len(name) < 3: continue
            seen[name] = seen.get(name, 0) + 1
    names = sorted(seen, key=lambda n: -seen[n]); out['bosses'] = [n for n in names if not any(n != o and n in o for o in names)][:10]
    if m := re.search(rf'\b(?:[Pp]layers?\s+(?:control|controls|guide|guides|assume the role of|assumes the role of|play as|take control of)|(?:follows|stars|protagonist(?: is)?,?))\s+(?:the\s+(?:[a-z-]+\s+){{0,3}})?({CAPS})', text):
        if m[1].split()[0] not in NOT_NAMES: out['hero'] = m[1]
    whole = lambda w: re.search(rf'\b{re.escape(w)}\b', low)
    out['weapons'] = [w for w in WEAPONS if whole(w)][:8]; out['powers'] = [v for k, v in POWERS.items() if whole(k)][:6]
    for thing in THINGS:
        if m := re.search(rf'\b(?:(\d{{1,4}}|{"|".join(COUNTED)})\s+(?:\w+\s+)?)?{thing}\b', low):
            n = COUNTED.get(m[1] or '') or int(m[1] or 0); out['collect'].append(thing + (f' x{n}' if n > 1 else ''))
    out['collect'] = out['collect'][:4]
    return out


def kinds_in(*texts):
    """Which decks fit, from genre names and an article's opening. The words that come first count most."""
    score = {}
    for weight, text in zip((3, 1), texts):
        low = f' {str(text).lower()} '
        for name, deck in decks().items():
            hits = [w for w in deck['words'] if re.search(rf'(?<!\w){re.escape(w)}', low)]
            if hits: score[name] = score.get(name, 0) + weight * max(len(w) for w in hits) / 10 + weight
    best = sorted(score, key=lambda k: -score[k])
    return [k for k in best if score[k] >= .55 * score[best[0]]][:3] if best else []


def from_wikipedia(title):
    """{'form', 'about': the article's name, 'link'} or None."""
    found = lookup.pages('games', title)
    if not found: return None
    page = found[0]; name = str(page.get('title', '')); asked, have = set(key(title).split()), set(key(lookup.bare(name)).split())
    if not asked or len(asked & have) / len(asked | have) < .6: return None  # another game with a word in common
    genre = ''
    try: genre = lookup.details('games', page['pageprops']['wikibase_item'], name)['attrs'].get('genre', '')
    except (ValueError, KeyError): pass
    data = lookup.get(lookup.WIKIPEDIA, {'action': 'query', 'titles': name, 'prop': 'extracts', 'explaintext': 1, 'redirects': 1})
    text = next((str(p.get('extract') or '') for p in data.get('query', {}).get('pages', [])), ''); facts = read_article(text, lookup.bare(name))
    form = {'title': lookup.bare(name), 'platform': '', 'hard': '', 'hero': facts['hero'], 'part': facts['part'] or 'level', 'kinds': kinds_in(genre, f'{page.get("description") or ""} {text[:700]}'), 'levels': '', 'enemies': '', 'friends': '', 'places': '', 'goals': '', 'dares': '',
            **{k: '\n'.join(facts[k]) for k in ('bosses', 'weapons', 'powers', 'collect')}}
    return {'form': as_form(facts_of(form)), 'about': name, 'count': facts['count'], 'link': 'https://en.wikipedia.org/wiki/' + name.replace(' ', '_')}


# ---------------------------------------------------------------- dealing

def fits(facts, slot, deck):
    """Everything that could fill a gap in a dare."""
    if slot == 'level':
        if deck == 'racing' and facts['places']: return facts['places']
        return [l['name'] for l in facts['levels']] or (facts['places'] if deck in AREAS else [])
    if slot == 'boss': return [b['name'] for b in facts['bosses']]
    if slot in ('collect', 'collect_one'): return [c['many' if slot == 'collect' else 'one'] for c in facts['collect']]
    if slot in ('hero', 'hard'): return [facts[slot]] if facts[slot] else []
    return facts.get({'weapon': 'weapons', 'power': 'powers', 'enemy': 'enemies', 'friend': 'friends', 'place': 'places'}.get(slot, ''), [])


def fill(d, facts, deck, luck, worn):
    """A dare with its gaps filled, or None if its name needs something that isn't known. worn: how often each name has been used."""
    spare = decks().get(deck, {}).get('spare', SPARE); picked, about = {}, {}
    thing = None
    for slot in dict.fromkeys(SLOT.findall(' '.join((d['title'], d['desc'], d['hard'])))):
        if slot in ('collect', 'collect_one') and facts['collect']:
            thing = thing or min(facts['collect'], key=lambda c: (worn.get(c['many'], 0), luck.random())); picked[slot] = thing['many' if slot == 'collect' else 'one']; worn[thing['many']] = worn.get(thing['many'], 0) + 1; continue
        choice = fits(facts, slot, deck)
        if not choice:
            if '{' + slot + '}' in d['title'] or slot not in spare: return None
            picked[slot] = spare[slot]; continue
        name = min(choice, key=lambda c: (worn.get(c, 0), luck.random())); worn[name] = worn.get(name, 0) + 1; picked[slot] = name
        if slot in ('level', 'boss'): about[slot] = name
    def put(text, limit):
        text = SLOT.sub(lambda m: picked.get(m[1], ''), text); return line(text[:1].upper() + text[1:], limit)
    for slot, names in (('boss', [b['name'] for b in facts['bosses']]), ('level', [l['name'] for l in facts['levels']])):  # a pack's own dares name them outright
        if slot not in about and (said := next((n for n in names if len(n) > 3 and n in d['desc']), '')): about[slot] = said
    if facts['hero']: about['hero'] = facts['hero']
    return {'dare': d['id'], 'title': put(d['title'], 90), 'desc': put(d['desc'], 180), 'hard': put(d['hard'], 180) if d['hard'] else '', 'kind': d['kind'], 'worth': d['worth'], 'about': about}


LIKES = {'main-story': {'challenge': 3, 'side': .6, 'collect': .2, 'build': .3}, 'curated': {'challenge': 2, 'side': 1.6, 'collect': .5, 'build': .6}, 'completionist': {'challenge': 1, 'side': 1, 'collect': 2, 'build': 1.6},
         'sandbox': {'challenge': .7, 'side': 2.4, 'collect': 1.2, 'build': 1.2}, 'creators-vision': {'challenge': 1.6, 'side': 1.7, 'collect': .8, 'build': .8}}


def deal(facts, kind, n=8, used=(), seed=0, online=False, blind=False):
    """A hand of dares nobody has seen yet. About a third are from the game's own pack, while they last. blind: for sealed ones, so nothing that needs other people or a rare thing."""
    luck = random.Random(f'{seed}|{len(used)}|{facts["title"]}'); used, taken, worn, hand = set(used), set(), {}, []
    likes = LIKES.get(kind, LIKES['creators-vision'])
    ok = lambda d: d['id'] not in used and d['id'] not in taken and (online or d['kind'] != 'online') and not (blind and (d['kind'] == 'online' or d['worth'] == 3))
    named = facts['kinds'] or []; piles = [('pack', facts['dares'], 3.2)] + [(k, decks()[k]['dares'], 4.4 / (at + 1)) for at, k in enumerate(named)] + [(k, decks().get(k, {'dares': []})['dares'], w if named else 4) for k, w in (('any', .7), ('world', .7)) if k == 'any' or not named or set(named) & set(WALK)]
    while len(hand) < n:
        open_piles = [(name, [d for d in pile if ok(d)], w) for name, pile, w in piles]; open_piles = [p for p in open_piles if p[1]]
        if not open_piles: break
        name, pile, _ = luck.choices(open_piles, [w for _, _, w in open_piles])[0]
        d = luck.choices(pile, [likes.get(d['kind'], 1) / (1 + sum(h['kind'] == d['kind'] for h in hand) / 3) for d in pile])[0]
        taken.add(d['id']); card = fill(d, facts, facts['kinds'][0] if name == 'pack' and facts['kinds'] else name, luck, worn)
        if card and not any(key(h['title']) == key(card['title']) for h in hand): hand.append(card)
    return hand, sorted(taken)


def plain_row(title, desc, kind, **more):
    return {'title': line(title, 90), 'desc': line(desc, 180), 'kind': kind, 'worth': 2, 'on': True, 'why': '', 'id': '', 'parts': [], 'missable': False, 'hidden': False, 'api': '', 'ref': '', 'official': None, 'win': False, 'mine': kind == 'story', **more}


def spine(facts, voice, seed=0, count=0):
    """The story, the bosses and the collecting, as rows for the list. count: how many levels there are, when nobody knows their names."""
    luck = random.Random(f'{seed}|{facts["title"]}|spine'); part, hero = facts['part'], facts['hero']; patterns = list(lines().get(voice, {}).get('title-boss') or ['{boss}']); luck.shuffle(patterns); used = 0
    keep = {'hero': hero} if hero else {}
    def boss_row(b, merged=None):
        nonlocal used
        if merged and merged['joke']: title = merged['joke']
        else: name = re.sub(r'^the ', 'The ', b['name']); title = patterns[used % len(patterns)].replace('{boss}', b['name']); title = title[:1].upper() + title[1:]; used += 1
        where = facts['levels'][b['at'] - 1]['name'] if b['at'] else ''
        return plain_row(title, f'Beat {b["name"]}' + (f' and finish {where}' if merged else f' in {where}' if where else ''), 'story', win=b['final'], about={'boss': b['name'], **({'level': where} if where else {}), **keep})
    out = []; last = len(facts['levels'])
    final = next((b for b in facts['bosses'] if b['final']), None)
    for n, l in enumerate(facts['levels'], 1):
        here = [b for b in facts['bosses'] if b['at'] == n]; ends = n == last and final and final['at'] == n
        if not ends:
            numbered = re.match(rf'^(?:{re.escape(part)}|world|level|stage|chapter|night)\s*\d', l['name'], re.I)
            out.append(plain_row(l['joke'] or l['name'], f'Finish {l["name"]}' if numbered or last > 60 else f'Finish {part} {n}, {l["name"]}' if l['joke'] or part in ('level', 'mission', 'chapter', 'stage', 'episode', 'world', 'act') else f'Finish {l["name"]}', 'story', win=n == last and not final, about={'level': l['name'], **keep}))
        out += [boss_row(b, l if ends and b is final else None) for b in here]
    loose = [b for b in facts['bosses'] if not b['at']]
    if not facts['levels']:
        goals = [plain_row(g['title'], g['desc'], 'story', about=dict(keep)) for g in facts['goals']]
        if goals and not final: goals[-1]['win'] = True
        if goals and final: loose = [b for b in loose if b is not final]; goals[-1]['win'] = True; goals[-1]['about'] = {'boss': final['name'], **keep}  # the last goal is that fight
        bosses = [boss_row(b) for b in loose]
        # Nobody has said where the bosses come between the goals: spread them out, and never after the end.
        spread = [((n + 1) / (len(bosses) + 1) * .98, 1, r) for n, r in enumerate(bosses)] + [((n + 1) / len(goals), 0, r) for n, r in enumerate(goals)] if goals else [(n, 0, r) for n, r in enumerate(bosses)]
        out = [r for _, _, r in sorted(spread, key=lambda s: (s[0], s[1]))]
    else:
        out += [boss_row(b) for b in loose if not b['final']] if not final or final['at'] else []
        if final and not final['at']: out += [boss_row(b) for b in loose if not b['final']] + [boss_row(final)]
        out += [plain_row(g['title'], g['desc'], 'side', mine=True, about=dict(keep)) for g in facts['goals']]
    if not out and count: out = milestones([f'{part.capitalize()} {n}' for n in range(1, count + 1)], part)
    if out and not any(r['win'] for r in out) and facts['kinds'][:1] not in (['sandbox'], ['farming'], ['city'], ['online'], ['mmo']): out[-1]['win'] = bool(facts['levels'] or count)
    gather = []
    for c in facts['collect']:
        if c['n'] >= 20: gather.append(plain_row(f'A Taste for {c["many"][:1].upper() + c["many"][1:]}', f'Find {max(5, round(c["n"] / 4))} {c["many"]}', 'collect', worth=1)); gather.append(plain_row(f'Every Last {c["one"][:1].upper() + c["one"][1:]}', f'Find all {c["n"]} {c["many"]}', 'collect', worth=3))
        elif c['n'] > 1: gather.append(plain_row(f'Every Last {c["one"][:1].upper() + c["one"][1:]}', f'Find all {c["n"]} {c["many"]}', 'collect'))
    end = next((n for n, r in enumerate(out) if r['win']), len(out)); return out[:end] + gather + out[end:]


def milestones(names, part='level'):
    """A long run of numbered levels, as a few steps worth having. Every level can still be ticked."""
    n = len(names)
    if n < 4: return [plain_row(x, f'Finish {x}', 'story', win=i == n - 1) for i, x in enumerate(names)]
    cuts = sorted({1, round(n * .25), round(n * .5), round(n * .75), n} - {0}); titles = {1: 'And We’re Off'}; rest = ['Getting the Hang of It', 'Halfway House', 'The Home Straight', 'All the Way']
    if len(cuts) == 4: rest = ['Getting the Hang of It', 'Halfway House', 'All the Way']
    out, begin = [], 0
    for cut in cuts:
        group = names[begin:cut]; title = titles.get(cut) or rest.pop(0)
        out.append(plain_row(title, f'Finish {group[-1]}', 'story', parts=group if len(group) > 1 else [], win=cut == n, about={'level': group[-1]})); begin = cut
    return out


def sealed(facts, kind, n, used, seed):
    """n dares nobody gets to read yet. Each opens once enough of the guide is earned, and has a spare in case it can't be done."""
    hand, taken = deal(facts, kind, n * 2, used, f'{seed}|sealed', blind=True); half = len(hand) // 2; out = []
    for at, (card, spare) in enumerate(zip(hand[:half], hand[half:])):
        out.append(plain_row(card['title'], card['desc'], card['kind'], worth=card['worth'], mine=True, about=card['about'], dare=card['dare'], sealed=round(10 + 75 * at / max(1, half - 1)) if half > 1 else 40, spare={'title': spare['title'], 'desc': spare['desc']}))
    return out, taken


# ---------------------------------------------------------------- is it any fun?

DULL = re.compile(r'^(?:(?:complete|finish|beat|clear|do)\s+)?(?:the\s+)?(?:level|stage|mission|chapter|world|episode|act|part|area|zone|quest|round|floor|day|night)\s*#?\s*(?:\d+|[ivxl]+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\.?$', re.I)


def dull(r): return bool(DULL.match(r['title'])) and not r.get('sealed') and not r.get('dare')


def check(rows):
    """{'score': 0 to 100, 'label', 'notes', 'dull': how many are only numbers}. Rules of thumb, not a verdict."""
    on = [r for r in rows if r.get('on')]; n = len(on)
    if not n: return {'score': 0, 'label': '', 'notes': [], 'dull': 0}
    boring = sum(dull(r) for r in on); share = lambda k: sum(r['kind'] == k for r in on) / n; notes = []; score = 100
    choice = sum(r['kind'] in ('challenge', 'side') or bool(r.get('dare')) for r in on) / n
    bare = sum(not r['desc'] and not r.get('sealed') for r in on) / n
    official = sum(bool(r.get('api') or r.get('official')) for r in on) / n
    if boring: score -= min(55, 20 + 60 * boring / n); notes.append(f'{boring} of your {n} only say “finish a numbered level”. Give them names, or turn them into milestones.')
    if choice < .25 and official < .5: score -= 30 * (1 - choice / .25); notes.append('Nearly all of it happens just by playing. Dares are what make people try something new.' if choice < .1 else 'A few more dares would liven it up.')
    if share('collect') > .5 and n > 5: score -= 15; notes.append('More than half is collecting. That’s a shopping list.')
    if bare > .4: score -= 15; notes.append('A lot of these don’t say what to do.')
    if n < 8: score -= 12; notes.append(f'Only {n} so far. Most guides feel right with 20 or more.')
    firsts = {}
    for r in on: firsts[r['title'].split()[0].lower()] = firsts.get(r['title'].split()[0].lower(), 0) + 1
    word, times = max(firsts.items(), key=lambda x: x[1])
    if n >= 8 and times > n * .4 and not boring and word not in ('the', 'a'): score -= 10; notes.append(f'{times} of them start with “{word.capitalize()}”.')
    if n >= 12 and official < .5 and not any(r.get('sealed') for r in on): notes.append('Want a surprise? Add a few sealed ones, which even you won’t know.')
    score = max(3, min(100, round(score)))
    return {'score': score, 'label': 'Snoozeville' if score < 35 else 'Needs some spice' if score < 60 else 'Good fun' if score < 85 else 'Can’t wait to play it', 'notes': notes[:3], 'dull': boring}


def spice(rows):
    """Runs of numbered levels become milestones. Everything else stays where it is."""
    out, run = [], []
    def flush():
        nonlocal run
        if len(run) < 4: out.extend(run)
        else:
            part = re.search(r'level|stage|mission|chapter|world|episode|act|part|area|zone|quest|round|floor|day|night', run[0]['title'], re.I).group().lower()
            made = milestones([re.sub(r'^(?:complete|finish|beat|clear|do)\s+(?:the\s+)?', '', r['title'], flags=re.I)[:1].upper() + re.sub(r'^(?:complete|finish|beat|clear|do)\s+(?:the\s+)?', '', r['title'], flags=re.I)[1:] for r in run], part)
            made[-1]['win'] = any(r.get('win') for r in run) or not any(r.get('win') for r in rows) and run[-1] is rows[-1]; out.extend(made)
        run = []
    for r in rows:
        if r.get('on') and dull(r) and not r.get('api') and not r.get('official'): run.append(r)
        elif run and not r.get('on'): out.append(r)
        elif run and r.get('about', {}).get('boss'): out.append(r)  # a boss between two levels doesn't end the run
        else: flush(); out.append(r)
    flush(); return out


# ---------------------------------------------------------------- what pops up

def toasts(rows, voice, game, code, spare):
    """One line for each row, none twice until they run out. The same guide always gets the same ones. spare: lines to use if the files are missing."""
    book = lines().get(voice) or {}; decks_of, out = {}, []
    for r in rows:
        about = {k: v for k, v in (r.get('about') or {}).items() if v}; about['game'] = game
        mood = 'win' if r['finish'] else 'sealed' if r.get('sealed') else 'boss' if about.get('boss') and r['kind'] == 'story' else r['kind']
        pile = decks_of.setdefault(mood, {'left': [], 'all': list(book.get(mood) or spare.get(mood) or spare['side'])})
        fit = lambda t: all(about.get(s) for s in SLOT.findall(t))
        at = next((i for i, t in enumerate(pile['left']) if fit(t)), None)
        if at is None:
            again = list(pile['all']); random.Random(f'{code}|{voice}|{mood}|{len(out)}').shuffle(again); pile['left'] = pile['left'] + again; at = next((i for i, t in enumerate(pile['left']) if fit(t)), None)
        text = pile['left'].pop(at) if at is not None else spare['side'][0]
        text = SLOT.sub(lambda m: about.get(m[1], ''), text); out.append(line(text[:1].upper() + text[1:], 200))
    return out
