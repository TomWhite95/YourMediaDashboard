"""Asks the real places a library of your own can look things up, once in a while and never as part of the tests that must pass."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard')); sys.dont_write_bytecode = True
import artwork, ownlibs
artwork.ART_CONFIG = Path('no keys'); bad = 0
for source, q, want in (('musicbrainz', 'Abbey Road', 'creator'), ('anime', 'Cowboy Bebop', 'creator'), ('manga', 'Yotsuba', 'creator'), ('openlibrary', 'Watchmen', 'creator'), ('tvmaze', 'Bluey', 'creator'), ('wikipedia', 'Catan', '')):
    try:
        found = ownlibs.find(source, q, hint='Board games' if source == 'wikipedia' else ''); r = found[0]; covers = [h for h in found[:4] if h['cover']]; got = 0
        for h in covers[:3]:
            assert artwork.allowed(h['cover']), h['cover']
            try: got = len(artwork.download(h['cover'], 12 << 20, source)); break
            except Exception as error: print('   cover', h['title'], type(error).__name__, error)
        print(source, '|', len(found), '|', r['title'], '|', r['about'], '|', r['attrs'], '| cover', got, '|', ownlibs.facts(r['id']) if source == 'wikipedia' else ''); assert not want or r['attrs'].get(want); assert got
    except Exception as error: bad += 1; print('BAD', source, type(error).__name__, error)
sys.exit(bool(bad))
