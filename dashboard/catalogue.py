"""Everything there is in a game, as a list: what somebody's AI looked up, or what they typed themselves. No style, no achievements.

One line for each thing, the way a save map's checklist is written: ID | name | name without spoilers | kind | group. The list never
ticks anything. It gives names to what was reported, and says how many of each kind there are, so that matching.py can tell when it
has found them all. Kept in catalogue.json next to the saves of the guide builder, on this PC.
"""
import json, os, re, time

import gamemap, noai

HOME = lambda item: None   # set by builder.py: the folder of one game
KINDS = {'story': 'Main story', 'side': 'Side missions', 'challenge': 'Challenges', 'collect': 'Collectibles', 'build': 'Upgrades', 'online': 'Online', 'number': 'Numbers'}
ONE = {'story': 'mission', 'side': 'side mission', 'challenge': 'challenge', 'collect': 'collectible', 'build': 'upgrade', 'online': 'online thing', 'number': 'number'}
SAID = {'story': 'story', 'side': 'side missions', 'challenge': 'challenges', 'collect': 'collectibles', 'build': 'upgrades', 'online': 'online', 'number': 'numbers'}
MOST, BIG = 5000, 3 << 20
ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*){1,3}')
HEADS = [('story', r'(?:main )?(?:story|campaign|missions?|quests?|chapters?|levels?|acts?|plot)'), ('side', r'(?:side|optional|secondary|freeplay|open world|activit)\w*.*'), ('collect', r'(?:collect(?:i|a)bles?|collectables?|secrets?|items?|pick-?ups?|treasures?|trophies|relics?)'), ('challenge', r'(?:challenges?|trials?|races?|boss(?:es)?|arenas?|endings?|modes?)'), ('build', r'(?:upgrades?|skills?|abilit\w+|weapons?|gear|perks?|outfits?|vehicles?|unlocks?)'), ('online', r'(?:online|multiplayer|co-?op)'), ('number', r'(?:numbers?|stats?|statistics|counters?|totals?)')]


def file(item): return HOME(item) / 'catalogue.json'


