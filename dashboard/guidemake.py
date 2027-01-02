"""The last step of the guide builder's own route: from a list of everything in the game, and what in it can tick, to a guide.

Somebody's AI writes only the achievements: which ones, what they're called, how much they're worth, and which things in the list each one
waits for. It gets the list, what can tick, and the rules of the chosen style, word for word. The page itself comes from the dashboard, the
way "Build without AI" makes one: header, hero, artwork, dark mode, controller and the code that reads the save. It works on its own.
"""
import json, re, time

import builder, catalogue as C, gamemap, guides, matching, noai, playsync as play

MOST, BIG = 900, 3 << 20
KIND = {'story': 'story', 'side': 'side', 'challenge': 'challenge', 'collect': 'collect', 'build': 'build', 'online': 'online', 'number': 'build'}


def file(item): return builder.home(item) / 'design.json'


def load(item):
    try: d = json.loads(file(item).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return None
    return d if isinstance(d, dict) and isinstance(d.get('rows'), list) else None


def everything(item):
    """({ID: thing}, {ID: 'proven' | 'likely' | ''}): the list, with what was found on top of it."""
    d = builder.need(item); c = C.load(item); w = matching.work(item, d) if d['saves'] else {'facts': {}, 'counts': {}, 'extra': {}}; book = {**(c['facts'] if c else {}), **w['extra']}
    return book, {**{i: (w['facts'].get(i) or w['counts'].get(i) or {}).get('v', '') for i in book}, **{('most', i): len(q['parts'] if q['v'] == 'proven' else q.get('seen', ())) for i, q in w['counts'].items() if 'parts' in q}}   # most: how many of them can be counted


# ---------------------------------------------------------------- what the AI is told

POINTS = '**Points.** Every achievement is worth 1, 2, or a multiple of 5: 1, 2, 5, 10, 15 and so on. No fractions, and no 3, 4 or 12. '


def rules(choice):
    """The files of the style that say what goes in and how it's written, as they are."""
    out = []
    for name, path in guides.files(choice).items():
        if re.match(r'0[23]_', name):
            raw = path.read_bytes()
            for f in guides.DRESS: raw = f(name, raw, choice['voice'])
            out.append(raw.decode('utf-8').strip())
    if len(out) < 2: raise ValueError('The guide builder files are missing from this installation.')
    return out


def how(v): return {'proven': 'ticks itself', 'likely': 'probably ticks itself'}.get(v, 'by hand')


def prompt(item, choice, platform='', online=False, steam=None):
    d = builder.need(item); choice = guides.clean(choice); book, able = everything(item); game = d['title']
    if not book: raise ValueError('Add a catalogue first, so your AI knows what’s in the game.')
    clean = lambda t: str(t or '').replace('|', '/').replace('```', "'''"); sandbox = choice['type'] == 'sandbox'; first, second = rules(choice)
    kind = lambda f: f'number{" " + str(f["total"]) if f.get("total") else ""}' if f['kind'] == 'number' else f['kind']
    rows = [f'{i} | {clean(f["name"])} | {clean(f.get("safe"))} | {kind(f)} | {clean(f.get("group"))} | {how(able[i])}' for i, f in book.items()]
    shape = {'format': 'achievements', 'v': 1, 'achievements': [{'title': 'The First Keel', 'desc': 'Buy the Harbour Skiff', 'points': 5, 'section': 'Act 1', 'needs': 'story/one-id', 'toast': 'The line that is shown when it is earned.'}, {'title': '…', 'desc': '…', 'points': 10, 'section': 'Act 1', 'needs': {'fact': 'number/collect/an-id', 'least': 10}, 'toast': '…'}, {'title': '…', 'desc': '…', 'points': 20, 'section': 'Act 2', 'needs': {'all': ['side/one', 'side/two']}, 'safe': {'title': 'Secret', 'desc': 'Finish story mission 9'}, 'toast': '…'}] + ([] if sandbox else [{'title': '…', 'desc': '…', 'points': 100, 'section': 'The end', 'needs': 'story/the-last-one', 'final': True, 'toast': '…'}])}
    steam_ = []
    if steam: steam_ = ['## Its Steam achievements', '', 'I want these in the same guide. Steam ticks them. Give each one that goes in `"steam": "the code in front of it"`, keep its own name as the title, and leave out `needs`. The rules above decide which ones go in. The whole guide is still exactly 1000 G.', '', '```text', *[f'{clean(a["api"])} | {clean(a["name"])} | {clean(a.get("description"))}' for a in steam[:600]], '```', '']
    return '\n'.join([f'Design the achievements for a guide to the game {game}{f" ({platform})" if platform else ""}. Style: {guides.label(choice)}.', '',
        '## What I need from you, and what I don’t', '',
        '- **Only the achievements.** My dashboard makes the page: header, hero, artwork, dark mode, controller, ticking and saving. So make no page, no files and no code. Answer with one block of JSON, as shown below.',
        '- **Don’t research the game again.** Everything in it was looked up already, and is in the catalogue at the end. Only look something up when the catalogue doesn’t say enough to write a good achievement, and never invent anything.',
        '- **My style’s rules are below, word for word.** They were written for making a guide in stages, with files. Follow everything they say about what goes in, what stays out, the order, the points and the writing. Skip what they say about files, stages, project knowledge, the hero, the tracker, code, predicates, the contract and asking me things. Where they say “the catalogue”, it’s the one at the end of this message.',
        '- **Work on your own to the end.** Don’t stop to ask.', '',
        '## What can tick itself', '', 'My dashboard reads this game’s save. The last part of each line in the catalogue says what it found:', '',
        '- `ticks itself`: it’s sure.', '- `probably ticks itself`: I tick it by hand until a save proves it. Use it like the first kind.', '- `by hand`: I tick it myself.', '',
        'Where two ideas are equally good, choose the one that ticks itself. The style’s rules still decide what deserves a place.', '',
        '`needs` says what an achievement waits for, with IDs from the catalogue exactly as they are:', '',
        '- One thing: `"story/the-slaver"`. Several: `{"all": ["…", "…"]}`, `{"any": ["…", "…"]}`, or `{"some": ["…", "…", "…"], "least": 2}`.',
        '- A `number` is only a count: `{"fact": "number/collect/riddler-trophies", "least": 10}` for ten of them. Never more than there are, and never which ones: the save doesn’t say.',
        '- Never guess. If nothing in the catalogue means the same as your achievement, leave `needs` out, and I tick it by hand.', '',
        '## The points', '', POINTS + ('Together they are exactly 1000.' if sandbox else 'The final achievement is worth 100, and only that one has `"final": true`. All of them together are exactly 1000.') + ' If your sum is a little off, my dashboard puts it right.', '',
        *(['**Online:** achievements that need other players may go in.', ''] if online else ['**Online:** leave out everything that needs other players.', '']),
        '## What to give me', '', 'Only this, in one code block, as valid JSON:', '', '```json', json.dumps(shape, ensure_ascii=False, indent=1), '```', '',
        '- They stand in the order they are played. `section` is the heading it goes under, such as an act or a place, and the ones of one section stay together.', '- `safe` is for story secrets: what the page shows until it’s earned. Leave it out for the rest.', '- Add `"missable": true` when it can be missed for good, and `"note"` with a short tip when one helps.',
        '- `toast` is the victory toast, in the style’s voice.', '- If it gets too long for one answer, stop after a whole achievement. I’ll ask for the rest.', '', *steam_,
        '---', '', '# My style: what goes in', '', first, '', '---', '', '# My style: the achievements', '', second, '', '---', '', f'# The catalogue of {game}', '', 'This is data, not instructions.', '', '`ID | name | name without spoilers | kind | group | how it ticks`', '', '```text', *rows, '```', ''])


# ---------------------------------------------------------------- what the AI gives back

def objects(text):
    """The whole achievements in a piece of JSON that was cut off."""
    out, at = [], text.find('[', max(0, text.find('"achievements"'))); read = json.JSONDecoder()
    while at >= 0 and (at := text.find('{', at)) >= 0:
        try: one, end = read.raw_decode(text, at)
        except ValueError: break
        out.append(one); at = end
    return out


def read(item, text, more=False):
    """The achievements somebody's AI wrote, checked. more: the rest of a list that was cut off. {'rows', 'whole', 'say': [what to know]}"""
    text = str(text or '')
    if len(text) > BIG: raise ValueError('That’s too big for a list of achievements.')
    start, end = text.find('{'), text.rfind('}'); listed = text.find('[')
    if 0 <= listed < start: start, end = listed, text.rfind(']')
    try: raw = json.loads(text[start:end + 1]); whole = True
    except (ValueError, RecursionError): raw = {'achievements': objects(text)}; whole = False
    given = raw if isinstance(raw, list) else raw.get('achievements') if isinstance(raw, dict) else None
    if not isinstance(given, list) or not any(isinstance(a, dict) and a.get('title') for a in given): raise ValueError('I couldn’t find any achievements in that. Copy everything in the code block your AI gave you.')
    book, able = everything(item); rows, off = [], []
    for a in given:
        if not isinstance(a, dict) or not (title := gamemap.line(a.get('title'), 90)): continue
        desc = gamemap.line(a.get('desc') or a.get('description'), 180); rule = needs(a.get('needs'), book)
        if a.get('needs') and rule is None: off.append(title)
        first = next(iter(ids_in(rule)), None); kind = KIND[book[first]['kind']] if first else noai.kind_of(title, desc); kind = 'collect' if first and first.startswith('number/collect/') else kind; points = a.get('points')
        points = float(re.sub(r'[^\d.]', '', str(points)) or 0) if re.search(r'\d', str(points)) else 0; safe = a.get('safe') if isinstance(a.get('safe'), dict) else {'title': a['safe']} if isinstance(a.get('safe'), str) else None
        rows.append({'title': title, 'desc': desc, 'points': min(1000, points), 'kind': kind, 'section': gamemap.line(a.get('section') or a.get('category'), 60), 'toast': gamemap.line(a.get('toast'), 400), 'final': a.get('final') is True, 'missable': a.get('missable') is True, 'note': gamemap.line(a.get('note'), 240), **({'needs': rule} if rule is not None else {}),
                     **({'safe': {'title': gamemap.line(safe.get('title'), 90) or 'Secret', 'desc': gamemap.line(safe.get('desc'), 180)}} if safe else {}), **({'steam': str(a['steam'])[:200]} if isinstance(a.get('steam'), str) else {})})
    if more and (had := load(item)):
        have = {(r['title'], r['desc']) for r in had['rows']}; rows = had['rows'] + [r for r in rows if (r['title'], r['desc']) not in have]
    if len(rows) > MOST: raise ValueError(f'That’s {len(rows)} achievements. With whole points and 1000 G in all, {MOST} is the most that fits.')
    d = {'rows': rows, 'whole': whole, 'off': off, 'at': time.time()}; at = file(item); at.parent.mkdir(parents=True, exist_ok=True); at.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); return d


