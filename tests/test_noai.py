#!/usr/bin/env python3
"""Build without AI: the rules, the arithmetic, and the whole way from a list to a guide that ticks itself. Run: python tests/test_noai.py"""
import base64, json, os, random, re, sys, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import noai, test_dashboard as T, test_steam as S

RULE = '=' * 60
FAQ = f'''{RULE}
        LANTERNS OF VELL - FAQ/WALKTHROUGH
{RULE}
1. Introduction ............ [INTR]
2. Walkthrough ............. [WALK]
   2.1 The Drowned Gate .... [WK01]
{RULE}
1. INTRODUCTION                       [INTR]
{RULE}
Hello and welcome.
{RULE}
2. WALKTHROUGH                        [WALK]
{RULE}

{'-' * 60}
2.1 The Drowned Gate                  [WK01]
{'-' * 60}
1. Pull the lever.
- Find the journal behind the crates.
- Grab the relic under the bridge before you leave, it is missable.
Boss: The Gate Warden
Side Quest: The Lost Ferryman
{'-' * 60}
2.2 The Final Lantern
{'-' * 60}
Climb the tower.
FINAL BOSS: The Hollow King
{RULE}
3. SIDE QUESTS                        [SIDE]
{RULE}
* A Cold Supper - Bring soup to the lighthouse
{RULE}
4. COPYRIGHT
{RULE}
Mine.
'''
WIKI = '''Walkthrough[edit]
Chapter 1: First Fold[edit]
Start in the attic.
Collectible 1/3 - Behind the door
Collectible 2/3: under the rug
Chapter 2: Good Night[edit]
Leave through the garden.
Side missions[edit]
Feed the Birds[edit]
Bring bread to the square.
See also[edit]
Other pages'''


class FakeRetro(BaseHTTPRequestHandler):
    asked = []
    def log_message(self, *_): pass
    def do_GET(self):
        url = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(url.query).items()}; type(self).asked.append(url.path)
        if q.get('y') != 'goodRetroKey1234567890': self.send_response(401); self.end_headers(); return
        reply = [{'ID': 1, 'Name': 'Mega Drive'}, {'ID': 7, 'Name': 'NES'}] if 'ConsoleIDs' in url.path else [{'ID': 5, 'Title': 'Lantern Quest II', 'NumAchievements': 4}, {'ID': 6, 'Title': 'Other', 'NumAchievements': 2}] if 'GameList' in url.path else \
            {'Title': 'Lantern Quest II', 'ConsoleName': 'Mega Drive', 'Achievements': {str(i): {'ID': i, 'Title': t, 'Description': d, 'Points': p, 'DisplayOrder': o, 'type': k} for i, t, d, p, o, k in ((11, 'The End', 'Beat the last boss', 25, 4, 'win_condition'), (12, 'Zone One', 'Clear zone one', 5, 1, 'progression'), (13, 'Shiny', 'Collect all 40 coins', 10, 2, None), (14, 'Blink', 'Reach the vault before it shuts', 10, 3, 'missable'))}}
        raw = json.dumps(reply).encode(); self.send_response(200); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)