def load(item):
    try: c = json.loads(file(item).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return None
    return c if isinstance(c, dict) and isinstance(c.get('facts'), dict) and c['facts'] else None


def save(item, c):
    at = file(item); at.parent.mkdir(parents=True, exist_ok=True); part = at.with_suffix('.part'); part.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8'); os.replace(part, at); return c


def drop(item): file(item).unlink(missing_ok=True)


# ---------------------------------------------------------------- asking for it

def prompt(game, platform='', extra=''):
    """What to paste into an AI. Nothing about style, points or achievements: that comes much later."""
    where = f' ({platform})' if platform else ''
    return '\n'.join([f'List everything there is to do in the game {game}{where}. Research it: guides, wikis and achievement lists. Never invent anything.', '',
        'This is only a list of what is in the game. It has no achievements, points, opinions or style, and nothing is left out for being dull. A guide is made from it later.', '',
        '**What goes in**', '',
        '- `story`: every main mission or chapter, in the order you play them, each on a line of its own.', '- `side`: side missions, side quests and activities.', '- `challenge`: bosses, races, trials, hard feats and endings.',
        '- `collect`: things you find that have a name of their own in the game, such as a certain weapon or a certain page.', '- `build`: upgrades, skills and gear that are worth getting.', '- `online`: anything that needs other players.',
        '- `number`: anything there are a lot of and that is only counted, such as 243 trophies or 50 pigeons. **That is one line, with how many there are in all.** Never write them out one by one. A number without an end, such as enemies beaten, has no amount.', '',
        '**How to write it**', '', 'Give me only this, in one code block. Start with how many there are of each, so I can see that nothing is missing. End with the word END on its own line.', '',
        '```text', 'TOTALS | story 24 | side 12 | challenge 5 | collect 8 | build 0 | online 0 | number 3',
        'story/the-slaver | The Slaver | Story mission 6 | story | Act 1', 'side/rescue-the-fallen | Rescue the Fallen | | side | Rescues', 'number/collect/riddler-trophies | Riddler trophies | | number 243 | Collectibles', 'number/stats/enemies-beaten | Enemies beaten | | number | Stats', 'END', '```', '',
        '- Each line is: ID, name, name without spoilers, kind, group. Leave a part empty when there is nothing to say, and keep the bars.',
        '- The name is exactly what the game calls it. The name without spoilers is only for things whose name gives something away, such as “Story mission 14”.',
        '- An ID is `kind/short-name` in small letters, digits and hyphens. For a number it is `number/collect/…` for things you find and `number/stats/…` for the rest. Every ID is used once.',
        '- If it gets too long for one answer, stop at the end of a line. I’ll ask for the rest.']) + extra


def rest(game, c):
    """What to ask when the list stopped half way."""
    last = next(reversed(c['facts'])); short = [f'{SAID[k]} ({many} of {c["totals"][k]})' for k, many in counted(c['facts']).items() if c['totals'].get(k, 0) > many]
    return f'Your list for {game} stopped after `{last}`. Go on from there, in the same way: one thing on each line, nothing twice, and END on its own line when it’s complete.' + (f' Still missing: {", ".join(short)}.' if short else '')


# ---------------------------------------------------------------- reading it

def counted(facts):
    out = {k: 0 for k in KINDS}
    for f in facts.values(): out[f['kind']] += 1
    return out


def bare(text): return re.sub(r'^[\s>*•·\-–—]+|[\s*]+$', '', text)


def number_in(text):
    """("Pigeons", 50) from "Pigeons (50)", "50 pigeons", "Pigeons: 50" or "Pigeons x50"."""
    m = re.fullmatch(r'(.{2,}?)\s*(?:[:×x–—-]\s*|\(\s*(?:x|×)?\s*|\bof\s+)(\d{1,6})\s*(?:in all|in total|total)?\)?', text.strip(), re.I) or None
    if m and not re.search(r'\b(?:mission|chapter|level|act|episode|stage|part|world|day|case|lap|race|book|volume)\s*$', m[1], re.I): return m[1].strip(' -–—:('), int(m[2])
    m = re.fullmatch(r'(\d{1,6})\s*(?:x|×)?\s+([^\W\d].{2,})', text.strip())
    return (m[2].strip(), int(m[1])) if m and int(m[1]) > 1 and re.search(r's\b', m[2]) else (text.strip(), None)


def kind_of_head(text):
    low = re.sub(r'[^a-z\- ]', '', text.lower()).strip()
    low = re.sub(r'^(?:the|all|list of)\s+', '', low)
    return next((k for k, p in HEADS if re.fullmatch(p, low)), None) or next((k for k, p in HEADS[1:] + HEADS[:1] if re.search(rf'\b{p}\b', low) and len(low) < 40), None)


def add(facts, i, name, safe, kind, group, total, by_id=True):
    name, safe, group = gamemap.line(name, 160), gamemap.line(safe, 160), gamemap.line(group, 60)
    if not name: return False
    if kind not in KINDS: kind = 'side'
    if total and kind != 'number': kind, i = 'number', f'number/{"collect" if kind == "collect" else "stats"}/{gamemap.slug(name)}' if not by_id or not i else i
    if i and i in facts: return False
    if not i:
        base = f'number/{"collect" if re.search("collect|find|trophy", group.lower()) else "stats"}/{gamemap.slug(name)}' if kind == 'number' else f'{kind}/{gamemap.slug(name)}'
        if any(f['kind'] == kind and gamemap.plain(f['name']) == gamemap.plain(name) and f.get('group', '') == group for f in facts.values()): return False
        i, n = base, 2
        while i in facts: i = f'{base}-{n}'; n += 1
    facts[i] = {'name': name, **({'safe': safe} if safe and gamemap.plain(safe) != gamemap.plain(name) else {}), 'kind': kind, **({'group': group} if group else {}), **({'total': total} if total and 0 < total < 10 ** 7 else {})}; return True


def read(text, had=None):
    """({ID: fact}, {kind: how many it says there are}, whether it's finished, pages it used). had: what's there already, for the rest of a list that was cut off."""
    text = str(text or '').replace('\r', '\n').replace('\xa0', ' ')
    if len(text) > BIG: raise ValueError('That’s too big for a list. Up to 3 MB fits.')
    facts, totals, done, cites, before = dict((had or {}).get('facts') or {}), dict((had or {}).get('totals') or {}), False, list((had or {}).get('cites') or []), len(((had or {}).get('facts') or {}))
    if '"facts"' in text or re.search(r'"[a-z]+/[a-z0-9/-]+"\s*:\s*\{', text):  # a save map's checklist, whole or cut off
        try: raw = gamemap.read_text(text); rows, done = raw.get('facts') or {}, True; cites += [x for x in raw.get('cites') or [] if isinstance(x, str)]
        except (ValueError, AttributeError): rows = {m[1]: m[2] for m in re.finditer(r'"([a-z0-9]+(?:/[a-z0-9-]+){1,3})"\s*:\s*(\{[^{}]*\})', text)}
        for i, f in rows.items():
            try: f = json.loads(f) if isinstance(f, str) else f
            except ValueError: continue
            if isinstance(f, dict) and ID.fullmatch(i): add(facts, i, f.get('name'), f.get('safe'), f.get('kind') if f.get('kind') in KINDS else i.split('/')[0], f.get('group'), f.get('total') if type(f.get('total')) is int else None)
    else:
        kind, group, piped = '', '', False
        for line in text.split('\n'):
            line = line.strip()
            if not line or line.startswith('```') or re.fullmatch(r'[|\s:\-–—=_*]+', line): continue
            if re.fullmatch(r'\W*END\W*', line): done = True; continue
            if m := re.search(r'https?://\S+', line):
                if len(cites) < 40 and '|' not in line: cites.append(m[0].rstrip('.,)')); continue
            cells = [x.strip().strip('`*') for x in line.strip('|').split('|')] if '|' in line else []
            if cells and re.fullmatch(r'\W*totals?\W*', cells[0], re.I):
                for x in cells[1:]:
                    if m := re.fullmatch(r'([a-z]+)\D{0,3}(\d{1,6})', x.lower()): totals[m[1]] = max(int(m[2]), totals.get(m[1], 0)) if m[1] in KINDS else totals.pop(m[1], 0)
                totals = {k: v for k, v in totals.items() if k in KINDS}; piped = True; continue
            if len(cells) > 2:
                piped = True; i = bare(cells[0]).lower()
                if re.fullmatch(r'id|name|\#', i): continue
                if not ID.fullmatch(i): cells = [''] + cells; i = ''
                cells += [''] * 6; word = cells[3].lower().split(); k = word[0].strip(':()') if word else ''; k = k if k in KINDS else i.split('/')[0] if i and i.split('/')[0] in KINDS else kind_of_head(cells[3]) or 'side'
                number = re.search(r'\d{1,6}', cells[3]) if k == 'number' else None; had_ = len(facts); add(facts, i, cells[1], cells[2], k, cells[4], int(number[0]) if number else None)
                if len(facts) > had_ and cells[5]: facts[next(reversed(facts))]['save'] = gamemap.line(cells[5], 160)
                continue
            if piped: continue   # what an AI says around it
            head = re.fullmatch(r'#+\s*(.+?)\s*:?|\*\*(.+?)\*\*\s*:?|([^:]{2,50}):|([A-Z][A-Z \-&]{3,40})', line)
            words = next((x for x in head.groups() if x), '') if head else line if kind_of_head(line) and not re.search(r'^[\-*•]|\d', line) and len(line) < 30 and re.fullmatch('|'.join(f'(?:{p})' for _, p in HEADS), re.sub(r'[^a-z\- ]', '', line.lower()).strip()) else ''
            if words: kind, group = kind_of_head(words) or kind or 'side', gamemap.line(words.strip(' :'), 60); continue
            if len(line) > 200: continue
            name = re.sub(r'^\d{1,3}[.)]\s+', '', bare(line)); name, many = number_in(name)
            if len(name) < 2: continue
            k = kind or noai.kind_of(name)
            if many and k not in ('number',) and many < 2: many = None
            add(facts, '', name, '', 'number' if many else k, 'Collectibles' if many and k == 'collect' else group, many, False)
        done = done or not piped
    if len(facts) > MOST: raise ValueError(f'A list can have up to {MOST:,} things in it.')
    if len(facts) == before: raise ValueError('I couldn’t find anything new in that. A list has one thing on each line. From your AI, copy everything in the code block.' if not before else 'There’s nothing new in that. Copy the part that comes after what’s here already.')
    have = counted(facts); return facts, totals, done and all(have[k] >= v for k, v in totals.items()), list(dict.fromkeys(cites))[:40]


def bring(item, text, more=False):
    """Put a list in, or add the rest of one that was cut off."""
    had = load(item) if more else None; facts, totals, done, cites = read(text, had)
    probe = gamemap.blank('x'); probe['facts'] = {i: {k: f[k] for k in ('name', 'safe', 'kind') if k in f} for i, f in facts.items()}; gamemap.check(probe)   # the same rules as every map
    return save(item, {'v': 1, 'facts': facts, 'totals': totals, 'done': done, 'cites': cites, 'at': time.time()})


def finish(item):
    """It's complete as it is, whatever the totals said."""
    c = load(item)
    if c: c['done'] = True; save(item, c)


def from_map(item, m):
    """The checklist of a save map that's on this PC already."""
    facts = {i: {k: f[k] for k in ('name', 'safe', 'kind') if f.get(k)} for i, f in m['facts'].items() if not part_of(i)}
    if not facts: raise ValueError('There’s nothing in that map yet.')
    for i, f in m['facts'].items():
        if i in facts and type(f.get('total')) is int: facts[i]['total'] = f['total']
    return save(item, {'v': 1, 'facts': facts, 'totals': {}, 'done': True, 'cites': m.get('cites') or [], 'at': time.time()})


def part_of(i): return re.fullmatch(r'collect/parts-[a-z0-9-]+/\d+', i) is not None   # one of the many that are only counted


# ---------------------------------------------------------------- saying what's in it

def summary(c):
    """[{'kind', 'label', 'n', 'say'}]: 24 story, 50 collectibles, 5 challenges."""
    n = {k: 0 for k in KINDS}
    for f in c['facts'].values():
        if f['kind'] == 'number' and f.get('total'): n['collect'] += f['total']
        else: n[f['kind']] += 1
    say = lambda k, v: f'{v:,} {"story" if k == "story" else "online" if k == "online" else ONE[k] if v == 1 else SAID[k]}' if k != 'number' else f'{v:,} {"number" if v == 1 else "numbers"} to count'
    return [{'kind': k, 'label': KINDS[k], 'n': v, 'say': say(k, v)} for k, v in n.items() if v]


def missing(c):
    have = counted(c['facts']); return [f'{SAID[k]}: {have[k]:,} of {v:,}' for k, v in (c.get('totals') or {}).items() if have.get(k, 0) < v]


def told(item, c=None):
    c = c or load(item)
    return {'n': len(c['facts']), 'at': int(c['at'] * 1000), 'done': bool(c['done']), 'missing': missing(c), 'sum': summary(c), 'linked': c.get('linked') or {'n': 0, 'new': 0}} if c else None


def names(c):
    """For the box where somebody types what they did: [ID, name, name without spoilers, kind, how many, group]."""
    return [[i, f['name'], f.get('safe', ''), f['kind'], f.get('total', 0), f.get('group', ''), bool(f.get('own'))] for i, f in c['facts'].items()]


def shown(f): return f.get('safe') or f['name']


STEM = lambda w: re.sub(r'(?<=\w\w\w)e$', '', re.sub(r'(?<=\w\w)(ies|y|es|s|ed|ing)$', '', w))
DULL = {'the', 'and', 'for', 'with', 'from', 'into', 'mission', 'quest', 'level', 'chapter', 'finished', 'completed', 'complete', 'finish', 'found', 'got', 'get', 'did', 'won', 'beat', 'one', 'main', 'story', 'side', 'collectible', 'collectable', 'another', 'first', 'next', 'last'}
SAME = {'died': 'death', 'dead': 'death', 'die': 'death', 'dies': 'death', 'deaths': 'death', 'killed': 'kill', 'kills': 'kill', 'defeated': 'kill', 'defeat': 'kill', 'beaten': 'kill', 'slain': 'kill', 'purchased': 'bought', 'buy': 'bought', 'met': 'meet', 'rescued': 'rescue', 'broke': 'break', 'broken': 'break'}
def token(w): return STEM(SAME.get(w.lower(), w.lower()))
def words(text):
    out = {token(w) for w in re.findall(r'[a-z]{3,}|\d+', str(text or '').lower()) if w not in DULL}; return out - {'kill'} or out


def find(c, text, kinds=()):
    """The one thing in the list that somebody's own words mean, or None. A wrong name is worse than none."""
    said, plain = words(text), gamemap.plain(text)
    if not plain: return None
    rows = [(i, f) for i, f in c['facts'].items() if not kinds or f['kind'] in kinds]
    same = [i for i, f in rows if plain in (gamemap.plain(f['name']), gamemap.plain(f.get('safe', '')))]
    if len(same) == 1: return same[0]
    if not said: return None
    fits = []
    for i, f in rows:
        for name in (f['name'], f.get('safe', '')):
            its = words(name)
            if its and {w for w in its if w.isdigit()} == {w for w in said if w.isdigit()} and (its <= said or said <= its and len(''.join(said)) > 4): fits.append((len(its ^ said), i)); break
    fits.sort(); return fits[0][1] if fits and (len(fits) == 1 or fits[0][0] < fits[1][0]) else None


def of_report(c, r):
    """Which thing in the list a report is about: the one that was picked, or the one its words mean."""
    if r.get('fact') in c['facts']: return r['fact']
    if r['kind'] in ('start', 'nothing', 'steam'): return None
    if r['kind'] == 'other' and re.search(r'\b(?:start|began|begin|enter|lost|los[et]|fail|reload|load|quit)', r['what'], re.I): return None   # not something that was finished
    detail = r.get('detail') or ('' if r['kind'] == 'other' else r.get('what') or '')
    if detail and r.get('many', 1) == 1 and (i := find(c, detail, {'mission': ('story', 'side', 'challenge'), 'objective': ('story', 'side', 'challenge')}.get(r['kind'], ()))): return i
    if r['kind'] == 'other': return find(c, r['what'], ('number',)) or (find(c, r['what'], [k for k in KINDS if k != 'number']) if r.get('many', 1) == 1 and not detail else None)
    return find(c, detail, ('number',)) if detail else None


def also_counts(c, r, i):
    """"Won race: Canyon, stage 1" is that stage, and one more of the races won."""
    if r['kind'] != 'other' or not i or c['facts'][i]['kind'] == 'number': return None
    return find(c, r['what'], ('number',))
