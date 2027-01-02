"""The list of the game, for the AI that makes the whole guide: what there is, what's done, and where the save keeps it as far as that's known.
It saves the AI looking the game up again. It's a start, not a limit: what the save keeps and the list lacks may go in too."""
import json

import catalogue as C, checklist, gamemap, matching
import builder as B

KIND = {'story': 'story', 'side': 'side', 'challenge': 'challenge', 'collect': 'collectible', 'build': 'upgrade', 'online': 'online'}
SURE = {'seen': 'proven', 'later': 'proven'}


def clean(x): return ' '.join(str(x or '').replace('|', '/').replace('`', "'").replace('<', '(').split())[:180]


def places(item):
    """{ID in the list: (proven or guess, where, ready to go in a map)}."""
    try: w = matching.work(item)
    except (ValueError, OSError, KeyError): return {}, {}
    out = {}
    for i, p in {**w['facts'], **w['counts']}.items():
        v = 'proven' if p['v'] == 'proven' else 'guess'
        if isinstance(p.get('at'), tuple) and p['at'] and p['at'][0] != 'level': out[i] = (v, json.dumps(list(p['at']), ensure_ascii=False) + (' goes off' if (p.get('row') or {}).get('off') else ''))
        elif p.get('parts') and isinstance(p['parts'][0], tuple): out[i] = (v, f'a row of {len(p["parts"])}, from {json.dumps(list(p["parts"][0]), ensure_ascii=False)} to {json.dumps(list(p["parts"][-1]), ensure_ascii=False)}')
        elif p.get('later'): out[i] = (v, 'a save in a later level')
    return out, w


def ready(item):
    """What was proven in a save without names, word for word as a map wants it. The AI could never find these by reading."""
    try: m = matching.to_map(item)
    except (ValueError, OSError, KeyError, TypeError): return []
    out = []
    for i, f in m['facts'].items():
        for n, how, *at in f['places'][:1]:
            s = m['sources'][n]
            if s['format'] == 'bytes': out.append((i, f['name'], n + 1, s['read'][how], at[0] if at else 0))
    return out[:400]


ASK = '''## Ask me one thing first

**This is the one time you stop and ask me something.** It goes before every rule elsewhere that says not to ask, and it comes before you make anything. In your first reply, read what is known about my save further on, and what I did when it says so, and show me in plain, short words:

1. **Ticks by itself.** My saves showed it, or it’s clear from its name in the save or from the map.
2. **Probably ticks by itself.** Your best guess, with the reason in a few words.
3. **You’d tick this by hand.** Worth having, but the save doesn’t seem to show it.

- Put things that belong together on one line, such as “All five bosses” or “Fishbones, a count for each level”. Number the lines straight through, 25 at most.
- No spoilers: what I haven’t done yet gets a name that gives nothing away.
- No names out of the save, no code and no points yet.
- End with: “Which of these do you want in your guide? Say all, or give me the numbers to leave out. Anything you want to add?” Then stop, and wait for my answer.

After my answer, build everything without asking anything else. What I leave out doesn’t become an achievement. What I want goes in, also when the guide type would leave it out. A guess I said yes to goes in the map, even where a rule says never to guess, and your final message names it as a guess.

'''


def section(item):
    """'' without a list."""
    c = C.load(item); d = B.load(item)
    if not c or not d or not c['facts']: return ''
    where, w = places(item); done = checklist.progress(item, d, c, w) if w else {}; rows = []
    for i, f in c['facts'].items():
        x = done.get(i) or {}; n = x.get('now') if x.get('now') is not None else x.get('n') or 0; mark = (f'{n} so far' if n else '') if f['kind'] == 'number' else 'done' if n or x.get('b') else ''
        v, at = where.get(i, ('', '')); kind = KIND.get(f['kind']) or ('number' + (f', {f["total"]} in all' if f.get('total') else ''))
        rows.append(f'{clean(f["name"])} | {clean(f.get("safe"))} | {kind} | {clean(f.get("group"))} | {mark} | {f"{v}: {at}" if at else ""}')
    out = ['### What there is to do: I have this already', '',
        'This is my own list of the game. **For Stage 2, start from it and don’t look up again what there is.** Only look up what a line still needs: where it is, how it’s done, when it can be done first, and whether it can be missed.', '',
        '- **It’s a start, not a limit.** It was written without the save. When the save keeps something the list lacks, such as a count for each level, mistakes made, or somebody you meet, use it. When a line is wrong or two are the same, put it right and tell me.',
        '- What goes in the guide, and what each achievement is, stays up to the rules of the guide type.',
        '- **The last part says where the save keeps it.** `proven`: my saves showed it, so use exactly that place. `guess`: my dashboard thinks so. Check it against the other names, and use a better one when there is one. Empty: not known, so look for it in the names of the save yourself. For a row of many, look for one number that counts them all, or one for each level.',
        '- **Link everything whose name is clear, also in the levels I haven’t reached.** I only play the first part before I ask for a guide. When `boss1` is what I beat at the end of level one, `boss2` to `boss5` are the others.', '',
        'name | name without spoilers | kind | where | done | in the save', '', '```text', *rows, '```']
    if (r := ready(item)):
        out += ['', '**Ready for the map.** This save has no names, so these places can’t be found by reading it. My dashboard worked them out from what I did. Copy `read` and the place exactly:', '', '```text', *[f'{clean(name)} | file {n} | read: {json.dumps(how, ensure_ascii=False)} | place: {json.dumps(at, ensure_ascii=False)}' for _, name, n, how, at in r], '```']
    return '\n'.join(out)
