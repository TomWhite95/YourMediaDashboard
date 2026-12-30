#!/usr/bin/env python3
"""FriendSync: two dashboards that tick off one game, show or movie together. Run: python tests/test_together.py"""
import base64, json, os, sqlite3, sys, threading, unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T, test_episodes as E
import together as G

KEY = 'pair-tracker-v1'


def guide(code='pair', extra=(), steam=(), title='Pair', parts=5):
    """A small tracker the way the guide builder makes them. The page itself isn't run here: the test says what it would save."""
    rows = [{'id': f'{code}-ach-{n:04}', 'title': t, 'desc': f'Do {t}', 'points': 10} for n, t in enumerate(['First light', 'Second wind', 'Third time', 'Fourth wall', 'Fifth gear', 'Sixth sense', *extra], 1)]
    parts = [{'id': f'{code}-m{n}-secret', 'name': f'Secret {n}'} for n in range(1, parts + 1)]
    block = f'<script type="application/json" id="steam-achievements">{json.dumps({"appid": 480, "total": 60, "count": len(rows), "achievements": [{"api": "API_" + r["id"], "id": r["id"], "title": r["title"], "points": 10} for r in rows if r["title"] in steam]})}</script>' if steam else ''
    return f'''<!DOCTYPE html><html lang="en" data-code="{code}" data-game="{title}"><head><title>{title}</title><script id="hero-art-data" type="application/json">{{}}</script></head><body>{block}
<script>const ACHIEVEMENTS={json.dumps(rows)};const PARTS={json.dumps(parts)};</script></body></html>'''.encode()


