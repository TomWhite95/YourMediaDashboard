#!/usr/bin/env python3
"""Deal me a guide: every deck and pack that comes with it, the dealing, and the way from a name to a finished guide. Run: python tests/test_packs.py"""
import json, re, sys, unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import lookup, noai, packs, test_dashboard as T
from test_dares import DaresTest, InTheDashboard  # noqa: the checks on GitHub run this file, and the dares along with it

VOICES = ('creators-vision', 'neutral', 'epic')
ODD = re.compile(r"[{}]|\b(?:the the|a a|a the|an the|your the|your your|the your|the a)\b", re.I)
raw = lambda p: {**p, 'goals': p['goal'], 'dares': p['dare']}
claw = lambda: packs.facts_of(raw(packs.find('Captain Claw')))


class FilesTest(unittest.TestCase):
    def test_every_line_in_the_decks_is_a_dare(self):
        for text in packs.files('decks-*.txt'):
            for line in text.splitlines():
                if line.strip() and line[0] not in '#=': self.assertTrue(packs.dare(line, 'x'), line)
        for name, deck in packs.decks().items():
            ids = [d['id'] for d in deck['dares']]; self.assertEqual(len(ids), len(set(ids)), name)
            if name not in packs.HOUSE: self.assertGreaterEqual(len(ids), 15, name); self.assertTrue(deck['words'], name)
            for d in deck['dares']:
                for slot in packs.SLOT.findall(d['title'] + d['desc'] + d['hard']): self.assertIn(slot, packs.SPARE, d)

    def test_every_pack_reads_well(self):
        known = {'title', 'also', 'on', 'year', 'kind', 'part', 'hero', 'hard', 'levels', 'bosses', 'collect', 'weapons', 'powers', 'enemies', 'friends', 'places', 'goal', 'dare', 'by'}
        every = {id(p): p for p in packs.shelf().values()}.values(); self.assertGreater(len(every), 200)
        for p in every:
            with self.subTest(p['title']):
                self.assertFalse(set(p) - known); f = packs.facts_of(raw(p))
                kinds = [k.strip() for k in p['kind'].split('|')]; self.assertEqual(f['kinds'], kinds[:4]); self.assertEqual(len(f['dares']), len(p['dare']))
                for b, text in zip(f['bosses'], p.get('bosses', '').split('|')): self.assertEqual(bool(b['at']), '@' in text, text)
                for voice in VOICES:
                    rows = packs.spine(f, voice); self.assertLessEqual(sum(r['win'] for r in rows), 1)
                    for r in rows: self.assertNotRegex(f'{r["title"]} | {r["desc"]}', ODD)
                used = []
                for hand in range(4):
                    cards, taken = packs.deal(f, 'creators-vision', 9, used, hand); used += taken
                    for c in cards: self.assertNotRegex(f'{c["title"]} | {c["desc"]} | {c["hard"]}', ODD)

    def test_a_pack_survives_being_saved_and_opened(self):
        for title in ('Claw', 'Skyrim', 'Tetris'):
            f = packs.facts_of(raw(packs.find(title))); again = packs.facts_of(raw(next(packs.blocks(packs.as_pack(f))))); self.assertEqual(f, again)

    def test_finding(self):
        self.assertEqual(packs.find('CLAW (1997)')['title'], 'Claw'); self.assertEqual(packs.find('Pokémon Red')['title'], packs.find('pokemon red')['title'])
        self.assertEqual(packs.find('Dark Souls: Remastered')['title'], 'Dark Souls'); self.assertIsNone(packs.find('Dark Souls II')); self.assertIsNone(packs.find('')); self.assertIsNone(packs.find('Clawed'))