class Rules(unittest.TestCase):
    def names(self, rows): return [(r['title'], r['kind']) for r in rows]

    def test_walkthroughs(self):
        rows = noai.read_walkthrough(FAQ)
        self.assertEqual(self.names(rows), [('The Drowned Gate', 'story'), ('Everything in The Drowned Gate', 'collect'), ('The Gate Warden', 'story'), ('The Lost Ferryman', 'side'), ('The Final Lantern', 'story'), ('The Hollow King', 'story'), ('A Cold Supper', 'side')])
        self.assertEqual(len(rows[1]['parts']), 2); self.assertTrue(rows[1]['missable']); self.assertEqual([r['title'] for r in rows if r['win']], ['The Hollow King']); self.assertEqual(rows[6]['desc'], 'Bring soup to the lighthouse')
        self.assertEqual(self.names(noai.read_walkthrough(WIKI)), [('First Fold', 'story'), ('Everything in First Fold', 'collect'), ('Good Night', 'story'), ('Feed the Birds', 'side')])
        self.assertEqual(noai.read_walkthrough('You walk in and look around. ' * 80), [])
        for nasty in ('', '\x00' * 50, '#' * 5000, '= ' * 20000, ('a' * 300 + '\n') * 500, '((((\n' * 3000, '<script>alert(1)</script>\n' * 50, '1.' * 30000): noai.read_walkthrough(nasty); noai.read_list(nasty)

    def test_story_goes_on_after_a_side_section(self):
        kinds = lambda text: {r['title']: r['kind'] for r in noai.read_walkthrough(text)}
        body = '\nGo along the road and speak to the keeper.\n'
        for side in ('Side Quests', 'Collectibles'):
            self.assertIn(side, [t for _, t, _ in noai.headings(f'Chapter 1: Dawn{body}{side}{body}'.split('\n'))])
            plain = body.join(['', 'Chapter 1: Dawn', 'Chapter 2: Noon', side, 'Chapter 3: Dusk', 'Act 2', 'Mission 7: Midnight', 'Epilogue', '']); got = kinds(plain)
            for name in ('Dawn', 'Noon', 'Dusk', 'Act 2', 'Midnight', 'Epilogue'): self.assertEqual(got.get(name), 'story', (side, name))
            # Nested by its number, by its heading level, or because the counting starts again: it belongs to that section.
            line = '-' * 40; numbered = f'\n{line}\n'.join(['', '1. WALKTHROUGH', '1.1 Mission 1: Dawn', 'Go on.', f'2. {side.upper()}', '2.1 Mission 1: The Lost Dog', 'Look behind the bakery.', '3. Mission 2: Dusk', 'Go on.', '']); got = kinds(numbered)
            self.assertEqual((got.get('Dawn'), got.get('Dusk')), ('story', 'story'), numbered); self.assertNotEqual(got.get('The Lost Dog'), 'story')
            marked = f'# Story\n## Chapter 1: Dawn{body}# {side}\n## Mission 1: The Lost Dog{body}# Chapter 2: Dusk{body}'; got = kinds(marked); self.assertEqual((got.get('Dawn'), got.get('Dusk')), ('story', 'story')); self.assertNotEqual(got.get('The Lost Dog'), 'story')
            again = body.join(['', 'Mission 1: Dawn', 'Mission 2: Noon', side, 'Mission 1: The Lost Dog', 'Mission 3: Dusk', '']); got = kinds(again); self.assertEqual((got.get('Dawn'), got.get('Noon'), got.get('Dusk')), ('story',) * 3); self.assertNotEqual(got.get('The Lost Dog'), 'story')

    def test_numbers_come_off_shouted_headings(self):
        rule = '=' * 40; name = lambda h: noai.read_walkthrough(f'{rule}\n{h}\n{rule}\nGo there and look around.')[0]['title']
        for shouted, wanted in (('3.1 THE BEACH', 'The Beach'), ('2) A COLD NIGHT', 'A Cold Night'), ('IV. OF MICE AND MEN', 'Of Mice and Men'), ('12. IN THE DARK', 'In the Dark'), ('3.2.1 AND THEN THERE WERE TWO', 'And Then There Were Two'), ('CHAPTER 3: THE LONG WAY TO THE SEA', 'The Long Way to the Sea'), ('THE WAR OF THE ROSES', 'The War of the Roses'), ('3.1 The Beach', 'The Beach')): self.assertEqual(name(shouted), wanted)

    def test_only_the_story_is_the_finish(self):
        def built(*about, kind='completionist'):
            rows = noai.share(noai.sort([noai.row(f'T{i}', a) for i, a in enumerate(about)], kind), kind); self.assertEqual(sum(r['points'] for r in rows), 1000); return {r['desc']: r for r in rows}
        steps = ['Complete chapter one', 'Complete chapter two', 'Finish the side quest for Mina', 'Collect all 40 coins']
        for hard in ('Finish the game on Hard', 'Complete the game on Nightmare difficulty', 'Beat the game in under 5 hours', 'Finish the game in New Game+', 'Complete a speedrun of the game', 'Finish the game without dying', 'Defeat the final boss on Expert'):
            got = built(*steps, 'Finish the story', hard); self.assertEqual([d for d, r in got.items() if r['finish']], ['Finish the story'], hard); self.assertEqual((got['Finish the story']['points'], got[hard]['kind'], got[hard]['win']), (100, 'challenge', False), hard); self.assertNotEqual(got[hard]['points'], 100)
        for plain in ('Complete the game on any difficulty', 'Finish the game on Normal or higher', 'Beat the game on Easy', 'Watch the credits roll'): self.assertTrue(built(*steps, plain, 'Finish the game on Hard')[plain]['finish'], plain)
        # With no ordinary ending, the hard one is it, for every type; with two, the easier.
        for kind in ('completionist', 'curated', 'main-story', 'creators-vision'):
            got = built(*steps[:2], 'Complete chapter three', 'Complete chapter four', 'Finish the game on Nightmare', 'Finish the game on Hard', kind=kind); self.assertEqual([d for d, r in got.items() if r['finish']], ['Finish the game on Hard'], kind); self.assertEqual(got['Finish the game on Hard']['points'], 100)
        got = built(*steps, 'Complete chapter three', 'Beat the game in under 5 hours'); self.assertTrue(got['Complete chapter three']['finish'])  # a speedrun never is
        self.assertFalse(noai.clean([{'title': 'A', 'kind': 'challenge', 'win': True}])[0]['win'])

    def test_a_number_of_enemies_is_not_story(self):
        kind = lambda about: noai.kind_of('Title', about)
        for number in ('1', '2', '5', '10', '100', '1,000', '10000', 'three', 'fifty', 'a hundred', 'a dozen'):
            for verb in ('Defeat', 'Kill', 'Slay', 'Eliminate'):
                for foe in ('enemies', 'wolves', 'elite guards'): self.assertNotEqual(kind(f'{verb} {number} {foe}'), 'story', f'{verb} {number} {foe}')
        for about in ('Defeat a total of 30 bandits', 'Kill at least 7 zombies', '250 enemies defeated', 'Get 50 kills with the bow', 'Defeat 3 bosses', 'Defeat 40 Enemies With The Sword', 'Defeat an enemy with a rock'): self.assertNotEqual(kind(about), 'story', about)
        for boss in ('Defeat Margit, the Fell Omen', 'Defeat the Hollow King', 'Kill the Hollow King', 'Defeat Agent 47', 'Defeat the Three Sisters', 'Defeat Unit 01', 'Slay Grom', 'Defeat the Goblin King', 'Defeat Three Dog'): self.assertEqual(kind(boss), 'story', boss)
        self.assertEqual(noai.sort([noai.row('Hunter', 'Kill 10 wolves')], 'main-story')[0]['why'], 'A kill count')

    def test_platinum_is_left_out(self):
        for title, about in (('Platinum', ''), ('Lamp Master', 'Unlock all other trophies'), ('Everything', 'Collect all trophies'), ('Done', 'Earn every other trophy in the game'), ('The End', 'Obtain all of the other trophies'), ('Platinum Trophy', 'Acquire all bronze, silver and gold trophies'), ('All Of Them', 'Unlock all achievements')):
            for kind in ('completionist', 'sandbox', 'main-story', 'curated', 'creators-vision'):
                r = noai.sort([noai.row(title, about)], kind, True)[0]; self.assertEqual((r['on'], r['why']), (False, 'It only counts the others'), (title, about, kind))
            mine = noai.row(title, about); mine.update(on=True, mine=True); self.assertTrue(noai.sort([mine], 'completionist')[0]['on'])
        for about in ('Get all gold trophies in the race cups', 'Collect all 40 coins', 'Earn a platinum medal in every race', 'Find every hunting trophy in the lodge'): self.assertTrue(noai.sort([noai.row('X', about)], 'completionist')[0]['on'], about)

    def test_ids_are_for_good(self):
        ids = lambda made: {r['title']: r['id'] for r in made_rows(made)}; build = lambda rows, game='Night Ferry', **k: noai.page(game, noai.clean(rows), 'completionist', 'neutral', **k)
        first = build([noai.row('Dawn', 'Go'), noai.row('Noon', 'Go'), noai.row('Dawn', 'Go again')]); was = [r['id'] for r in made_rows(first)]
        self.assertEqual(was, ['own-night-ferry-dawn', 'own-night-ferry-noon', 'own-night-ferry-dawn-2'])  # as they were in 1.8, so guides already built keep their ticks
        again = noai.reopen(first['html'].encode()); self.assertEqual([r['id'] for r in again['rows']], was)
        again['rows'][0].update(title='First Light', desc='Something else'); again['rows'].append(noai.row('Dawn', 'A new one')); again['rows'].reverse()
        second = build(again['rows'], 'The Night Ferry (Remastered)', code=again['code']); got = ids(second)
        self.assertEqual((got['First Light'], got['Noon']), (was[0], was[1])); self.assertEqual(len(set(r['id'] for r in made_rows(second))), 4); self.assertNotIn(next(r['id'] for r in made_rows(second) if r['desc'] == 'A new one'), was)
        self.assertIn('data-code="own-night-ferry"', second['html'])  # renaming the game keeps the ticks too
        old = first['html'].replace('"id": "own-night-ferry-noon"', '"id": "own-night-ferry-a-name-from-before"'); self.assertEqual(noai.reopen(old.encode())['rows'][1]['id'], 'own-night-ferry-a-name-from-before')
        self.assertEqual(len({r['id'] for r in noai.identify(noai.clean([{'title': 'A', 'id': 'same'}, {'title': 'B', 'id': 'same'}, {'title': 'C', 'id': '"><x'}]), 'own-x')}), 3)

    def test_big_walkthrough_is_quick(self):
        text = '\n\n'.join(f'Chapter {i}: Place {i}\n\n' + 'Go on along the road until you reach the next door. ' * 40 + f'\n- Find the relic number {i} behind the wall' for i in range(1, 900)); start = time.time()
        self.assertGreater(len(noai.read_walkthrough(text)), 1400); self.assertLess(time.time() - start, 20)

    def test_lists(self):
        want = [('First Light', 'Complete the first chapter', 20), ('Lamplighter', 'Light every lamp', 50)]
        for text in ('First Light\nComplete the first chapter\n20G\nLamplighter\nLight every lamp\n50G', 'First Light\n20 G\nComplete the first chapter\nLamplighter\n50 G\nLight every lamp', '20G\nFirst Light\nComplete the first chapter\n50G\nLamplighter\nLight every lamp',
                     '- First Light - Complete the first chapter - 20G\n- Lamplighter (50G): Light every lamp', 'Name\tDescription\tScore\nFirst Light\tComplete the first chapter\t20\nLamplighter\tLight every lamp\t50',
                     'First Light\n1,234 (20)\nComplete the first chapter\n12.3% of players\nLamplighter\n2,345 (50)\nLight every lamp\n4%'):
            self.assertEqual([(r['title'], r['desc'], r['official']) for r in noai.read_list(text)], want, text)
        self.assertEqual([(r['title'], r['desc']) for r in noai.read_list('First Light\nComplete the first chapter\n\nLamplighter\nLight every lamp')], [w[:2] for w in want])

    def test_what_goes_in(self):
        rows = lambda: [noai.row(*r) for r in (('A', 'Complete chapter one'), ('B', 'Collect all 40 coins'), ('C', 'Reach level 30'), ('D', 'Win an online match'), ('E', 'Side with the wardens'), ('F', 'Finish the game on Nightmare'), ('G', 'Finish the side quest for Mina'), ('H', 'Finish the story'))]
        on = lambda kind, online=False: ''.join(r['title'] for r in noai.sort(rows(), kind, online) if r['on'])
        self.assertEqual([on('completionist'), on('completionist', True), on('sandbox'), on('main-story'), on('curated'), on('creators-vision')], ['ABCEFGH', 'ABCDEFGH', 'ABCEFGH', 'AH', 'AGH', 'AEFGH'])
        mine = rows(); mine[1].update(on=True, mine=True); self.assertTrue(noai.sort(mine, 'main-story')[1]['on'])  # a choice made by hand stands

    def test_always_1000(self):
        rng = random.Random(3)
        for n in (1, 2, 4, 5, 37, 450, 500, 1000, noai.MOST):
            for kind in ('completionist', 'sandbox'):
                rows = [noai.row(f'Thing {i}', 'Do it', rng.choice(list(noai.KINDS)), worth=rng.choice((1, 2, 3)), win=i == n - 1) for i in range(n)]; rows[-1]['kind'] = 'story'; noai.share(rows, kind)
                self.assertEqual(sum(r['points'] for r in rows), 1000); self.assertGreater(min(r['points'] for r in rows), 0)
                if n > 4 and kind == 'completionist': self.assertEqual(rows[-1]['points'], 100)
        same = [noai.row(str(p), 'x', official=p) for p in (10, 20, 70, 400, 500)]; self.assertEqual([r['points'] for r in noai.share(same, 'curated', True)], [10, 20, 70, 400, 500])


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steam = S.fake(); S.FakeSteam.have = {}; cls.retro = ThreadingHTTPServer(('127.0.0.1', 0), FakeRetro); threading.Thread(target=cls.retro.serve_forever, daemon=True).start()
        os.environ['MEDIA_RETRO_TEST'] = f'http://127.0.0.1:{cls.retro.server_port}'; cls.d = T.Dashboard('Ann')
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.steam.shutdown(); cls.retro.shutdown()

    def test_a_retro(self):
        d = self.d; self.assertFalse(d.api('/build')['retro']); self.assertEqual(FakeRetro.asked, [])
        self.assertIn('did not accept', d.fails('/build/retro/key', {'key': 'x' * 32})[1]); d.api('/build/retro/key', {'key': 'goodRetroKey1234567890'}); self.assertTrue(d.api('/build')['retro'])
        self.assertEqual([c['name'] for c in d.api('/build/retro/consoles')['consoles']], ['Mega Drive', 'NES'])
        for _ in range(3): self.assertEqual([g['id'] for g in d.api('/build/retro/games?console=1&q=lantern%20quest%202')['games']], [5])
        self.assertEqual(sum('GameList' in p for p in FakeRetro.asked), 1)  # kept for a week, as the site asks
        got = d.api('/build/official', {'source': 'retro', 'id': 5, 'type': 'main-story'}); self.assertEqual([(r['title'], r['kind'], r['on']) for r in got['rows']], [('Zone One', 'story', True), ('Shiny', 'collect', False), ('Blink', 'story', True), ('The End', 'story', True)])
        self.assertTrue(got['rows'][2]['missable'] and got['rows'][3]['win']); log = (d.data.parent / 'log.txt').read_text(); self.assertNotIn('goodRetroKey', log)
        import io, zipfile
        z = zipfile.ZipFile(io.BytesIO(d.raw('/api/backup')[0])); self.assertFalse([n for n in z.namelist() if 'retro' in n])

    def test_b_built_guides_tick_themselves(self):
        d = self.d; self.assertIn('Connect Steam', d.fails('/build/official', {'source': 'steam', 'game': 'The Long Lamp'})[1])
        d.open_.open(d.api('/steam/login', {})['url'], timeout=20).read(); d.api('/steam/key', {'key': S.KEY})
        got = d.api('/build/official', {'source': 'steam', 'game': 'The Long Lamp', 'type': 'completionist'}); self.assertEqual(got['appid'], 620); self.assertEqual({r['api'] for r in got['rows'] if r['on']}, {'ACH_START', 'ACH_LAMP', 'ACH_END'})
        # A list pasted from somewhere else: names Steam knows are linked, the others are left to the person.
        rows = d.api('/build/read', {'what': 'list', 'type': 'completionist', 'text': 'Lamplighter - Light every lamp - 50G\nOut of bed! - Finish the first chapter - 20G\nMy Own Idea - Sit by the sea - 30G'})['rows']
        linked = d.api('/build/match', {'game': 'The Long Lamp', 'rows': rows, 'type': 'completionist'}); self.assertEqual((linked['appid'], [r['api'] for r in linked['rows']]), (620, ['ACH_LAMP', 'ACH_START', '']))
        self.assertEqual([r['api'] for r in d.api('/build/match', {'game': 'Not On Steam', 'rows': linked['rows']})['rows']], ['', '', ''])
        made = d.api('/build/make', {'game': 'The Long Lamp', 'rows': linked['rows'], 'type': 'completionist', 'voice': 'epic', 'appid': 620}); self.assertEqual((made['count'], made['linked'], made['total']), (3, 2, 1000))
        item = d.add('The Long Lamp', status='In-Progress'); d.api(f'/items/{item}/walkthrough', {'filename': made['file'], 'data': base64.b64encode(made['html'].encode()).decode()})
        self.assertIn('"ticking": 2, "whole": 3', d.raw(f'/walkthrough/{item}')[0].decode())
        S.FakeSteam.playing = 620; time.sleep(6); S.FakeSteam.have = {'ACH_LAMP': int(time.time())}
        progress = S.until(lambda: next(x for x in d.api('/items')['items'] if x['id'] == item)['guide_progress'], 20); lamp = next(r for r in made_rows(made) if r['title'] == 'Lamplighter')
        self.assertEqual((progress['gamerscore'], progress['core']), ({'earned': lamp['points'], 'total': 1000}, {'done': 1, 'total': 3})); self.assertEqual(d.api('/steam/news?after=0')['news'][-1]['toast'], lamp['toast'])
        self.assertEqual(d.api('/build')['built'], [{'id': item, 'title': 'The Long Lamp'}]); again = d.api(f'/build/open/{item}'); self.assertEqual((again['type'], again['voice'], [r['title'] for r in again['rows']]), ('completionist', 'epic', ['Lamplighter', 'Out of bed!', 'My Own Idea']))
        same = d.api('/build/make', {**{k: again[k] for k in ('game', 'rows', 'type', 'voice', 'appid')}}); self.assertEqual([r['id'] for r in made_rows(same)], [r['id'] for r in made_rows(made)])  # built again, the ticks still fit

    def test_c_nothing_strange_gets_through(self):
        d = self.d; evil = '</script><script>alert(1)</script>'; made = d.api('/build/make', {'game': evil, 'type': 'x', 'voice': 'x', 'rows': [{'title': evil, 'desc': evil, 'on': True, 'parts': [evil], 'kind': 'x', 'worth': 9, 'api': 5, 'points': -4}]})
        self.assertEqual(made['html'].count('alert(1)</script>'), 0); self.assertEqual(sum(r['points'] for r in made_rows(made)), 1000)
        self.assertIn('Tick at least one', d.fails('/build/make', {'game': 'A', 'rows': []})[1]); self.assertIn('name of the game', d.fails('/build/make', {'game': ' ', 'rows': [{'title': 'A', 'on': True}]})[1]); self.assertIn('headings', d.fails('/build/read', {'what': 'walkthrough', 'text': 'hello'})[1]); self.assertIn('up to', d.fails('/build/sort', {'rows': [{}] * 1501})[1])


