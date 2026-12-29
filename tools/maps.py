#!/usr/bin/env python3
"""Save maps, for whoever looks after them.

  python tools/maps.py                     look at every map in maps/, then write maps/list.json and maps/README.md
  python tools/maps.py add FILE [ISSUE]    take a map somebody shared, joined with the one that's there, not checked yet
  python tools/maps.py from-guide FILE     the same, with the map out of a guide
  python tools/maps.py checked ID…         mark maps as read and approved ("all" for every one), then write the list

Only a map with "checked": true in its file is ever offered in the dashboard. Before you say yes: open the file, look at
which files it reads and what the things are called, and try it on a save. docs/SAVE-MAPS.md says what to look for.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'dashboard'))
import gamemap, mapping, playsync

FOLDER = ROOT / 'maps'
TESTED = {'': 'Not said', 'hardly': 'Hardly', 'partly': 'Partly', 'mostly': 'Mostly', 'finished': 'Fully'}


def one(path):
    raw = json.loads(path.read_text(encoding='utf-8'))
    try: m = gamemap.check(raw)
    except ValueError as error: raise ValueError(f'{path.name}: {error}')
    if gamemap.key_of(m['game']) != path.stem: raise ValueError(f'{path.name}: call the file {gamemap.key_of(m["game"])}.json')
    if gamemap.to_share(m) != m: raise ValueError(f'{path.name}: it still has guesses in it. Those stay with whoever made them.')
    return m, raw.get('checked') is True


def everything(): return {p: one(p) for p in sorted(FOLDER.glob('*.json')) if p.name != 'list.json'}


def put(m, checked=False):
    m = gamemap.to_share(m); path = FOLDER / f'{gamemap.key_of(m["game"])}.json'; FOLDER.mkdir(exist_ok=True)
    path.write_text(json.dumps({**({'checked': True} if checked else {}), **m}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n'); return path


def text():
    return json.dumps({'v': 1, 'maps': [{'id': p.stem, **{k: m[k] for k in ('game', 'platform', 'store', 'build', 'tested', 'by')}, 'mapped': gamemap.mapped(m), 'facts': len(m['facts']), 'rev': gamemap.rev(m)} for p, (m, ok) in everything().items() if ok]}, ensure_ascii=False, indent=1) + '\n'


def page():
    cell = lambda t: str(t).replace('|', '/') or '–'
    rows = [f'| [{cell(m["game"])}]({p.name}) | {gamemap.mapped(m)} of {len(m["facts"])} | {cell(m["platform"])} | {cell(m["store"])} | {cell(m["build"])} | {TESTED[m["tested"]]} | {cell(", ".join(m["by"]))} | {"yes" if ok else "not yet"} |' for p, (m, ok) in everything().items()]
    return '\n'.join(['# Save maps', '', 'What each game’s save looks like, so that any guide for it can tick itself. Your dashboard offers the checked ones by itself when you make a guide.', '',
        'Half-done maps are welcome. To share yours, open **What ticks itself** in your dashboard, press **Make the file**, and [add it here](https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=share-a-map.yml). [How maps work](../docs/SAVE-MAPS.md).', '',
        '“Tested so far” only says how much of the game somebody has tried it with. It isn’t a mark for how well it works.', '', '| Game | Ticks itself | Platform | Store | Exact version | Tested so far | Made by | Checked |', '|---|---|---|---|---|---|---|---|', *rows, '', '<!-- Written by tools/maps.py. Changes made here are lost. -->', ''])


def write(): (FOLDER / 'list.json').write_text(text(), encoding='utf-8', newline='\n'); (FOLDER / 'README.md').write_text(page(), encoding='utf-8', newline='\n')


def main(args):
    if args[:1] == ['checked'] and args[1:]:
        for p, (m, _) in everything().items():
            if args[1:] == ['all'] or p.stem in args[1:]: put(m, True)
    elif args[:1] in (['add'], ['from-guide']) and len(args) > 1:
        raw = Path(args[1]).read_bytes()
        if args[0] == 'add': new = gamemap.check(gamemap.read_text(raw.decode('utf-8', 'replace')))
        else: new = mapping.out_of({'title': json.loads(playsync.slot(raw) or b'{}').get('game') or Path(args[1]).stem, 'platform': '', 'raw': raw, 'code': 'guide'})[0]
        there = FOLDER / f'{gamemap.key_of(new["game"])}.json'
        if there.is_file(): new, told = gamemap.join(one(there)[0], new); print('Joined with the one that was there:', ', '.join(f'{v} {k}' for k, v in told.items() if v) or 'nothing new')
        print('Wrote', put(new).name, '- not checked yet.')
    elif args: raise SystemExit(__doc__)
    write(); got = everything(); print(f'{len(got)} maps, {sum(ok for _, ok in got.values())} of them checked.')


if __name__ == '__main__': main(sys.argv[1:])