class DealingTest(unittest.TestCase):
    def test_no_dare_comes_up_twice(self):
        used, seen = [], []
        while True:
            cards, taken = packs.deal(claw(), 'creators-vision', 8, used, 1)
            if not cards: break
            used += taken; seen += [c['dare'] for c in cards]
        self.assertEqual(len(seen), len(set(seen))); self.assertGreater(len(seen), 60)

    def test_online_ones_only_when_asked_for(self):
        f = packs.facts_of({'title': 'x', 'kinds': ['online']})
        self.assertFalse(any(c['kind'] == 'online' for c in packs.deal(f, 'curated', 20)[0])); self.assertTrue(any(c['kind'] == 'online' for c in packs.deal(f, 'curated', 20, online=True)[0]))

    def test_nobody_explores_a_football_match(self):
        world = {d['id'] for d in packs.decks()['world']['dares']}
        self.assertFalse(world & {c['dare'] for n in range(9) for c in packs.deal(packs.facts_of({'title': 'x', 'kinds': ['sports']}), 'curated', 20, seed=n)[0]})

    def test_works_with_nothing_known(self):
        cards, _ = packs.deal(packs.facts_of({}), 'curated', 9); self.assertEqual(len(cards), 9)
        for c in cards: self.assertNotIn('{', c['title'] + c['desc'])

    def test_claw(self):
        rows = packs.spine(claw(), 'creators-vision'); names = [r['title'] for r in rows]
        self.assertEqual(rows[0]['title'], 'Jailbreak'); self.assertIn('The Battlements', names); self.assertTrue(rows[-1]['win']); self.assertIn('Omar', rows[-1]['desc'])
        self.assertFalse(any(packs.dull({**r, 'on': True}) for r in rows))

    def test_sealed(self):
        rows, taken = packs.sealed(claw(), 'creators-vision', 5, [], 3); self.assertEqual(len(rows), 5)
        self.assertEqual([r['sealed'] for r in rows], sorted(r['sealed'] for r in rows)); self.assertTrue(all(r['spare']['title'] != r['title'] for r in rows)); self.assertTrue(all(1 <= r['sealed'] <= 95 for r in rows))
        kept = noai.clean(rows)[0]; self.assertEqual((kept['sealed'], kept['spare']), (rows[0]['sealed'], rows[0]['spare']))

    def test_the_fun_meter(self):
        dull = noai.clean([{**noai.row(f'Complete level {n}', '', 'story'), 'on': True} for n in range(1, 13)]); low = packs.check(dull)
        good = noai.clean(packs.spine(claw(), 'neutral') + [{**packs.plain_row(c['title'], c['desc'], c['kind']), 'dare': c['dare']} for c in packs.deal(claw(), 'curated', 16)[0]]); high = packs.check(good)
        self.assertLess(low['score'], 35); self.assertEqual(low['dull'], 12); self.assertGreater(high['score'], 80)
        fixed = packs.spice(dull); self.assertEqual(len(fixed), 5); self.assertEqual(sum(len(r['parts']) or 1 for r in fixed), 12); self.assertTrue(fixed[-1]['win']); self.assertGreater(packs.check(fixed)['score'], low['score'])

    def test_no_pop_up_is_used_twice_too_soon(self):
        rows = noai.clean(packs.spine(claw(), 'creators-vision') + [{**packs.plain_row(c['title'], c['desc'], c['kind']), 'dare': c['dare'], 'about': c['about']} for c in packs.deal(claw(), 'curated', 14)[0]])
        made = noai.page('Claw', rows, 'completionist', 'creators-vision'); data = json.loads(re.search(r'id="guide-data"[^>]*>(.*?)</script>', made['html'], re.S)[1]); said = [a['toast'] for a in data['achievements']]
        self.assertEqual(len(said), len(set(said))); self.assertFalse([t for t in said if '{' in t]); self.assertEqual(sum(a['points'] for a in data['achievements']), 1000)
        again = noai.page('Claw', rows, 'completionist', 'creators-vision'); self.assertEqual(made['html'], again['html'])


