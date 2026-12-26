"""Asks the real TVmaze, once in a while and never as part of the tests that must pass: do its answers still have the shape we expect?"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard')); sys.dont_write_bytecode = True
import artwork, several
found = several.find('shows', 'Doctor Who 1-3'); hit = found['hits'][0]
print('found', hit['title'], hit['year'], hit['about'], bool(hit['thumb']), 'and', len(found['hits']) - 1, 'more; seasons', [(s['number'], s['year'], s['episodes'], s['hours']) for s in found['seasons']][:4], 'of', len(found['seasons']), 'wanted', found['wanted'])
for n in found['seasons'][:3]:
    r = several.fill('shows', hit['title'], hit['id'], n['number']); print('season', n['number'], r['attrs'], 'cover', len(r['cover'] or b''), r['again'])
    assert r['cover'] and not r['again']
artwork.ART_CONFIG = Path('no keys')
for kind, title in (('books', 'Dune'), ('games', 'Portal 2'), ('movies', 'Alien')):
    first = several.find(kind, title)['hits'][0]
    for wait in (0, 20, 40, 60):   # as patient as the app
        time.sleep(wait); r = several.fill(kind, first['title'], first['id'])
        if not r['again']: break
        print('  waiting:', r['again'])
    print(kind, first['title'], first['year'], r['attrs'], 'cover', len(r['cover'] or b''), r['again'])
