"""What a save keeps, in words an AI can go by: finalBoss1Defeated = no. Only names and small numbers, and only when somebody copies the message.

Text out of the save, long numbers (such as an account's), and anything that looks like a folder or an address are left out. What an AI says
stands for something is a guess like any other: it takes a save in which it happens to prove it.
"""
import re, time

import catalogue as C, playsync as play
import builder as B

MOST, LONG = 260, 12000
_kept = {}


def fine(at): return all(isinstance(x, int) and x < 10 ** 6 or isinstance(x, str) and 0 < len(x) < 60 and not re.search(r'[@\\]|://|^[A-Za-z]:|\d{7}|(?:[Pp]os(?:ition)?[XYZ_ ]|[a-z](?:Pos|Rot|Position|Rotation|Vector|Time|Date|Stamp|Seed|Hash|Volume|Width|Height)(?:[XYZ]?[A-Z]?\d*)$)', x) for x in at)
def label(at): return '/'.join(str(x) for x in at)
def plain(text): return re.sub(r'[\s`\'"]+', '', re.sub(r'\s*[›>.\[\]]+\s*', '/', str(text or ''))).strip('/').replace('//', '/').lower()


def rows(flat):
    """([(name, value)], {plain name: place, or the places of a whole row}) of one save."""
    good = {at: v for at, v in flat.items() if at and fine(at) and (n := play.number(v)) is not None and 0 <= n < 10 ** 7 and float(n).is_integer()}
    key = f'{len(good)} {hash(tuple(good.items()))}'
    if key in _kept: return _kept[key]
    many = {}
    for at in good: many.setdefault(tuple('*' if isinstance(x, int) or str(x).isdigit() else x for x in at), []).append(at)
    out, find = [], {}
    for shape, ats in many.items():
        for at in ats: find.setdefault(plain(label(at)), at)
        if len(ats) > 6 and '*' in shape:
            on = sum(play.number(good[at]) != 0 for at in ats); find.setdefault(plain(label(shape)), ats); out.append((label(shape), f'{len(ats)} of these, {on} on'))
        else: out += [(label(at), ('yes' if good[at] else 'no') if isinstance(good[at], bool) else str(int(play.number(good[at])))) for at in ats]
    while len(_kept) > 6: _kept.pop(next(iter(_kept)))
    _kept[key] = (out, find); return out, find


def of(item, d=None):
    """The newest save's own names, or nothing when it has none."""
    d = d or B.load(item)
    if not d or not d['saves']: return [], {}
    main = B.main_of(item, d); s = next((s for s in reversed(d['saves']) if s['w'] == main), d['saves'][-1]); o = B.opened(item, s)
    return rows(o['flat']) if o and o['kind'] in play.TREES else ([], {})


def text(item):
    out, size = [], 0
    for name, value in of(item)[0][:MOST]:
        size += len(name) + len(value) + 4
        if size > LONG: break
        out.append(f'{name} = {value}')
    return '\n'.join(out)


def section(item):
    """The part of the catalogue's message about the save. '' without names in it."""
    names = text(item)
    return '' if not names else '\n'.join(['', '', '**What the game’s own save keeps**', '',
        'These are names from my save of this game, with what they are set to now. Use them for two things:', '',
        '- When a name clearly stands for something in your list, put it at the end of that line as a sixth part, exactly as it’s written here: `challenge/the-dogcatcher | The Dogcatcher | | challenge | Bosses | finalBoss1Defeated`. For one of a row, put its number in place of the star. Leave that part empty when you aren’t sure. A wrong one is worse than none.',
        '- When it keeps something a player does that isn’t in your list yet, such as mistakes made or animals met, add a line for it, with its name at the end. Leave out settings, positions, timers and the like.', '', '```text', names, '```'])


def links_prompt(item):
    """For a list that's there already: only which name stands for what."""
    c = C.load(item); names = text(item)
    if not c: raise ValueError('Add a catalogue first.')
    if not names: raise ValueError('This save has no names in it that an AI could go by.')
    return '\n'.join([f'Below is a list of what there is to do in the game {B.need(item)["title"]}, and the names that its save keeps, with what they are set to now. Work out which name stands for which line of the list. Look the game up where that helps.', '',
        'Give me only this, in one code block, and END on its own line at the end:', '', '```text', 'ID | name in the save', 'NEW | what a player would call it | number | name in the save', 'NEW | what a player would call it | tick | name in the save', 'END', '```', '',
        '- One line for each match. The ID and the name in the save exactly as they are written below. For one of a row, put its number in place of the star.', '- Leave out every line you aren’t sure of. A wrong one is worse than none.',
        '- NEW is for something a player does that the save keeps and my list hasn’t got, such as mistakes made or animals met. Not for settings, positions, timers and the like. `number` when it’s counted, `tick` when it’s done once.', '',
        '**The list**', '', '```text', *[f'{i} | {f["name"]}' for i, f in c['facts'].items()], '```', '', '**What the save keeps**', '', '```text', names, '```'])


def bring(item, answer):
    """What the AI said stands for what. (matches, new things)"""
    c = C.load(item); find = of(item)[1]; n = new = 0
    if not c: raise ValueError('Add a catalogue first.')
    for line in str(answer or '')[:C.BIG].replace('\r', '\n').split('\n'):
        cells = [x.strip().strip('`*') for x in line.strip().strip('|').split('|')]
        if len(cells) < 2: continue
        i = cells[0].lower()
        if i in c['facts'] and plain(cells[-1]) in find: c['facts'][i]['save'] = cells[-1][:160]; n += 1
        elif i == 'new' and len(cells) > 3 and plain(cells[-1]) in find:
            had = set(c['facts']); kind = 'number' if 'num' in cells[2].lower() else 'challenge'
            if len(had) < C.MOST and C.add(c['facts'], '', cells[1], '', kind, 'From your save', None):
                j = next(x for x in c['facts'] if x not in had); c['facts'][j].update(own=True, save=cells[-1][:160]); new += 1
    if not n and not new: raise ValueError('I couldn’t find any matches in that. Copy everything in the code block from your AI.')
    probe = C.gamemap.blank('x'); probe['facts'] = {i: {k: f[k] for k in ('name', 'safe', 'kind') if k in f} for i, f in c['facts'].items()}; C.gamemap.check(probe)
    c['linked'] = {'n': n, 'new': new}; c['at'] = time.time(); C.save(item, c); return n, new


def place_of(name, flat): return rows(flat)[1].get(plain(name)) if name else None