def made_rows(made): return json.loads(re.search(r'id="guide-data"[^>]*>(.*?)</script>', made['html'], re.S).group(1))['achievements']



class Controller(unittest.TestCase):
    def test_new_and_old_guides(self):
        """A guide has it from the start (#90). One from before gets it when it is opened, once, and nothing else does."""
        row = {'title': 'Whistle', 'desc': 'At the moon', 'kind': 'side', 'worth': 2, 'on': True, 'parts': ['Once', 'Twice']}
        new = noai.page('Paper Comets', noai.clean([row]), 'curated', 'plain')['html'].encode(); self.assertEqual(new.count(b'function createGuidePad('), 1); self.assertEqual(noai.with_pad(new), new); self.assertNotIn(b'/*PAD*/', new)
        a = new.index(noai.pad_js().encode()); old = new[:a] + new[a + len(noai.pad_js().encode()):]; self.assertNotIn(b'GuidePad', old); got = noai.with_pad(old); self.assertEqual((got.count(b'function createGuidePad('), noai.with_pad(got)), (1, got)); self.assertLess(got.index(b'createGuidePad'), got.rindex(b'</body>'))
        for other in (b'<html><body>A guide by an AI</body></html>', b'<body><script id="guide-data">{}</script></body>', b''): self.assertEqual(noai.with_pad(other), other)
        self.assertNotRegex(noai.pad_js().lower(), 'shadowroot')   # the dashboard rewrites that word in every guide


if __name__ == '__main__': unittest.main()