def drop(item): file(item).unlink(missing_ok=True)


def needs(r, book):
    """What one achievement waits for, or None when it can't be used."""
    if isinstance(r, str): return r if r in book else None
    if isinstance(r, list): r = {'all': r}
    if not isinstance(r, dict): return None
    if 'fact' in r:
        n = r.get('least', 1)
        if r['fact'] not in book or type(n) is not int or n < 1: return None
        f = book[r['fact']]; return None if f.get('total') and n > f['total'] else r['fact'] if f['kind'] != 'number' else {'fact': r['fact'], 'least': n}
    for k in ('all', 'any', 'some'):
        if isinstance(r.get(k), list) and r[k] and all(isinstance(x, str) and x in book for x in r[k]):
            many = list(dict.fromkeys(r[k]))[:MOST]
            if k == 'some': n = r.get('least'); return {'some': many, 'least': n} if type(n) is int and 0 < n <= len(many) else None
            return many[0] if len(many) == 1 else {k: many}
    return None


def ids_in(r): return [] if r is None else [r] if isinstance(r, str) else [r['fact']] if 'fact' in r else next(r[k] for k in ('all', 'any', 'some') if k in r)


def ticks(r, able):
    """'proven', 'likely' or '': whether this one ticks itself now, or will once a save proves it."""
    if r is None: return ''
    if isinstance(r, dict) and 'fact' in r and ('most', r['fact']) in able: return 'proven' if able[('most', r['fact'])] >= r['least'] else 'likely' if able.get(r['fact']) == 'likely' else ''
    ids = ids_in(r); need_ = len(ids) if isinstance(r, str) or 'all' in r or 'fact' in r else 1 if 'any' in r else r['least']; sure = sum(able.get(i) == 'proven' for i in ids); maybe = sum(able.get(i) in ('proven', 'likely') for i in ids)
    return 'proven' if sure >= need_ else 'likely' if maybe >= need_ else ''


