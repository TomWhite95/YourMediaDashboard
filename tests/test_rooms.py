#!/usr/bin/env python3
"""Clubs, contests and personal challenges: the counting by itself, then three linked dashboards. Run: python tests/test_rooms.py"""
import json, sys, time, unittest
from datetime import date, timedelta
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import rooms, test_dashboard as T, test_own as O


def room(**more):
    base = {'mode': 'contest', 'name': 'X', 'types': ['books'], 'kind': 'finished', 'goal': 'most', 'every': '', 'start': '2026-01-01', 'end': '2026-12-31'}
    return {**rooms.rules({**base, **more}), 'id': 'a' * 16, 'you': 'a' * 12, 'pic': '', 'rounds': []}


def player(n, rows, state='in'): return {'pid': f'{n:012x}', 'name': f'P{n}', 'state': state, 'face': '', 'data': rooms.clean_data({'rows': rows}) if state == 'in' else None}
def done(title, when, kind='books', **more): return {'type': kind, 'title': title, 'status_like': 'Completed', 'completed_date': when, 'length': '', 'rating': '', **more}


class Counting(unittest.TestCase):
    def test_dates_that_are_only_a_month_or_a_year(self):
        year, may = {'start': '2026-01-01', 'end': '2026-12-31'}, {'start': '2026-05-01', 'end': '2026-05-31'}
        self.assertTrue(rooms.inside('2026', year)); self.assertFalse(rooms.inside('2026', may)); self.assertTrue(rooms.inside('2026-05', may)); self.assertFalse(rooms.inside('2025', year))
        for bad in ('', None, '2026-13', '2026-02-30', 'soon'): self.assertFalse(rooms.inside(bad, {'start': '', 'end': ''}), bad)

    def test_rounds(self):
        r = room(every='month', start='2026-10-15', end=''); self.assertEqual([(w['key'], w['start'], w['end']) for w in rooms.windows(r, '2026-12-03')], [('2026-12', '2026-12-01', '2026-12-31'), ('2026-11', '2026-11-01', '2026-11-30'), ('2026-10', '2026-10-15', '2026-10-31')])
        self.assertEqual(rooms.following(r, '2026-12-03'), '2027-01'); self.assertEqual(rooms.following(room(every='month', start='2026-10-15', end='2026-12-20'), '2026-12-03'), '')
        w = room(every='week', start='2026-12-21', end=''); self.assertEqual([x['key'] for x in rooms.windows(w, '2026-12-31')], ['2026-W53', '2026-W52']); self.assertEqual(rooms.following(w, '2026-12-31'), '2027-W01')
        self.assertEqual(len(rooms.windows(room(every='week', start='2000-01-01', end=''), '2026-12-31')), rooms.MOST_WINDOWS)
        self.assertEqual(rooms.windows(room(every='month', start='2027-03-05', end=''), '2026-12-03')[0]['start'], '2027-03-05')  # not started yet

    def test_what_counts(self):
        shelf = [done('A', '2026-03-01', length='300', rating='4'), done('B', '2026-02', length='1,200'), done('Old', '2025-12-31'), done('No date', ''), {**done('Half', '2026-03-01'), 'status_like': 'In-Progress'}, done('Film', '2026-03-01', 'movies', length='2.5'), done('Ludo', '2026-03-01', 'own-abcd', length='7')]
        got = lambda **m: [(r[2], r[1]) for r in rooms.counts(room(**m), 'own-abcd', {}, shelf)]
        self.assertEqual(got(), [('A', 1000), ('B', 1000)]); self.assertEqual(got(kind='hours'), [('A', 300000), ('B', 1200000)]); self.assertEqual(got(kind='rated'), [('A', 1000)])
        self.assertEqual(got(types=['movies'], kind='longest'), [('Film', 2500)]); self.assertEqual(got(types=['own'], own={'name': 'Board games'}, kind='hours'), [('Ludo', 7000)])
        gaming = {'achievements': [{'date': '2026-03-01T10:00:00', 'points': 20}, {'date': '2026-03-01T11:00:00', 'points': 2.5}, {'date': '2025-01-01T11:00:00', 'points': 50}, {'date': None, 'points': 5}]}
        self.assertEqual(rooms.counts(room(types=['games'], kind='score'), '', gaming, shelf), [['2026-03-01', 22500, '', 'games']]); self.assertEqual(rooms.counts(room(types=['games'], kind='unlocks'), '', gaming, shelf)[0][1], 2000)

    def test_who_wins(self):
        a, b, c = player(1, [['2026-03-01', 1000, 'x', 'books'], ['2026-06-01', 1000, 'y', 'books']]), player(2, [['2026-02-01', 1000, 'x', 'books'], ['2026-04-01', 1000, 'z', 'books']]), player(3, [])
        places = lambda r: [(p['name'], p['place'], p['title']) for p in r]
        w = {'start': '2026-01-01', 'end': '2026-12-31'}
        self.assertEqual(places(rooms.board({**room(titles=['King'], last='Spoon'), 'players': [a, b, c]}, w)), [('P1', 1, 'King'), ('P2', 1, 'King'), ('P3', 3, 'Spoon')])
        race = {**room(goal='first', target=2, titles=['King'], last='Spoon'), 'players': [a, b, c]}
        self.assertEqual(places(rooms.board(race, w)), [('P2', 1, 'King'), ('P1', 2, ''), ('P3', 3, 'Spoon')]); self.assertEqual(rooms.view(race, '2026-07-01')['now']['won'], ['000000000002'])
        self.assertEqual(rooms.view({**room(goal='first', target=2), 'players': [a, b, c]}, '2026-04-01')['now']['won'], [])  # somebody else can still get there today
        big = {**room(types=['games'], kind='longest', last='Spoon'), 'players': [player(1, [['2026-03-01', 9000, 'x', 'games'], ['2026-03-02', 9000, 'y', 'games']]), player(2, [['2026-03-01', 12000, 'z', 'games']])]}
        self.assertEqual([(p['name'], p['score']) for p in rooms.board(big, w)], [('P2', 12000), ('P1', 9000)])
        alone = {**room(last='Spoon'), 'players': [player(1, [])]}; self.assertEqual(places(rooms.board(alone, w)), [('P1', 1, '')])

    def test_rounds_won(self):
        v = rooms.view({**room(every='month', start='2026-10-01', end='', types=['movies']), 'players': [player(1, [['2026-10-02', 1000, 'x', 'movies'], ['2026-12-02', 1000, 'x', 'movies']]), player(2, [['2026-11-02', 1000, 'x', 'movies'], ['2026-10', 1000, 'x', 'movies'], ['2026-10-09', 1000, 'q', 'movies']])]}, '2026-12-05')
        self.assertEqual(v['wins'], {'000000000002': 2}); self.assertEqual([(w['key'], w['won']) for w in v['past']], [('2026-11', ['000000000002']), ('2026-10', ['000000000002'])]); self.assertFalse(v['now']['over']); self.assertNotIn('data', v['players'][0])

    def test_on_target(self):
        r = room(mode='solo', target=10); w = {'start': '2026-01-01', 'end': '2026-12-31'}
        self.assertEqual(rooms.pace(r, w, 5000, '2026-07-02')['ahead'], 5000 - 10000 * 182 // 365); self.assertLess(rooms.pace(r, w, 1000, '2026-07-02')['ahead'], -3000)
        self.assertEqual({k: rooms.pace(r, w, 9000, '2026-12-31')[k] for k in ('left', 'days', 'each')}, {'left': 1000, 'days': 1, 'each': 1.0}); self.assertTrue(rooms.pace(r, w, 12000, '2026-07-02')['done'])
        self.assertEqual(rooms.pace(r, w, 0, '2027-02-01')['days'], 0); self.assertIsNone(rooms.pace(r, {'start': '2026-01-01', 'end': ''}, 0, '2026-07-02')['days'])

    def test_rules(self):
        for bad, why in (({'name': ' '}, 'name'), ({'types': []}, 'library'), ({'types': ['books'], 'kind': 'score'}, 'just Games'), ({'types': ['books', 'movies'], 'kind': 'hours'}, 'pages'), ({'goal': 'first', 'target': 0}, 'number'), ({'mode': 'solo'}, 'number'), ({'start': '2026-05-01', 'end': '2026-04-01'}, 'before'), ({'every': 'month', 'start': ''}, 'starts'), ({'mode': 'war'}, 'kind')):
            with self.assertRaisesRegex(ValueError, why): room(**bad)

    def test_nothing_from_outside_is_trusted(self):
        good = {**room(titles=['<b>x</b>\u0000' * 20]), 'you': '1' * 12, 'players': [{'pid': '1' * 12, 'name': 'A\u202e', 'state': 'in', 'face': 'data:text/html,x', 'data': {'rows': [['2026-01-01', 1000, 'x', 'evil'], ['no', 1, 'x', 'books'], [1], None, ['2026-01-01', -5, {'a': 1}, 'books']], 'rounds': {'../x': {}, '2026-01': {'state': 'hacked', 'stars': 99, 'text': 'x' * 9000}}}}, {'pid': 'nope'}, 7], 'rounds': [{'key': '2026-01', 'by': 'zz', 'pick': {'title': 'T', 'type': 'evil'}}, {'key': '../'}]}
        out = rooms.clean(good); p = out['players'][0]; self.assertEqual((len(out['players']), p['face'], p['name']), (1, '', 'A')); self.assertEqual(p['data']['rows'], [['2026-01-01', 1000, 'x', 'games'], ['2026-01-01', 0, '', 'books']])
        self.assertEqual({k: (len(v['text']), v['stars'], v['state']) for k, v in p['data']['rounds'].items()}, {'2026-01': (2000, 0, 'none')}); self.assertEqual(out['rounds'], [{'key': '2026-01', 'by': '', 'pick': {'title': 'T', 'type': 'books', 'creator': '', 'year': '', 'note': '', 'at': 0}}]); self.assertLessEqual(len(out['titles'][0]), 40)
        for bad in (None, 7, {}, {**good, 'id': 'x'}, {**good, 'mode': 'x'}, {**good, 'types': 'books'}, {**good, 'you': None}, {**good, 'players': None, 'types': [[]]}): self.assertIsNone(rooms.clean(bad))
        json.dumps(rooms.view(out, '2026-05-05'))


class Linked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.c = T.Dashboard('Ada'), T.Dashboard('Bo'), T.Dashboard('Cy'); cls.a.api('/friends/address', {'url': f'http://127.0.0.1:{cls.a.peer}/', 'open_port': False})
        for d in (cls.b, cls.c): d.api('/friends/accept', {'code': cls.a.api('/friends/invite', {'name': 'x'})['code']})
        cls.sync(); cls.ids = {f['name']: f['id'] for f in cls.a.api('/challenges')['friends']}; cls.today = date.today().isoformat(); cls.month = cls.today[:7] + '-01'
    @classmethod
    def tearDownClass(cls):
        for d in (cls.a, cls.b, cls.c): d.close()
    @classmethod
    def sync(cls):
        for _ in range(2):
            for d in (cls.b, cls.c): fid = d.api('/friends/manage')['friends'][0]['id']; d.api(f'/friends/{fid}/sync', {})

    def one(self, d, name): return next(r for r in d.api('/challenges')['rooms'] if r['name'] == name)
    def scores(self, d, name): return {p['name']: p['score'] for p in self.one(d, name)['now']['board']}

    def test_1_just_me(self):
        self.assertTrue(all(f['ready'] for f in self.a.api('/challenges')['friends'])); a = self.a
        for t in ('One', 'Two'): a.add(t, type='books', status='Completed', completed_date=self.today)
        a.add('Hush', type='books', status='Completed', completed_date=self.today, private='yes')
        cid = a.api('/challenges', {'do': 'save', 'mode': 'solo', 'name': 'Ten', 'types': ['books'], 'kind': 'finished', 'target': 10, 'start': self.today[:4] + '-01-01', 'end': self.today[:4] + '-12-31'})['id']
        r = self.one(a, 'Ten'); self.assertEqual((r['now']['board'][0]['score'], r['pace']['left'], r['players'][0]['name']), (2000, 8000, 'Ada')); self.sync()
        self.assertEqual(self.b.api('/challenges')['rooms'], [])  # nobody else hears about it
        a.api('/challenges', {'do': 'home', 'id': cid, 'on': False}); self.assertFalse(self.one(a, 'Ten')['home']); a.api('/challenges', {'do': 'delete', 'id': cid})

    def test_2_contest(self):
        a, b, c = self.a, self.b, self.c; ids = list(self.ids.values())
        self.assertIn('at least one friend', a.fails('/challenges', {'do': 'save', 'mode': 'contest', 'name': 'S', 'types': ['movies'], 'start': self.month, 'every': 'month', 'members': ['zz']})[1])
        cid = a.api('/challenges', {'do': 'save', 'mode': 'contest', 'name': 'Sofa', 'types': ['movies'], 'kind': 'finished', 'every': 'month', 'start': self.month, 'members': ids, 'titles': ['Lord'], 'last': 'Spoon'})['id']
        b.add('Paper Comets', type='movies', status='Completed', completed_date=self.today); b.add('Secret', type='movies', status='Completed', completed_date=self.today, private='yes'); b.add('A Book', type='books', status='Completed', completed_date=self.today)
        self.sync(); asked = self.one(b, 'Sofa'); self.assertEqual((asked['answer'], [p for p in asked['now']['board']], asked['feed']), ('', [], []))
        b.api('/challenges', {'do': 'answer', 'id': cid, 'yes': True}); self.assertEqual(self.scores(b, 'Sofa'), {'Bo': 1000}); self.sync()
        self.assertEqual(self.scores(a, 'Sofa'), {'Bo': 1000, 'Ada': 0}); self.assertEqual(self.scores(b, 'Sofa'), {'Bo': 1000, 'Ada': 0}); board = self.one(a, 'Sofa')['now']['board']; self.assertEqual([(p['name'], p['title']) for p in board], [('Bo', 'Lord'), ('Ada', 'Spoon')])
        self.assertNotIn('Secret', json.dumps(a.api('/challenges'))); self.assertNotIn('A Book', json.dumps(a.api('/challenges')))
        c.api('/challenges', {'do': 'answer', 'id': cid, 'yes': False}); self.sync(); self.assertEqual({p['name']: p['state'] for p in self.one(a, 'Sofa')['players']}, {'Ada': 'in', 'Bo': 'in', 'Cy': 'no'})
        # the rules change: Bo's scores stop until he says yes again, and nothing from the other library leaves before that
        body = {'do': 'save', 'id': cid, 'mode': 'contest', 'name': 'Sofa', 'types': ['books'], 'kind': 'finished', 'every': 'month', 'start': self.month, 'members': ids}
        a.api('/challenges', body); self.sync(); r = self.one(b, 'Sofa'); self.assertEqual((r['answer'], r['changed']), ('', True)); self.assertNotIn('A Book', json.dumps(a.api('/challenges'))); self.assertEqual({p['name']: p['state'] for p in self.one(a, 'Sofa')['players']}['Bo'], 'asked')
        b.api('/challenges', {'do': 'answer', 'id': cid, 'yes': True}); self.sync(); self.assertIn('A Book', json.dumps(a.api('/challenges')))
        self.assertIn('Only whoever', b.fails('/challenges', {'do': 'delete', 'id': cid})[1]); a.api('/challenges', {'do': 'delete', 'id': cid}); self.sync(); self.assertEqual(b.api('/challenges')['rooms'], [])

    def test_3_a_library_of_your_own(self):
        a, b = self.a, self.b
        for d, name in ((a, 'Board games'), (b, 'Tabletop')): d.api('/own/build', {'confirm': 'CONFIRM', 'library': O.board(name=name, unit='plays')})
        mine, theirs = ((d.api('/profile')['own'][0]['id']) for d in (a, b)); b.add('Ludo', type=theirs, status='Completed', completed_date=self.today, length='7')
        cid = a.api('/challenges', {'do': 'save', 'mode': 'contest', 'name': 'Dice', 'types': [mine], 'kind': 'hours', 'goal': 'most', 'start': self.month, 'members': [self.ids['Bo']]})['id']; self.sync(); r = self.one(b, 'Dice'); self.assertEqual((r['types'], r['own']['name'], r['unit']), (['own'], 'Board games', 'plays'))
        self.assertIn('Choose which', b.fails('/challenges', {'do': 'answer', 'id': cid, 'yes': True})[1]); b.api('/challenges', {'do': 'answer', 'id': cid, 'yes': True, 'lib': theirs}); self.sync(); self.assertEqual(self.scores(a, 'Dice'), {'Bo': 7000, 'Ada': 0})
        self.assertNotIn('Tabletop', json.dumps(a.api('/challenges'))); a.api('/challenges', {'do': 'delete', 'id': cid})

    def test_4_club(self):
        a, b, c = self.a, self.b, self.c; cid = a.api('/challenges', {'do': 'save', 'mode': 'club', 'name': 'Slow Readers', 'types': ['books'], 'every': 'month', 'start': self.month, 'members': list(self.ids.values()), 'hide': 'me'})['id']
        r = self.one(a, 'Slow Readers'); now, after = r['now'], next(x['key'] for x in r['rounds'] if x['when'] == 'next'); you = r['you']; self.assertEqual(next(x['by'] for x in r['rounds'] if x['key'] == now), you)
        self.sync()
        for d in (b, c): d.api('/challenges', {'do': 'answer', 'id': cid, 'yes': True})
        self.sync(); r = self.one(a, 'Slow Readers'); turn = {x['key']: next((p['name'] for p in r['players'] if p['pid'] == x['by']), '') for x in r['rounds']}; self.assertEqual(turn[now], 'Ada'); nxt = turn[after]
        a.api('/challenges', {'do': 'pick', 'id': cid, 'key': now, 'pick': {'title': 'The Long Tide', 'creator': 'E. Moor', 'note': 'It’s short'}}); self.sync(); self.assertEqual(next(x['pick']['title'] for x in self.one(c, 'Slow Readers')['rounds'] if x['key'] == now), 'The Long Tide')
        # only the one whose turn it is may pick
        who = {'Bo': b, 'Cy': c, 'Ada': a}
        self.assertIn('your turn', next(d for n, d in who.items() if n not in (nxt, 'Ada')).fails('/challenges', {'do': 'pick', 'id': cid, 'key': after, 'pick': {'title': 'Mine'}})[1]); self.assertIn('your turn', b.fails('/challenges', {'do': 'pick', 'id': cid, 'key': now, 'pick': {'title': 'Mine'}})[1])
        # what somebody thought stays hidden until you've finished it too
        b.api('/challenges', {'do': 'write', 'id': cid, 'key': now, 'done': True, 'stars': 4.5, 'text': 'The gull did it.\nReally.'}); self.sync(); mark = lambda d, name: next(p for p in self.one(d, 'Slow Readers')['players'] if p['name'] == name)['data']['rounds'][now]
        self.assertEqual({k: mark(a, 'Bo')[k] for k in ('state', 'stars', 'text')}, {'state': 'done', 'stars': 0, 'text': ''}); self.assertEqual(mark(b, 'Bo')['text'], 'The gull did it.\nReally.'); self.assertNotIn('gull', json.dumps(c.api('/challenges')))
        c.add('The Long Tide', type='books', status='Completed', completed_date=self.today, rating='3'); self.sync(); self.assertEqual((mark(c, 'Bo')['text'][:8], mark(c, 'Cy')['stars'], mark(a, 'Cy')['state']), ('The gull', 3, 'done')); self.assertNotIn('gull', json.dumps(a.api('/challenges')))
        a.api('/challenges', {'do': 'write', 'id': cid, 'key': now, 'done': True, 'stars': 0, 'text': ''}); self.assertIn('gull', json.dumps(a.api('/challenges'))); self.assertEqual(next(x for x in self.one(a, 'Slow Readers')['rounds'] if x['key'] == now)['stars'], 3.8)
        # the host passes over somebody who isn't picking, or picks for them
        if nxt != 'Ada': a.api('/challenges', {'do': 'skip', 'id': cid, 'key': after}); r = self.one(a, 'Slow Readers'); other = next(p['name'] for p in r['players'] if p['pid'] == next(x['by'] for x in r['rounds'] if x['key'] == after)); self.assertNotEqual(other, nxt); nxt = other
        self.sync(); (who[nxt]).api('/challenges', {'do': 'pick', 'id': cid, 'key': after, 'pick': {'title': 'Salt Road'}}); self.sync(); self.assertEqual(next(x['pick']['title'] for x in self.one(a, 'Slow Readers')['rounds'] if x['key'] == after), 'Salt Road')
        a.api('/challenges', {'do': 'pick', 'id': cid, 'key': after, 'pick': {'title': 'Host Wins'}}); self.sync(); self.assertEqual(next(x['pick']['title'] for x in self.one(b, 'Slow Readers')['rounds'] if x['key'] == after), 'Host Wins')
        b.api('/challenges', {'do': 'answer', 'id': cid, 'yes': False}); self.sync(); self.assertNotIn('gull', json.dumps(a.api('/challenges'))); a.api('/challenges', {'do': 'delete', 'id': cid})

    def test_5_turns_go_round(self):
        seats = [f'{n:012x}' for n in (1, 2, 3)]; r = {**room(mode='club', every='month', start='2026-01-01', end=''), 'pid': seats[0], 'members': {}, 'rounds': {}}; box = {}
        def turn(today, here):
            host = rooms.Rooms(lambda k: box.get(k), lambda k, v: box.update({k: v}), None, None, None, None, today=lambda: today); host.settle('a' * 16, r, [(None if p == seats[0] else p, p, p, 'in', {'picks': {}}) for p in here]); return r['rounds'][today[:7]]['by']
        self.assertEqual([seats.index(turn(f'2026-{m:02d}-01', seats[:2])) for m in (1, 2, 3)], [0, 1, 0]); got = [seats.index(turn(f'2026-{m:02d}-01', seats)) for m in (4, 5, 6, 7, 8)]
        self.assertEqual(got[0], 1); self.assertEqual(sorted(got[1:4]), [0, 1, 2]); self.assertNotIn(2, got[2:4] if got[1] == 2 else [])  # someone new comes first once, not every time

    def test_6_without_friends(self):
        d = T.Dashboard('Solo', features={'achievements': True, 'friends': False})
        try:
            self.assertEqual((d.api('/challenges')['friends_on'], d.api('/challenges')['friends']), (False, [])); d.api('/challenges', {'do': 'save', 'mode': 'solo', 'name': 'Mine', 'types': ['games', 'movies'], 'target': 3, 'start': '', 'end': ''}); self.assertEqual(self.one(d, 'Mine')['pace']['left'], 3000)
        finally: d.close()


if __name__ == '__main__': unittest.main(verbosity=2)
