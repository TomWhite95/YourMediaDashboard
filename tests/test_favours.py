"""No AI? A friend makes the guide. Two whole dashboards, and what goes between them."""
import base64, io, json, os, sys, time, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from test_dashboard import Dashboard

GUIDE = b'<!DOCTYPE html><html><body>' + b'<p>A checklist</p>' * 60 + b'</body></html>'
b64 = lambda raw: base64.b64encode(raw).decode()


def pack():
    f = io.BytesIO()
    with zipfile.ZipFile(f, 'w') as z: z.writestr(zipfile.ZipInfo('Project_Instructions.txt', (2027, 1, 1, 0, 0, 0)), 'Make it')   # the same bytes every second
    return f.getvalue()


class Between(unittest.TestCase):
    """host is the one with an address. Without one, the other does all the calling."""
    def setUp(self):
        self.host, self.guest = Dashboard('Ann'), Dashboard('Bob')
        self.host.api('/friends/address', {'url': f'http://127.0.0.1:{self.host.peer}/', 'open_port': False}); self.guest.api('/friends/accept', {'code': self.host.api('/friends/invite', {'name': 'Bob'})['code']}); self.sync()
    def tearDown(self): self.host.close(); self.guest.close()
    def page(self, d): return d.api('/more/favour')
    def sync(self):
        for _ in range(3):
            for d in (self.host, self.guest): d.api('/more/favour/look', {})
    def no(self, d, part, body, says):
        with self.assertRaises(Exception) as e: d.api('/more/favour/' + part, body)
        self.assertIn(says, e.exception.read().decode())
    def raw(self, d, what, i): return d.raw(f'/api/more/favour/{what}?id={i}')[0]

    def whole(self, asks, makes):
        friend = self.page(asks)['friends'][0]; self.assertTrue(friend['can']); asks.api('/more/favour/ask', {'friend': friend['id'], 'game': 'Claw', 'platform': 'PC', 'note': 'Main story only', 'pack': b64(pack())}); self.sync()
        x = self.page(makes)['theirs'][0]; self.assertEqual((x['game'], x['note'], x['state'], x['pack']), ('Claw', 'Main story only', 'asked', False))   # nothing of it is here before a yes
        i = x['id']; self.no(makes, 'give', {'id': i, 'file': b64(GUIDE)}, 'isn’t asked'); makes.api('/more/favour/answer', {'id': i, 'yes': True}); self.sync(); self.assertEqual(self.page(asks)['mine'][0]['state'], 'yes'); self.assertEqual(self.raw(makes, 'pack', i), pack())
        self.no(makes, 'give', {'id': i, 'file': b64(b'just words ' * 90)}, 'isn’t a guide'); makes.api('/more/favour/give', {'id': i, 'file': b64(GUIDE)}); self.sync(); self.assertEqual(self.page(asks)['mine'][0]['state'], 'ready'); self.assertEqual(self.raw(asks, 'guide', i), GUIDE)
        asks.api('/more/favour/again', {'id': i, 'note': 'Level 3 is missing'}); self.sync(); x = self.page(makes)['theirs'][0]; self.assertEqual((x['state'], x['fix'], x['pack']), ('again', 'Level 3 is missing', True)); self.assertEqual(self.page(asks)['mine'][0]['state'], 'again')
        better = GUIDE.replace(b'checklist', b'better one'); makes.api('/more/favour/give', {'id': i, 'file': b64(better)}); self.sync(); self.assertEqual(self.raw(asks, 'guide', i), better); asks.api('/more/favour/got', {'id': i}); self.sync(); self.assertEqual(self.page(makes)['theirs'][0]['state'], 'got')
        makes.api('/more/favour/drop', {'id': i, 'side': 'theirs'}); self.assertEqual(self.page(makes)['theirs'], []); self.sync(); self.assertEqual(self.page(makes)['theirs'], [])

    def test_the_host_asks(self): self.whole(self.host, self.guest)
    def test_the_guest_asks(self): self.whole(self.guest, self.host)

    def test_saying_no_and_taking_it_back(self):
        a, b = self.host, self.guest; f = self.page(a)['friends'][0]['id']; ask = lambda g: a.api('/more/favour/ask', {'friend': f, 'game': g, 'pack': b64(pack())})
        ask('One'); self.sync(); b.api('/more/favour/answer', {'id': self.page(b)['theirs'][0]['id'], 'yes': False}); self.sync(); self.assertEqual((self.page(a)['mine'][0]['state'], self.page(b)['theirs']), ('no', []))
        ask('Two'); self.sync(); i = next(x['id'] for x in self.page(a)['mine'] if x['game'] == 'Two'); a.api('/more/favour/drop', {'id': i, 'side': 'mine'}); self.sync(); self.assertEqual(self.page(b)['theirs'], [])
        b.api('/more/favour/set', {'off': True}); ask('Three'); self.sync(); self.assertEqual(self.page(b)['theirs'], []); b.api('/more/favour/set', {'off': False}); self.sync(); self.assertEqual([x['game'] for x in self.page(b)['theirs']], ['Three'])
        with self.assertRaises(Exception): self.raw(b, 'guide', 'f' * 16)


if __name__ == '__main__': unittest.main()