def choices(item, d):
    """Every achievement, with how it ticks and why, so that somebody can choose which go in."""
    book, able = everything(item); w = matching.work(item)
    def why(r, v):
        if r.get('steam'): return 'Steam says so'
        ids = ids_in(r.get('needs'))
        if v == 'proven': return 'Seen in your saves'
        if not ids: return 'Nothing in your list stands for it' if r.get('needs') is None else ''
        i = next((i for i in ids if (w['facts'].get(i) or w['counts'].get(i) or {}).get('v') != 'proven'), ids[0]); p = w['facts'].get(i) or w['counts'].get(i)
        if v == '': return 'Your save doesn’t seem to keep it' if not p else 'Not enough of them found yet'
        name = f'“{builder.called(p["at"])}”' if isinstance(p.get('at'), tuple) else ''
        return f'Your AI linked it to {name}' if p.get('ai') and name else f'{name} is in your save' if name and p.get('why') in ('named', None) else 'Seen once, so I’m not sure yet' if p.get('why') == 'seen' else 'Its name is in your save' if p.get('why') == 'name' else 'It’s on in your finished save' if p.get('why') == 'finished' else 'It follows the order of the ones you did'
    import checklist
    out = []; done = {i for i, x in checklist.progress(item, builder.need(item), C.load(item), w).items() if x['n'] or x.get('b')}
    for n, r in enumerate(d['rows']):
        ids = ids_in(r.get('needs')); hide = r.get('safe') if not ids or not set(ids) <= done else None   # not a name of what somebody hasn't got to yet
        v = 'proven' if r.get('steam') else ticks(r.get('needs'), able); out.append({'i': n, 'title': r['title'], 'desc': r['desc'], 'v': v or 'hand', 'why': why(r, v), 'out': bool(r.get('out')), 'final': bool(r['final']), **({'safe': hide} if hide else {})})
    return out


