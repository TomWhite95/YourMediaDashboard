"""Asks the real TVmaze, once in a while and never as part of the tests that must pass: do its answers still have the shape we expect?"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard')); sys.dont_write_bytecode = True
import artwork, episodes, several
found = several.find('shows', 'Doctor Who 1-3'); hit = found['hits'][0]
print('found', hit['title'], hit['year'], hit['about'], bool(hit['thumb']), 'and', len(found['hits']) - 1, 'more; seasons', [(s['number'], s['year'], s['episodes'], s['hours']) for s in found['seasons']][:4], 'of', len(found['seasons']), 'wanted', found['wanted'])
for n in found['seasons'][:3]:
    r = several.fill('shows', hit['title'], hit['id'], n['number']); print('season', n['number'], r['attrs'], 'cover', len(r['cover'] or b''), r['again'])
    assert r['cover'] and not r['again']
artwork.ART_CONFIG = Path('no keys')
for name in ('Fawlty Towers', 'Doctor Who', 'Coronation Street', 'The Simpsons', 'Yes Minister', 'Open All Hours'):
    hit = several.find('shows', name)['hits'][0]; show = episodes.look(hit['id']); some = 'all' if name != 'Coronation Street' else [show['seasons'][0]['number']]
    made = episodes.make(episodes.tidy({'id': hit['id'], 'seasons': some, 'specials': True})); rows = made['data']['episodes']; regular = [e for e in rows if e['n'] is not None]; out = [e for e in regular if episodes.is_out(e)]
    kinds = {i.get('type') for i in several.tv(f'/shows/{hit["id"]}/images')['rows']}; print('episodes of', show['title'], show['year'], show['status'], len(rows), 'with', len(rows) - len(regular), 'specials;', sum(bool(e['about']) for e in out), 'of', len(out), 'described,', sum(bool(e.get('wiki')) for e in out), 'by Wikipedia; pictures', sorted(map(str, kinds)), len(made['html']) // 1000, 'KB; next', episodes.progress(made['data'], {})['next'][:1], 'later', [(e['s'], e['n'], e['date'], e.get('at')) for e in regular if not episodes.is_out(e)][:3])
    print('   ', next(({k: e[k] for k in ('title', 'date', 'about')} for e in out if e.get('wiki')), out[0]['about'][:120] if out else '')); assert out and episodes.read(made['html'].encode())
for name, season in (('Fawlty Towers', 1), ('The Simpsons', 2), ('Doctor Who', 1), ('Coronation Street', 1), ('Yes Minister', 1)):   # as if TVmaze had no descriptions
    hit = several.find('shows', name)['hits'][0]; rows = [{**e, 'about': ''} for e in episodes.episodes_of(hit['id']) if e['s'] == season]; time.sleep(5)
    print('Wikipedia on', hit['title'], season, ':', episodes.fill_gaps(hit['title'], rows), 'of', len(rows), '|', next((e['title'] + ': ' + e['about'] for e in rows if e['about']), ''))
try: print('everything of a soap:', len(episodes.make(episodes.tidy({'id': several.find('shows', 'Coronation Street')['hits'][0]['id'], 'seasons': 'all'}))['data']['episodes']))
except ValueError as error: print('everything of a soap:', error)
for kind, title in (('books', 'Dune'), ('games', 'Portal 2'), ('movies', 'Alien')):
    first = several.find(kind, title)['hits'][0]
    for wait in (0, 20, 40, 60):   # as patient as the app
        time.sleep(wait); r = several.fill(kind, first['title'], first['id'])
        if not r['again']: break
        print('  waiting:', r['again'])
    print(kind, first['title'], first['year'], r['attrs'], 'cover', len(r['cover'] or b''), r['again'])