class Pair(unittest.TestCase):
    def setUp(self):
        self.a, self.b = T.Dashboard('Ann'), T.Dashboard('Bob'); self.addCleanup(self.a.close); self.addCleanup(self.b.close)
        self.a.api('/friends/address', {'url': f'http://127.0.0.1:{self.a.peer}', 'open_port': False}); self.b.api('/friends/accept', {'code': self.a.api('/friends/invite', {'name': 'x'})['code']})
        self.fa, self.fb = (d.api('/friends')['friends'][0]['id'] for d in (self.a, self.b)); self.pages = {}; self.sync()

    # ---- what people and guides do
    def sync(self, times=2):
        for _ in range(times): self.b.api(f'/friends/{self.fb}/sync', {})
    def sql(self, d, q, *a):
        c = sqlite3.connect(str(d.data / 'media.sqlite3')); c.row_factory = sqlite3.Row
        try: return [dict(r) for r in c.execute(q, a)]
        finally: c.close()
    def item(self, d, i): return next(x for x in d.api('/items')['items'] if x['id'] == i)
    def add(self, d, kind='games', title='Pair', raw=None, **attrs):
        i = d.api('/items', {'type': kind, 'title': title, 'attrs': {'status': 'In-Progress', **attrs}})['item']['id']
        if raw: self.upload(d, i, raw)
        return i
    def upload(self, d, i, raw): return d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(raw).decode()})
    def kept(self, d, i): return json.loads((json.loads(self.sql(d, 'SELECT guide_state FROM items WHERE id=?', i)[0]['guide_state'] or '{}')).get(KEY) or '{}')
    def opened(self, d, i):
        """Opens the guide: the page knows what's kept, saves that, and hears what a friend ticks from here on."""
        self.pages[d, i] = [self.kept(d, i) or {'game': 'pair', 'ticks': {}, 'grades': {}, 'earned': {}, 'revealed': {}, 'resume': None, 'notify': True}, d.api(f'/friendsync/rev/{i}')['rev']]; self.saves(d, i)
    def saves(self, d, i, **more):
        page, rev = self.pages[d, i]; done = [k for k, v in page['ticks'].items() if v]
        d.api(f'/items/{i}/guide-progress', {'storage': {KEY: json.dumps(page), 'gamerscore': '{}'}, 'mate': rev, 'start': self.start(d, i), 'progress': {'mode': 'game', 'core': {'done': len(done), 'total': 11}, 'core_pct': 5, 'gamerscore': {'earned': len(done), 'total': 100}, 'achievements': [{'id': k, 'title': k, 'points': 1} for k in done]}, **more})
    def start(self, d, i): r = self.sql(d, 'SELECT rev FROM guide_starts WHERE item_id=?', i); return r[0]['rev'] if r else 0
    def ticks(self, d, i, *ids, on=True, list_='ticks', value='2026-12-01T10:00:00.000Z'):
        if (d, i) not in self.pages: self.opened(d, i)
        page = self.pages[d, i][0]
        for k in ids:
            if on: page[list_][k] = value; page['revealed'][k] = True; page['resume'] = {'id': k, 'view': 'story'}
            else: page[list_].pop(k, None)
        self.saves(d, i)
    def link(self, i, how='tick', old=False, mine_old=False):
        l = self.a.api('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa, 'old': mine_old})['id']; self.sync(); self.b.api('/friendsync', {'do': 'answer', 'id': l, 'yes': True, 'how': how, 'old': old}); self.sync(); return l
    def of(self, d, l): return next((x for x in d.api('/friendsync')['links'] if x['id'] == l), None)
    def both(self, raw=None, **how):
        a, b = self.add(self.a, raw=raw or guide()), self.add(self.b, raw=raw or guide()); l = self.link(a, **how); self.opened(self.a, a); self.opened(self.b, b); return a, b, l


class Games(Pair):
    def test_asking(self):
        i = self.add(self.a, raw=guide(), notes='my secret plan', rating='4'); self.assertIn('Choose a friend', self.a.fails('/friendsync', {'do': 'ask', 'item': i, 'friend': 'x'})[1])
        l = self.a.api('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa})['id']; self.assertEqual(self.of(self.a, l)['state'], 'asked'); self.assertIn('linked already', self.a.fails('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa})[1])
        self.sync(); now = self.b.api('/friendsync'); self.assertEqual([(x['title'], x['mine'], x['guide'], x['shared']) for x in now['asked']], [('Pair', None, True, True)]); self.assertEqual(now['links'], [])
        self.ticks(self.a, i, 'pair-m1-secret'); self.sync(); self.assertEqual(len(self.b.api('/friendsync')['asked']), 1)      # nothing goes anywhere before a yes
        self.b.api('/friendsync', {'do': 'answer', 'id': l, 'yes': False}); self.assertEqual(self.b.api('/friendsync')['asked'], []); self.sync(); self.assertEqual(self.of(self.a, l)['state'], 'no'); self.assertEqual(self.b.api('/items')['items'], [])
        self.a.api('/friendsync', {'do': 'forget', 'id': l}); self.assertIsNone(self.of(self.a, l)); self.sync()
        # Asked again, and this time they say yes: the entry and its guide come along, the notes and the rating don't.
        l = self.a.api('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa})['id']; self.sync(); self.b.api('/friendsync', {'do': 'answer', 'id': l, 'yes': True}); mine = self.b.api('/items')['items'][0]
        self.assertEqual((mine['title'], mine['walkthrough_file'], mine['attrs'].get('notes'), mine['attrs'].get('rating')), ('Pair', True, None, None)); self.sync(); self.assertEqual((self.of(self.a, l)['state'], self.of(self.a, l)['fit'], self.of(self.b, l)['fit']), ('on', 'same', 'same'))
        self.assertEqual(self.kept(self.b, mine['id']), {})      # from before the yes: not copied, because nobody asked for it

    def test_taken_back(self):
        i = self.add(self.a, raw=guide()); l = self.a.api('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa})['id']; self.sync(); self.a.api('/friendsync', {'do': 'stop', 'id': l}); self.sync(); self.assertEqual(self.b.api('/friendsync')['asked'], []); self.assertIn('gone', self.b.fails('/friendsync', {'do': 'answer', 'id': l, 'yes': True})[1])

    def test_both_ways(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-ach-0001'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-ach-0001'}); self.assertEqual(self.kept(self.b, b)['revealed'], {}); self.assertIsNone(self.kept(self.b, b)['resume'])  # only the ticks, not what is open or shown
        self.assertEqual([x['name'] for x in self.of(self.b, l)['ticked']], ['First light', 'Secret 1']); self.assertIn(b, self.b.api('/friendsync')['settle'])
        self.saves(self.b, b); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-ach-0001'})   # a page that was open all along doesn't wipe them
        self.opened(self.b, b); self.assertEqual(self.b.api('/friendsync')['settle'], []); self.assertEqual(self.item(self.b, b)['guide_progress']['gamerscore']['earned'], 2)
        self.ticks(self.b, b, 'pair-m2-secret'); self.sync(); self.opened(self.a, a); self.assertEqual(set(self.kept(self.a, a)['ticks']), {'pair-m1-secret', 'pair-ach-0001', 'pair-m2-secret'})
        for _ in range(3): self.sync()
        self.assertEqual([self.sql(d, 'SELECT * FROM friendsync_out') for d in (self.a, self.b)], [[], []]); self.assertEqual((self.of(self.a, l)['many'], self.of(self.b, l)['many']), (1, 2))   # and nothing goes round in circles

    def test_medals(self):
        a, b, l = self.both(); self.ticks(self.b, b, 'pair-m1-secret', list_='grades', value=2); self.sync(); self.opened(self.a, a); self.assertEqual(self.kept(self.a, a)['grades'], {'pair-m1-secret': 2})
        self.ticks(self.a, a, 'pair-m1-secret', list_='grades', value=3); self.sync(); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 3}); n = self.of(self.b, l)['ticked'][0]['n']; self.b.api('/friendsync', {'do': 'undo', 'id': l, 'n': n}); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 2})   # back to what it was

    def test_medals_lowered(self):
        """Never below what you had yourself."""
        a, b, l = self.both(); self.ticks(self.b, b, 'pair-m1-secret', list_='grades', value=2); self.sync(); self.opened(self.a, a); put = lambda v, *ids: (self.ticks(self.a, a, *ids, list_='grades', value=v), self.sync())
        put(3, 'pair-m1-secret', 'pair-m2-secret'); self.opened(self.b, b); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 3, 'pair-m2-secret': 3}); put(1, 'pair-m1-secret', 'pair-m2-secret'); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 2, 'pair-m2-secret': 1})
        self.assertEqual(sorted(x['name'] for x in self.of(self.b, l)['gone']), ['Secret 1', 'Secret 2']); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret', on=False, list_='grades'); self.sync(); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 2})
        self.ticks(self.a, a, 'pair-m3-secret', list_='grades', value=3); self.ticks(self.a, a, 'pair-m3-secret', list_='grades', value=1); self.sync(); self.assertEqual(self.kept(self.b, b)['grades'], {'pair-m1-secret': 2, 'pair-m3-secret': 1})      # lowered before he heard of it

    # ---- unticking
    def has(self, d, i): return {k.removeprefix('pair-').removesuffix('-secret') for k in self.kept(d, i)['ticks']}
    def test_unticking_goes_along(self):
        """The four rows of issue 98: both sides end up the same."""
        a, b, l = self.both(); one, two = 'pair-m1-secret', 'pair-m2-secret'; self.ticks(self.a, a, one, 'pair-m5-secret'); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm5'})
        self.ticks(self.a, a, one, on=False); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), ({'m5'}, {'m5'})); self.saves(self.b, b); self.assertEqual(self.has(self.b, b), {'m5'})                        # 2, also when his page was open all along
        self.ticks(self.a, a, two); self.ticks(self.a, a, two, on=False); self.assertEqual(self.sql(self.a, 'SELECT * FROM friendsync_out'), []); self.sync(); self.assertEqual(self.has(self.b, b), {'m5'}); self.assertEqual(self.of(self.b, l)['many'], 1)   # 3, never sent
        self.ticks(self.a, a, one); self.sync(); self.opened(self.b, b); self.ticks(self.b, b, one, on=False); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), ({'m1', 'm5'}, {'m5'}))                       # she did it herself, so he can't take it away
        self.ticks(self.a, a, one, on=False); self.sync(); self.ticks(self.a, a, one); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), ({'m1', 'm5'}, {'m1', 'm5'}))                                       # 4
        for _ in range(3): self.sync()
        self.assertEqual([self.sql(d, 'SELECT * FROM friendsync_out') for d in (self.a, self.b)], [[], []])

    def test_unticking_both_ways(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret'); self.ticks(self.b, b, 'pair-m2-secret'); self.sync(); self.opened(self.a, a); self.opened(self.b, b); self.ticks(self.a, a, 'pair-m1-secret', on=False); self.ticks(self.b, b, 'pair-m2-secret', on=False); self.sync(3); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), (set(), set()))

    def test_what_you_did_yourself_stays(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret'); self.ticks(self.b, b, 'pair-m1-secret'); self.sync(); self.opened(self.b, b)                                                    # both did the first at the same time
        self.ticks(self.b, b, 'pair-m2-secret', on=False); self.ticks(self.b, b, 'pair-m2-secret'); self.sync(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret', on=False); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), (set(), {'m1', 'm2'}))   # and the second he took off and did himself
        self.assertEqual(self.of(self.b, l)['gone'], [])

    def test_what_his_own_save_says_stays(self):
        """She ticked it first, and then his own game says it's done as well."""
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret'); self.sync(); d = self.b.data / 'play-undo'; d.mkdir(exist_ok=True); (d / f'{b}.json').write_text(json.dumps({'title': 'Pair', 'batches': [{'at': 1, 'ids': ['pair-m1-secret'], 'changes': []}]}))
        self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret', on=False); self.sync(); self.assertEqual(self.has(self.b, b), {'m1'})

    def test_emptying_a_guide_is_not_unticking(self):
        ids = [f'pair-m{n}-secret' for n in range(1, 6)]; everything = {f'm{n}' for n in range(1, 6)}
        def fresh(d, i, **more): self.pages[d, i][0].update(ticks={}, grades={}, revealed={}, resume=None); self.saves(d, i, **more)
        a, b, l = self.both(); self.ticks(self.a, a, *ids); self.sync(); fresh(self.a, a); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), (set(), everything))      # the guide's own Reset, in one that doesn't say so
        self.ticks(self.a, a, ids[0]); self.sync(); self.ticks(self.a, a, ids[0], on=False); self.sync(); self.assertEqual(self.has(self.b, b), everything)      # a slip the second time through: his is from the first time
        self.a.api('/friendsync', {'do': 'stop', 'id': l}); self.sync(); self.b.api(f'/items/{b}/again', {'do': 'start', 'site': 'keep'}); self.pages.pop((self.b, b)); l = self.link(a); self.opened(self.b, b)
        self.ticks(self.a, a, ids[0]); self.sync(); self.assertEqual(self.has(self.b, b), {'m1'}); fresh(self.a, a, wiped=True); self.sync(); self.assertEqual(self.has(self.b, b), {'m1'})        # only one thing, and Reset was pressed
        self.ticks(self.a, a, *ids[:3]); self.sync(); self.a.api(f'/items/{a}/again', {'do': 'start', 'site': 'keep'}); self.pages.pop((self.a, a)); self.opened(self.a, a); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'})      # Start again
        self.a.api(f'/items/{a}/again', {'do': 'back'}); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'}); self.upload(self.a, a, guide('other')); self.sync(); self.upload(self.a, a, guide()); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'})      # another guide, and this one again
        self.a.api(f'/items/{a}', method='DELETE'); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'})

    def test_unticked_while_one_pc_was_off(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret'); self.sync(); self.b.stop(); self.ticks(self.a, a, 'pair-m1-secret', on=False); self.ticks(self.a, a, 'pair-m3-secret'); self.a.stop(); self.a.start(); self.ticks(self.a, a, 'pair-m3-secret', on=False); self.b.start(); self.sync(); self.assertEqual((self.has(self.a, a), self.has(self.b, b)), ({'m2'}, {'m2'}))

    def test_undoing_what_they_unticked(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret'); self.sync(); self.ticks(self.a, a, 'pair-m1-secret', on=False); self.sync(); x = self.of(self.b, l); self.assertEqual(([r['name'] for r in x['gone']], [r['name'] for r in x['ticked']], x['many']), (['Secret 1'], ['Secret 2'], 1))
        self.b.api('/friendsync', {'do': 'undo', 'id': l, 'n': x['gone'][0]['n']}); self.assertEqual(self.has(self.b, b), {'m1', 'm2'}); self.saves(self.b, b); self.assertEqual(self.has(self.b, b), {'m1', 'm2'}); self.sync(); self.assertEqual(self.has(self.a, a), {'m2'}); self.assertEqual(self.of(self.b, l)['gone'], [])
        self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.ticks(self.a, a, 'pair-m1-secret', on=False); self.sync(); self.assertEqual(self.has(self.b, b), {'m1', 'm2'})      # he said it's his, so it stays now
        self.assertIn('unticked', (self.ticks(self.a, a, 'pair-m2-secret', on=False), self.sync(), self.b.api(f'/friendsync/rev/{b}'))[2]['say']); self.assertEqual(self.has(self.b, b), {'m1'})

    def test_asked_about_unticking_too(self):
        a, b, l = self.both(how='ask'); ids = ['pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret']; self.ticks(self.a, a, *ids); self.sync(); self.b.api('/friendsync', {'do': 'did', 'id': l, 'yes': True}); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'})
        self.ticks(self.a, a, *ids[:2], on=False); self.sync(); ask = self.of(self.b, l)['ask']; self.assertEqual(sorted((x['name'], x['off']) for x in ask), [('Secret 1', True), ('Secret 2', True)]); self.assertEqual(self.has(self.b, b), {'m1', 'm2', 'm3'}); by = {x['name']: x['n'] for x in ask}
        self.b.api('/friendsync', {'do': 'did', 'id': l, 'n': by['Secret 1'], 'yes': True}); self.b.api('/friendsync', {'do': 'did', 'id': l, 'n': by['Secret 2'], 'yes': False}); self.assertEqual(self.has(self.b, b), {'m2', 'm3'})
        self.b.api('/friendsync', {'do': 'set', 'id': l, 'how': 'tick'}); self.ticks(self.a, a, ids[2], on=False); self.sync(); self.assertEqual(self.has(self.b, b), {'m2', 'm3'})        # he had said he did that one too
        self.b.api('/friendsync', {'do': 'set', 'id': l, 'how': 'ask'}); self.ticks(self.a, a, 'pair-m4-secret'); self.sync(); self.assertEqual(len(self.of(self.b, l)['ask']), 1); self.ticks(self.a, a, 'pair-m4-secret', on=False); self.sync(); self.assertEqual(self.of(self.b, l)['ask'], [])      # a question that has gone out of date

    def test_a_friend_on_the_version_before(self):
        """6.1.0 only knows ticks. What it can't read it skips, and what it kept is understood here."""
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.ticks(self.a, a, 'pair-m1-secret', on=False); out = json.loads(self.sql(self.a, 'SELECT tick FROM friendsync_out')[0]['tick']); self.assertEqual((out['v'], G.good_value(out['v'])), (False, False)); self.sync(); self.assertEqual(self.has(self.b, b), set())
        self.ticks(self.a, a, 'pair-m2-secret'); self.sync(); c = sqlite3.connect(str(self.b.data / 'media.sqlite3')); link = json.loads(c.execute('SELECT data FROM friendsync').fetchone()[0]); link['theirs'] = list(link['theirs']); link.pop('run', None); link.pop('yes', None); c.execute('UPDATE friendsync SET data=?', (json.dumps(link),)); c.commit(); c.close()
        self.ticks(self.a, a, 'pair-m2-secret', on=False); self.sync(); self.assertEqual(self.has(self.b, b), set())

    def test_undo(self):
        a, b, l = self.both(); self.ticks(self.b, b, 'pair-m5-secret'); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret'); self.sync(); rows = self.of(self.b, l)['ticked']; self.assertEqual(len(rows), 3); one = next(r for r in rows if r['name'] == 'Secret 2')
        self.b.api('/friendsync', {'do': 'undo', 'id': l, 'n': one['n']}); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-m3-secret', 'pair-m5-secret'}); self.saves(self.b, b); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-m3-secret', 'pair-m5-secret'})
        self.b.api('/friendsync', {'do': 'undo', 'id': l}); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m5-secret'}); self.sync(); self.assertEqual(len(self.kept(self.a, a)['ticks']), 4); self.assertEqual(self.of(self.b, l)['many'], 0)   # hers stay
        self.assertIn('nothing to undo', self.b.fails('/friendsync', {'do': 'undo', 'id': l})[1])

    def test_one_thing_in_two_lists(self):
        a, b, l = self.both(); self.opened(self.a, a); p = self.pages[self.a, a][0]; p['ticks']['pair-m1-secret'] = 1; p['times'] = {'pair-m1-secret': '2026-12-01T10:00:00.000Z'}; self.saves(self.a, a); self.sync()
        self.assertEqual(self.kept(self.b, b)['times'], {'pair-m1-secret': '2026-12-01T10:00:00.000Z'}); self.assertEqual(self.of(self.b, l)['many'], 1); self.b.api('/friendsync', {'do': 'undo', 'id': l, 'n': self.of(self.b, l)['ticked'][0]['n']}); self.assertEqual((self.kept(self.b, b)['ticks'], self.kept(self.b, b)['times']), ({}, {}))

    def test_ask_first(self):
        a, b, l = self.both(how='ask'); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret'); self.sync(); self.assertEqual(self.kept(self.b, b)['ticks'], {}); ask = self.of(self.b, l)['ask']; self.assertEqual(sorted(x['name'] for x in ask), ['Secret 1', 'Secret 2', 'Secret 3'])
        by = {x['name']: x['n'] for x in ask}; self.b.api('/friendsync', {'do': 'did', 'id': l, 'n': by['Secret 1'], 'yes': True}); self.b.api('/friendsync', {'do': 'did', 'id': l, 'n': by['Secret 2'], 'yes': False}); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret'})
        self.b.api('/friendsync', {'do': 'set', 'id': l, 'how': 'tick'}); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-m3-secret'}); self.sync(); self.assertEqual(self.of(self.b, l)['ask'], [])

    def test_when_a_pc_is_off(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret'); self.b.stop(); self.ticks(self.a, a, 'pair-m2-secret'); self.a.stop(); self.a.start(); self.ticks(self.a, a, 'pair-m3-secret'); self.b.start(); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret'})

    def test_both_call_at_once(self):
        """When both have an address, both call. They can do that at the same moment, and nothing may get lost or go wrong."""
        a, b = T.Dashboard('Cleo'), T.Dashboard('Dan'); self.addCleanup(a.close); self.addCleanup(b.close)
        for d in (a, b): d.api('/friends/address', {'url': f'http://127.0.0.1:{d.peer}', 'open_port': False})
        b.api('/friends/accept', {'code': a.api('/friends/invite', {'name': 'x'})['code']}); fb, fa = b.api('/friends')['friends'][0]['id'], a.api('/friends')['friends'][0]['id']; b.api(f'/friends/{fb}/sync', {}); wrong = []
        def call(d, f):
            for n in range(12):
                d.api('/items', {'type': 'books', 'title': f'Book {n}', 'attrs': {'status': 'Backlog'}})
                try: d.api(f'/friends/{f}/sync', {})
                except Exception as error: wrong.append(error)
        both = [threading.Thread(target=call, args=x) for x in ((a, fa), (b, fb), (a, fa), (b, fb))]; [t.start() for t in both]; [t.join() for t in both]
        for d in (a, b): self.assertNotIn('exception', (d.data.parent / 'log.txt').read_text().lower()); self.assertEqual([p.name for p in (d.data / 'friends').glob('*/*.tmp')], [])
        self.assertEqual(wrong, []); b.api(f'/friends/{fb}/sync', {}); self.assertEqual([len(d.api('/friends/library')['items']) for d in (a, b)], [24, 24])

    def test_never_opened(self):
        a = self.add(self.a, raw=guide()); b = self.add(self.b, raw=guide()); l = self.link(a); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); now = self.b.api('/friendsync'); self.assertEqual((now['settle'], self.of(self.b, l)['waits']), ([b], 1))
        self.opened(self.b, b); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret'}); self.assertGreater(self.b.api(f'/friendsync/rev/{b}')['rev'], self.pages[self.b, b][1]); self.assertIn('Ann ticked “Secret 1”', self.b.api(f'/friendsync/rev/{b}')['say'])   # so the open page loads anew

    def test_what_was_done_before(self):
        a, b = self.add(self.a, raw=guide()), self.add(self.b, raw=guide()); self.ticks(self.a, a, 'pair-m1-secret', 'pair-m2-secret'); self.ticks(self.b, b, 'pair-m3-secret'); l = self.link(a, old=True); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret'}); self.assertEqual(set(self.kept(self.a, a)['ticks']), {'pair-m1-secret', 'pair-m2-secret'})  # each decides for themselves
        self.a.api('/friendsync', {'do': 'set', 'id': l, 'old': True}); self.sync(3); self.assertEqual(set(self.kept(self.a, a)['ticks']), {'pair-m1-secret', 'pair-m2-secret', 'pair-m3-secret'}); self.assertTrue(all(x['old'] for x in self.of(self.b, l)['ticked']))

    def test_keeping_mine_to_myself(self):
        a, b, l = self.both(); self.a.api('/friendsync', {'do': 'set', 'id': l, 'quiet': True}); self.ticks(self.a, a, 'pair-m1-secret'); self.ticks(self.b, b, 'pair-m2-secret'); self.sync(); self.assertEqual((set(self.kept(self.b, b)['ticks']), set(self.kept(self.a, a)['ticks'])), ({'pair-m2-secret'}, {'pair-m1-secret', 'pair-m2-secret'}))
        self.opened(self.a, a); self.a.api('/friendsync', {'do': 'set', 'id': l, 'quiet': False}); self.ticks(self.a, a, 'pair-m3-secret'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m2-secret', 'pair-m3-secret'})

    def test_official_ones_have_to_be_earned(self):
        a, b, l = self.both(guide(steam=('First light', 'Second wind'))); self.ticks(self.a, a, 'pair-ach-0001', 'pair-ach-0003'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-ach-0003'}); self.assertEqual(self.of(self.b, l)['site'], 'Steam')
        only = self.add(self.a, title='All Steam', raw=guide('full', steam=('First light', 'Second wind', 'Third time', 'Fourth wall', 'Fifth gear', 'Sixth sense'), parts=0)); self.assertIn('have to be earned', self.a.fails('/friendsync', {'do': 'ask', 'item': only, 'friend': self.fa})[1])

    def test_different_guides(self):
        a, b = self.add(self.a, raw=guide()), self.add(self.b, raw=guide('other', title='Pair')); self.ticks(self.b, b, 'other-m1-secret'); l = self.link(a); self.opened(self.a, a); self.assertEqual(self.of(self.b, l)['fit'], 'other'); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'other-m1-secret'}); self.assertEqual(self.of(self.b, l)['many'], 0)
        self.b.api('/friendsync', {'do': 'guide', 'id': l}); self.assertEqual(self.of(self.b, l)['fit'], 'same'); self.sync(); self.assertIn('pair-m1-secret', self.kept(self.b, b)['ticks']); self.assertIn('other-m1-secret', self.kept(self.b, b)['ticks'])   # and nothing of his own was thrown away

    def test_two_versions_of_one_guide(self):
        a, b = self.add(self.a, raw=guide(extra=('Seventh heaven',))), self.add(self.b, raw=guide()); l = self.link(a); self.sync(); self.opened(self.b, b); self.assertEqual((self.of(self.a, l)['fit'], self.of(self.b, l)['fit']), ('close', 'close')); self.ticks(self.a, a, 'pair-ach-0007', 'pair-m1-secret'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret'})
        self.upload(self.b, b, guide(extra=('Seventh heaven',))); self.sync(); self.assertEqual(self.of(self.b, l)['fit'], 'same')
        # The same code by chance, for something else entirely
        self.upload(self.b, b, guide().replace(b'First', b'Uno').replace(b'Second', b'Dos').replace(b'Third', b'Tres').replace(b'Secret', b'Hidden')); self.sync(); self.assertEqual(self.of(self.b, l)['fit'], 'other')

    def test_private_and_deleted(self):
        a, b, l = self.both(); x = self.item(self.a, a); self.a.api(f'/items/{a}', {'type': 'games', 'title': 'Pair', 'attrs': {**x['attrs'], 'private': 'yes'}}, method='PATCH'); self.sync(); self.assertEqual((self.of(self.a, l)['state'], self.of(self.b, l)['state']), ('away', 'away')); self.ticks(self.b, b, 'pair-m1-secret'); self.sync(); self.assertEqual(self.kept(self.a, a)['ticks'], {})
        said = (self.b.data / 'friends' / self.fb / 'snapshot.json').read_text(); self.assertNotIn('Pair', said)
        self.a.api(f'/items/{a}', {'type': 'games', 'title': 'Pair', 'attrs': {**x['attrs'], 'private': ''}}, method='PATCH'); self.sync(); self.assertEqual(self.of(self.b, l)['state'], 'on'); self.assertEqual(set(self.kept(self.a, a)['ticks']), {'pair-m1-secret'})   # they waited
        self.a.api(f'/items/{a}', method='DELETE'); self.sync(); self.assertEqual(self.of(self.b, l)['state'], 'left'); hidden = self.add(self.a, title='Mine', raw=guide(), private='yes'); self.assertIn('can’t see', self.a.fails('/friendsync', {'do': 'ask', 'item': hidden, 'friend': self.fa})[1])

    def test_stopping(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.b.api('/friendsync', {'do': 'stop', 'id': l}); self.ticks(self.a, a, 'pair-m2-secret'); self.sync(); self.ticks(self.a, a, 'pair-m3-secret'); self.sync(); self.assertEqual((self.of(self.a, l)['state'], self.of(self.b, l)['state']), ('left', 'stopped')); self.assertEqual((set(self.kept(self.b, b)['ticks']), len(self.kept(self.a, a)['ticks'])), ({'pair-m1-secret'}, 3))
        self.b.api('/friendsync', {'do': 'undo', 'id': l}); self.assertEqual(self.kept(self.b, b)['ticks'], {})            # that still works
        again = self.link(a); self.assertIsNone(self.of(self.a, l)); self.opened(self.b, b); self.ticks(self.b, b, 'pair-m5-secret'); self.sync(); self.assertIn('pair-m5-secret', self.kept(self.a, a)['ticks']); self.assertNotEqual(again, l)

    def test_starting_again(self):
        a, b, l = self.both(); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.opened(self.b, b); self.b.api(f'/items/{b}/again', {'do': 'start', 'site': 'keep'}); self.pages.pop((self.b, b)); self.opened(self.b, b); self.sync(); self.assertEqual((self.kept(self.b, b)['ticks'], set(self.kept(self.a, a)['ticks'])), ({}, {'pair-m1-secret'}))
        self.a.api(f'/items/{a}/again', {'do': 'start', 'site': 'keep'}); self.pages.pop((self.a, a)); self.opened(self.a, a); self.ticks(self.a, a, 'pair-m1-secret'); self.sync(); self.assertEqual(set(self.kept(self.b, b)['ticks']), {'pair-m1-secret'})     # a second time through together

    def test_a_friend_who_is_not_ready(self):
        i = self.add(self.a, raw=guide()); self.b.api(f'/friends/{self.fb}/sync', {}); f = self.a.data / 'friends' / self.fa / 'snapshot.json'; d = json.loads(f.read_text()); d.pop('friendsync'); f.write_text(json.dumps(d))
        self.assertFalse(self.a.api('/friendsync')['friends'][0]['ready']); self.assertIn('needs to update', self.a.fails('/friendsync', {'do': 'ask', 'item': i, 'friend': self.fa})[1])

    def test_unlinked(self):
        a, b, l = self.both(); self.b.api(f'/friends/{self.fb}', method='DELETE'); self.assertEqual(self.of(self.b, l)['state'], 'gone'); self.b.api('/friendsync', {'do': 'forget', 'id': l}); self.assertIsNone(self.of(self.b, l)); self.ticks(self.b, b, 'pair-m1-secret')

    def test_nothing_else_can_be_changed(self):
        """Somebody else's dashboard can send what it likes. Only things the linked guide knows can get a tick."""
        import tempfile, peers
        d = T.Dashboard('Cleo'); self.addCleanup(d.close); d.api('/friends/address', {'url': f'http://127.0.0.1:{d.peer}', 'open_port': False}); a, other = self.add(d, raw=guide()), self.add(d, title='Not linked', raw=guide()); self.opened(d, a); self.opened(d, other); say = {'links': []}
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); them = peers.Peers(temp.name, me=lambda: {'name': 'Eve', 'gamertag': ''}, snapshot=lambda f: {'library': [], 'gaming': {}, 'friendsync': say}, cover=None, guide=None, avatar=None); fid = them.accept(d.api('/friends/invite', {'name': 'x'})['code'])
        l = d.api('/friendsync', {'do': 'ask', 'item': a, 'friend': fid})['id']; at = lambda *p: list(p); before = self.item(d, a)['attrs']
        bad = [at(KEY, 'ticks', '__proto__'), at(KEY, 'ticks', 'not-in-the-guide'), at(KEY, 'settings', 'pair-m1-secret'), at(KEY, 'resume', 'id'), at('elsewhere', *'abcdefgh', 'pair-m1-secret'), at(KEY), 'watched', 'tvm-1', {'x': 1}, None, 5, at(KEY, 'notify'), at(KEY, 'game'), at(KEY, 'ticks', ['-', 'pair-m1-secret']), at('gamerscore', 'earned')]
        now = [{'n': n, 't': t, 'v': '2026-12-01T10:00:00.000Z', 'name': 'x', 'at': 1} for n, t in enumerate(bad, 1)] + [{'n': 90, 't': at(KEY, 'ticks', 'pair-m1-secret'), 'v': 'javascript:alert(1)'}, {'n': 91, 't': at(KEY, 'ticks', 'pair-m2-secret'), 'v': {'at': 1}}, {'n': 92, 't': at(KEY, 'ticks', 'pair-m3-secret'), 'v': '2999-01-01T00:00:00Z'}, {'n': 93, 't': at(KEY, 'ticks', 'pair-m4-secret'), 'v': True, 'name': '<b>x</b>'}, 'junk', {'n': 'x'}]
        g = d.api('/friendsync'); self.assertEqual(g['links'][0]['state'], 'asked'); facts = {'kind': 'games', 'mark': G.print_of(guide(), __import__('re').compile(rb'(<script[^>]*id="hero-art-data"[^>]*>)(.*?)(</script>)', 16)), 'code': 'pair', 'count': 11}
        say['links'] = [{'id': l, 'say': 'yes', 'host': False, 'item': 1, 'type': 'games', 'title': 'Pair', 'guide': facts, 'got': 10 ** 18, 'want': True, 'out': now}, {'id': 'f' * 16, 'say': 'yes', 'host': True, 'item': other, 'type': 'games', 'title': 'Not linked', 'guide': facts, 'out': now}, {'id': 'x'}, 7]; them.sync(fid)
        self.assertEqual(self.kept(d, a)['ticks'], {'pair-m4-secret': True}); self.assertEqual({k: v for k, v in self.kept(d, a).items() if k != 'ticks'}, {'game': 'pair', 'grades': {}, 'earned': {}, 'revealed': {}, 'resume': None, 'notify': True}); self.assertEqual(self.kept(d, other)['ticks'], {}); self.assertEqual(self.item(d, a)['attrs'], before)
        self.assertEqual([x['name'] for x in self.of(d, l)['ticked']], ['Secret 4'])        # the name is the one in my own guide
        for junk in (None, 5, {'links': 5}, {'links': [{'id': l}]}, {'links': [{'id': l, 'say': 'yes', 'type': 'books', 'item': 1, 'title': 'x'}]}): say.clear(); say.update(junk if isinstance(junk, dict) else {'links': junk}); them.sync(fid); d.api('/friendsync')


class Movies(Pair):
    def test_watched_together(self):
        a, b = self.add(self.a, 'movies', 'Long Lamp', status='Watchlist'), self.add(self.b, 'movies', 'The Long Lamp', status='Watchlist', notes='mine'); l = self.a.api('/friendsync', {'do': 'ask', 'item': a, 'friend': self.fa})['id']; self.sync(); self.b.api('/friendsync', {'do': 'answer', 'id': l, 'yes': True}); self.sync(); mine = self.of(self.b, l)['item']
        x = self.item(self.a, a); self.a.api(f'/items/{a}', {'type': 'movies', 'title': 'Long Lamp', 'attrs': {**x['attrs'], 'status': 'Completed', 'completed_date': '2020-02-02', 'rating': '5'}}, method='PATCH'); self.sync(); y = self.item(self.b, mine)['attrs']
        self.assertEqual((y['status'], y['completed_date'], y.get('rating')), ('Completed', datetime.now().date().isoformat(), None))        # not the date she typed herself
        self.assertEqual(self.of(self.b, l)['many'], 1); self.b.api('/friendsync', {'do': 'undo', 'id': l}); y = self.item(self.b, mine)['attrs']; self.assertNotEqual(y['status'], 'Completed'); self.assertFalse(y.get('completed_date')); self.sync(); self.assertEqual(self.item(self.a, a)['attrs']['status'], 'Completed'); self.assertNotEqual(self.item(self.b, mine)['attrs']['status'], 'Completed')

    def test_ask_first(self):
        a = self.add(self.a, 'movies', 'Long Lamp', status='Watchlist'); l = self.link(a, how='ask'); x = self.item(self.a, a); self.a.api(f'/items/{a}', {'type': 'movies', 'title': 'Long Lamp', 'attrs': {**x['attrs'], 'status': 'Completed'}}, method='PATCH'); self.sync(); b = self.of(self.b, l)
        self.assertEqual(len(b['ask']), 1); self.b.api('/friendsync', {'do': 'did', 'id': l, 'yes': False}); self.assertNotEqual(self.item(self.b, b['item'])['attrs']['status'], 'Completed'); self.assertEqual(self.of(self.b, l)['ask'], [])


    def test_moved_back_from_watched(self):
        a = self.add(self.a, 'movies', 'Long Lamp', status='Watchlist'); l = self.link(a); b = self.of(self.b, l)['item']; put = lambda d, i, **k: d.api(f'/items/{i}', {'type': 'movies', 'title': 'Long Lamp', 'attrs': {**self.item(d, i)['attrs'], **k}}, method='PATCH'); at = lambda: self.item(self.b, b)['attrs']
        put(self.a, a, status='Completed'); self.sync(); self.assertEqual(at()['status'], 'Completed'); put(self.a, a, status='Watchlist', completed_date=''); self.sync(); self.assertNotEqual(at()['status'], 'Completed'); self.assertFalse(at().get('completed_date')); self.assertEqual(len(self.of(self.b, l)['gone']), 1)
        self.b.api('/friendsync', {'do': 'undo', 'id': l, 'n': self.of(self.b, l)['gone'][0]['n']}); self.assertEqual((at()['status'], at()['completed_date']), ('Completed', datetime.now().date().isoformat())); put(self.b, b, status='Watchlist', completed_date='')
        put(self.a, a, status='Completed'); self.sync(); self.assertEqual(at()['status'], 'Completed'); put(self.b, b, rating='4'); put(self.a, a, status='In-Progress', completed_date=''); self.sync(); self.assertEqual(at()['status'], 'Completed')      # he rated it, so he saw it too


class Shows(Pair):
    @classmethod
    def setUpClass(cls):
        cls.tv = ThreadingHTTPServer(('127.0.0.1', 0), E.FakeTV); threading.Thread(target=cls.tv.serve_forever, daemon=True).start(); cls.env = dict(MEDIA_TV_TEST=f'http://127.0.0.1:{cls.tv.server_address[1]}', MEDIA_STEAM_PAUSE='0.01'); os.environ.update(cls.env)
    @classmethod
    def tearDownClass(cls):
        cls.tv.shutdown()
        for k in cls.env: os.environ.pop(k, None)
    def make(self, d, i, seasons='all'): d.api('/episodes/save', {'id': '7', 'seasons': seasons, 'item': i})
    def done(self, d, i): return self.item(d, i)['guide_progress']['episodes']['done']

    def test_guides_made_separately(self):
        a, b = self.add(self.a, 'shows', 'Harbour Lights', scope='Whole show'), self.add(self.b, 'shows', 'Harbour Lights (2020)', scope='One season', series_number='1'); self.make(self.a, a); self.make(self.b, b, [1]); l = self.link(a); x = self.of(self.b, l); self.assertEqual((x['item'], x['fit']), (b, 'same'))   # by TVmaze's number, not by the name
        self.a.api('/episodes/tick', {'item': a, 'id': 'tvm-101'}); self.a.api('/episodes/tick', {'item': a, 'id': 'tvm-201'}); self.sync(); self.assertEqual(self.done(self.b, b), 1); now = self.of(self.b, l); self.assertEqual((now['waits'], [t['name'] for t in now['ticked']]), (1, ['S1 E1 · Low Water']))
        self.make(self.b, b); self.sync(); self.assertEqual(self.done(self.b, b), 2); self.assertEqual(self.of(self.b, l)['waits'], 0)        # season 2 is there now, and so is the tick that waited
        self.b.api('/episodes/tick', {'item': b, 'id': 'tvm-102'}); self.sync(); self.assertEqual(self.done(self.a, a), 3); self.b.api('/episodes/tick', {'item': b, 'id': 'tvm-101', 'on': False}); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (3, 2))
        self.b.api('/friendsync', {'do': 'undo', 'id': l}); self.assertEqual(self.done(self.b, b), 1); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (3, 1))

    def test_unticking_an_episode(self):
        a, b = self.add(self.a, 'shows', 'Harbour Lights', scope='Whole show'), self.add(self.b, 'shows', 'Harbour Lights', scope='Whole show'); self.make(self.a, a); self.make(self.b, b); l = self.link(a); tick = lambda d, i, e, on=True: d.api('/episodes/tick', {'item': i, 'id': e, 'on': on})
        tick(self.a, a, 'tvm-101'); tick(self.a, a, 'tvm-102'); tick(self.b, b, 'tvm-201'); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (3, 3)); tick(self.a, a, 'tvm-101', False); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (2, 2)); self.assertEqual([x['name'] for x in self.of(self.b, l)['gone']], ['S1 E1 · Low Water'])
        tick(self.b, b, 'tvm-102', False); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (2, 1)); self.make(self.a, a, [2]); self.sync(); self.make(self.a, a); self.sync(); self.assertEqual(self.done(self.b, b), 1)      # a guide with fewer seasons unticks nothing
        self.b.api('/friendsync', {'do': 'undo', 'id': l, 'off': True}); self.assertEqual(self.done(self.b, b), 2)

    def test_the_one_who_has_nothing_yet(self):
        a = self.add(self.a, 'shows', 'Harbour Lights', scope='Whole show'); self.make(self.a, a); self.a.api('/profile', {'share_guides': False}); self.sync(); l = self.link(a, old=False); b = self.of(self.b, l); self.assertEqual((b['fit'], self.item(self.b, b['item'])['title']), ('same', 'Harbour Lights'))   # no copy allowed, so his own is made, with the same numbers
        self.a.api('/episodes/tick', {'item': a, 'id': 'tvm-101'}); self.sync(); self.assertEqual(self.done(self.b, b['item']), 1)

    def test_an_open_guide(self):
        a, b = self.add(self.a, 'shows', 'Harbour Lights'), self.add(self.b, 'shows', 'Harbour Lights'); self.make(self.a, a); self.make(self.b, b); l = self.link(a); rev = self.b.api(f'/friendsync/rev/{b}')['rev']; save = lambda *ids, r=rev: self.b.api(f'/items/{b}/guide-progress', {'storage': {'tv-7-tracker-v1': json.dumps({'done': {i: '2026-01-01T10:00:00.000Z' for i in ids}})}, 'rev': r, 'start': 0, 'progress': {'mode': 'episodes', 'episodes': {'done': len(ids), 'total': 6}}})
        save('tvm-102'); self.a.api('/episodes/tick', {'item': a, 'id': 'tvm-101'}); self.sync(); self.assertEqual((self.done(self.a, a), self.done(self.b, b)), (2, 2)); save('tvm-102', 'tvm-201'); self.assertEqual(self.done(self.b, b), 3); self.assertGreater(self.b.api(f'/friendsync/rev/{b}')['rev'], rev)