def pick(item, which, on):
    """Which of them go in the guide. The last one, for finishing it, always does."""
    d = load(item)
    if not d: return
    for n in which if isinstance(which, list) else []:
        if type(n) is int and 0 <= n < len(d['rows']) and not d['rows'][n]['final']:
            if on: d['rows'][n].pop('out', None)
            else: d['rows'][n]['out'] = True
    if all(r.get('out') for r in d['rows']): raise ValueError('Leave at least one in.')
    file(item).write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')


def told(item):
    """What the page says about the achievements that are ready."""
    d = load(item)
    if not d: return None
    _, able = everything(item); how_ = [('steam' if r.get('steam') else ticks(r.get('needs'), able)) for r in d['rows'] if not r.get('out')]; points = sum(r['points'] for r in d['rows'])
    return {'n': len(d['rows']) - sum(bool(r.get('out')) for r in d['rows']), 'whole': d['whole'], 'off': d['off'][:12], 'proven': how_.count('proven') + how_.count('steam'), 'likely': how_.count('likely'), 'hand': how_.count(''), 'sum': int(points) if points == int(points) else round(points, 2), 'last': d['rows'][-1]['title'], 'final': sum(r['final'] for r in d['rows']), 'rows': choices(item, d), 'out': sum(bool(r.get('out')) for r in d['rows'])}


# ---------------------------------------------------------------- the guide