class ReadingTest(unittest.TestCase):
    def titles(self, text): return [(r['title'], r['desc']) for r in noai.read_walkthrough(text)]

    def test_a_name_under_its_number(self):
        self.assertEqual([t for t, _ in self.titles('LEVEL 1\nLa Roca\nRun right.\nLEVEL 2\nThe Battlements\nClimb up.\n')], ['La Roca', 'The Battlements'])
        self.assertEqual([t for t, _ in self.titles('Level 1\nRun right and jump the pit.\nLevel 2\nClimb up.\n')], ['Level 1', 'Level 2'])

    def test_a_boss_with_more_after_its_name(self):
        self.assertIn(('Le Rauxe', 'Defeat Le Rauxe'), self.titles('Level 2: The Battlements\nBoss: Le Rauxe. Hit him three times.\n'))
        self.assertIn(('Dr. Shemp', 'Defeat Dr. Shemp'), self.titles('Level 2: Peaks\nBoss: Dr. Shemp - stay behind him.\n'))
        self.assertFalse([t for t, d in self.titles('Level 2: Peaks\nBoss: hit him three times, then run.\n') if d.startswith('Defeat')])

    def test_two_pages_together(self):
        form, said = noai.merge_names({'title': 'Claw'}, 'Level 1: La Roca\nRun.\nLevel 2: The Battlements\nClimb.\nBoss: Le Rauxe\n'); self.assertEqual((said['levels'], said['bosses']), (2, 1)); self.assertTrue(form['bosses'].startswith('Le Rauxe @2'))
        again, said = noai.merge_names(form, 'Level 1: La Roca\nRun.\nBoss: Le Rauxe\nBoss: Omar\n'); self.assertEqual(again['levels'], form['levels']); self.assertIn('Omar', again['bosses']); self.assertEqual(said['same'], 2)

    def test_wikipedia(self):
        article = 'Lantern Cove is a 1999 platform game. Players control Captain Wick, a cat, through 14 levels. He has a sword and a pistol. There are nine gems. He defeats the warden, Old Pell, and fights his archenemy, Captain Redtail.\n== Reception ==\nIt battles Metacritic.'
        page = {'title': 'Lantern Cove (video game)', 'description': '1999 video game', 'pageprops': {'wikibase_item': 'Q1'}}
        with mock.patch.object(lookup, 'pages', return_value=[page]), mock.patch.object(lookup, 'details', return_value={'attrs': {'genre': 'Platform game'}}), mock.patch.object(lookup, 'get', return_value={'query': {'pages': [{'extract': article}]}}):
            found = packs.from_wikipedia('Lantern Cove'); self.assertIsNone(packs.from_wikipedia('Lantern Hill Racing Championship'))
        self.assertEqual(found['count'], 14); self.assertEqual(found['form']['kinds'], ['platformer']); self.assertEqual(found['form']['hero'], 'Captain Wick'); self.assertIn('gems x9', found['form']['collect'].replace('gem/', ''))
        self.assertEqual(set(found['form']['bosses'].split('\n')), {'Old Pell', 'Captain Redtail'})


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.d = T.Dashboard('Moss')
    @classmethod
    def tearDownClass(cls): cls.d.close()

    def test_from_a_name_to_a_guide(self):
        d = self.d; info = d.api('/build'); self.assertIn('Claw', info['packs']); self.assertNotIn('any', [g['id'] for g in info['genres']])
        found = d.api('/build/facts', {'game': 'claw'}); self.assertEqual(found['found'], 'pack'); facts = found['form']
        dealt = d.api('/build/deal', {'what': 'start', 'game': 'Claw', 'facts': facts, 'seed': 7, 'n': 9, 'type': 'curated', 'voice': 'creators-vision'}); self.assertEqual(len(dealt['cards']), 9); self.assertTrue(all(r['id'] for r in dealt['rows']))
        rows = dealt['rows'] + [{**packs.plain_row(c['title'], c['desc'], c['kind'], mine=True), 'dare': c['dare'], 'about': c['about']} for c in dealt['cards']]
        sealed = d.api('/build/deal', {'what': 'sealed', 'game': 'Claw', 'facts': facts, 'seed': 7, 'n': 5, 'used': dealt['used']})['rows']; self.assertEqual(len(sealed), 5)
        made = d.api('/build/make', {'game': 'Claw', 'rows': rows + sealed, 'type': 'curated', 'voice': 'creators-vision'}); self.assertEqual(made['total'], 1000); self.assertIn('"sealed"', made['html'])
        opened = noai.reopen(made['html'].encode()); self.assertEqual(sum(bool(r.get('sealed')) for r in opened['rows']), 5)

    def test_a_pack_file(self):
        text = self.d.api('/build/pack', {'game': 'Claw', 'facts': packs.as_form(claw())}); self.assertEqual(text['file'], 'claw-pack.txt')
        self.assertEqual(self.d.api('/build/facts', {'pack': text['text']})['form']['levels'].count('\n'), 13)
        self.assertEqual(self.d.fails('/build/facts', {'pack': 'hello'})[0], 400); self.assertEqual(self.d.fails('/build/facts', {'game': ''})[0], 400)

    def test_nothing_in_a_pack_can_run(self):
        nasty = '<script>alert(1)</script>'; form = self.d.api('/build/facts', {'pack': f'== {nasty}\nkind: platformer\nlevels: {nasty} | Two\ndare: c2 {nasty} :: {nasty}\n'})['form']
        dealt = self.d.api('/build/deal', {'what': 'start', 'game': 'x', 'facts': form, 'seed': 1}); made = self.d.api('/build/make', {'game': 'x', 'rows': dealt['rows'], 'type': 'curated', 'voice': 'neutral'})
        self.assertNotIn(nasty, made['html'])


if __name__ == '__main__': unittest.main()