class Arriving(unittest.TestCase):
    def test_two_visits_write_at_once(self):
        """Each of the two can be calling the other, so what a friend sent can come in twice at the same moment."""
        import tempfile, peers
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); p = peers.Peers(temp.name, me=dict, snapshot=None, cover=None, guide=None, avatar=None); told, wrong = [], []; p.arrived = told.append
        def store(k):
            for n in range(150):
                try: p.store_snapshot('0123456789ab', {'library': [k, n], 'gaming': {}, 'x': 'y' * 20000})
                except Exception as error: wrong.append(error)
        all_ = [threading.Thread(target=store, args=(k,)) for k in range(4)]; [t.start() for t in all_]; [t.join() for t in all_]
        self.assertEqual(wrong, []); self.assertEqual(len(told), 600); self.assertEqual([x.name for x in (Path(temp.name) / 'friends/0123456789ab').iterdir()], ['snapshot.json'])


class Places(unittest.TestCase):
    """What counts as a tick in what a guide keeps, and what doesn't."""
    def marks(self, **kept): return {json.loads(k)[1:][0] + ':' + str(json.loads(k)[-1]): v for k, v in G.Marks(guide()).of({KEY: json.dumps(kept)}).items()}
    def test_what_counts(self):
        when = '2026-12-01T10:00:00.000Z'
        self.assertEqual(self.marks(v=1, game='pair', ticks={'pair-m1-secret': when, 'pair-m2-secret': False, 'pair-m3-secret': 0, 'nothing': True}, open={'pair-m1-secret': True}, reveal={'pair-m2-secret': True}, last={'id': 'pair-m1-secret', 'mission': 3}, settings={'pair-m1-secret': 1}, notify=True, save={'read': when, 'off': {'pair-m1-secret': 1}}), {'ticks:pair-m1-secret': when})
        self.assertEqual(self.marks(ticks={'pair-m1-secret': {'at': when}}, log=['pair-m2-secret', 'other'], levels={'Fifth gear': 2, 'unknown': 4}), {'ticks:at': when, "log:['+', 'pair-m2-secret']": True, 'levels:Fifth gear': 2})
        self.assertEqual(self.marks(ticks={'pair-m1-secret': 1}, earned={'pair-ach-0001': when}), {'ticks:pair-m1-secret': 1}); self.assertEqual(self.marks(earned={'pair-ach-0001': when}), {'earned:pair-ach-0001': when})      # the guide works that out by itself, unless it's all it has
    def test_putting_and_dropping(self):
        kept = {KEY: json.dumps({'ticks': {}, 'grades': {'m1': {'c': 0}}, 'log': []})}; put = lambda place, v, **k: G.Marks.put(kept, [KEY, *place], v, **k); see = lambda r: json.loads(r[0][KEY])
        self.assertEqual(see(put(['ticks', 'a'], True))['ticks'], {'a': True}); self.assertEqual(see(put(['grades', 'm1', 'c'], 2))['grades'], {'m1': {'c': 2}}); self.assertEqual(see(put(['log', ['+', 'a']], True))['log'], ['a']); self.assertFalse(put(['later', 'a'], True)[1]); self.assertEqual(see(put(['later', 'a'], True, new=True))['later'], {'a': True}); self.assertFalse(put(['ticks', 'a', 'b'], True)[1] and put(['log', 'a'], True)[1])
        one = put(['ticks', 'a', 'at'], '2026-12-01T10:00:00Z')[0]; self.assertEqual(json.loads(G.Marks.drop(one, [KEY, 'ticks', 'a', 'at'])[KEY])['ticks'], {}); self.assertFalse(G.Marks.put({}, [KEY, 'ticks', 'a'], True, True)[1])     # never opened: it waits


if __name__ == '__main__': unittest.main(verbosity=1)