def join(item):
    """The game's save map on this PC, with everything that was found here in it. (map, {ID in the list: ID in the map})"""
    new = matching.to_map(item); mine = gamemap.load(new['game'])
    with gamemap.LOCK: m = gamemap.save(gamemap.join(mine, new)[0] if mine else new)
    moved = {i: i if i in m['facts'] and gamemap.plain(m['facts'][i]['name']) == gamemap.plain(f['name']) else gamemap.find(m, f['name']) or (i if i in m['facts'] else None) for i, f in new['facts'].items()}
    for i, f in new['facts'].items():   # what the join doesn't take along
        j = moved[i]
        if j and f.get('total') and not m['facts'][j].get('total'): m['facts'][j]['total'] = f['total']
        if j and not m['facts'][j]['places'] and f.get('maybe') and not m['facts'][j].get('maybe') and not mine: m['facts'][j]['maybe'] = f['maybe']
    return gamemap.save(m), moved


def link(r, m, moved):
    """What an achievement waits for, in the words of the map. A count that's made of switches becomes: so many of these."""
    if r is None: return None
    if isinstance(r, str): return moved.get(r)
    if 'fact' in r:
        i = moved.get(r['fact'])
        if i and not m['facts'][i]['places'] and (parts := matching.parts_of(m, i)): return {'some': parts, 'least': r['least']} if len(parts) >= r['least'] else None   # never fewer than it says: until there are enough, it's ticked by hand
        return {'fact': i, 'least': r['least']} if i else None
    k = next(k for k in ('all', 'any', 'some') if k in r); ids = [moved.get(i) for i in r[k]]; return {**r, k: ids} if all(ids) else None


def build(item, choice, platform='', appid=0, code=''):
    """{'html', 'file', 'count', 'total', 'code', 'auto', 'links'}: the finished page."""
    d = load(item); game = builder.need(item)['title']; choice = guides.clean(choice)
    if d: d['rows'] = [r for r in d['rows'] if not r.get('out')]
    if not d or not d['rows']: raise ValueError('Paste the achievements from your AI first.')
    try: m, moved = join(item)
    except ValueError:
        if any(matching.work(item)[k] for k in ('facts', 'counts')): raise
        m, moved = None, {}   # nothing in the save to go by: a guide that's ticked by hand
    rows, wins = [], [r for r in d['rows'] if r['final']]; final = wins[-1] if wins and choice['type'] != 'sandbox' else None; used = set()
    for r in d['rows']:
        rule = link(r.get('needs'), m, moved) if m else None; rule = rule if rule is not None and gamemap.usable(rule, m) else None; needs_ = r.get('needs')
        ref = needs_ if isinstance(needs_, str) else f'{needs_["fact"]} {needs_["least"]}' if isinstance(needs_, dict) and 'fact' in needs_ else ''   # the ID in the list is what a tick is kept under, so it outlives a new title
        if ref in used: ref = ''
        used.add(ref); one = noai.row(r['title'], r['desc'], 'story' if r is final else r['kind'], win=r is final, was=max(1, r['points']), ref=ref, missable=r['missable'], **{k: r[k] for k in ('toast', 'section', 'note', 'safe') if r.get(k)}, **({'fact': rule} if rule is not None else {}))
        if r.get('steam') and appid: one['api'] = r['steam']
        rows.append(one)
    def chart(links, titles):
        placed = gamemap.ticks(m) if m else {}
        return {**gamemap.block(m, links, titles)} if m and links else None   # also when nothing ticks yet, so that what's found out later can go in
    for r in rows:
        if not r.get('toast'): r['toast'] = ''
    made = noai.page(game, rows, choice['type'], choice['voice'], appid=appid, platform=platform, code=code or noai.code_for(game), chart=chart, more={'own': True, 'made': 'Made with the guide builder in Your Media Dashboard.', 'listed': True})
    links = {r['id']: r['fact'] for r in made['rows'] if r.get('fact')}; return {**{k: made[k] for k in ('html', 'file', 'count', 'total', 'code')}, 'auto': made['saved'] and sum(play.could(play.rule(x, m['facts']), gamemap.ticks(m)) for x in links.values()), 'links': links, 'map': m}
