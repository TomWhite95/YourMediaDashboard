"""PlayStation memory cards: made here from nothing, as the two kinds are laid out."""
import os, struct, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
import cards, learn, playsync, savekit


def one(saves, head=0):
    """{name: (title, bytes)} as a PlayStation card."""
    card = bytearray(131072); card[:2] = b'MC'; card[8192 - 128:8192 - 126] = b'MC'; n = 1
    for i in range(1, 16): card[128 * i] = 0xA0
    for name, (title, body) in saves.items():
        body = (b'SC\x11' + bytes([1]) + title.encode('shift_jis').ljust(64, b'\0')).ljust(128, b'\0') + body; many = -(-len(body) // 8192)
        for k in range(many):
            d = 128 * (n + k); card[d] = 0x51 if k == 0 else 0x53 if k == many - 1 else 0x52; struct.pack_into('<IH', card, d + 4, len(body) if k == 0 else 0, 0xffff if k == many - 1 else n + k)
            if k == 0: card[d + 10:d + 10 + len(name)] = name.encode()
        card[8192 * n:8192 * n + len(body)] = body; n += many
    return bytes(head) + bytes(card)


def two(saves, ecc=True):
    """{folder: (title, {file: bytes}, day)} as a PlayStation 2 card of 8 MB."""
    clusters = [bytearray(1024) for _ in range(8192)]; first, fat, used = 41, {}, [1]  # cluster 0 is the top folder
    def put(body, at=None):
        need = max(1, -(-len(body) // 1024)); chain = [at] if at is not None else []
        while len(chain) < need: chain.append(used[0]); used[0] += 1 if used[0] % 7 else 2  # not all next to each other
        for i, c in enumerate(chain): clusters[first + c][:] = body[i * 1024:(i + 1) * 1024].ljust(1024, b'\0'); fat[c] = 0xffffffff if i == need - 1 else 0x80000000 | chain[i + 1]
        return chain[0]
    def entry(mode, length, start, name, day=1): return (struct.pack('<HHI', mode, 0, length) + bytes(8) + struct.pack('<II', start, 0) + bytes((0, 5, 30, 20, day, 12)) + struct.pack('<H', 2026)).ljust(64, b'\0') + name.encode().ljust(448, b'\0')
    top = [entry(0x8427, len(saves) + 2, 0, '.'), entry(0x8427, 0, 0, '..')]
    for folder, (title, files, day) in saves.items():
        icon = bytearray(964); icon[:4] = b'PS2D'; icon[0xc0:0xc0 + len(title.encode('shift_jis'))] = title.encode('shift_jis'); icon[0x104:0x104 + 8] = b'view.ico'; files = {'icon.sys': bytes(icon), 'view.ico': b'i' * 40000, **files}
        inside = b''.join([entry(0x8427, 0, 0, '.'), entry(0x8427, 0, 0, '..'), *(entry(0x8497, len(b), put(b), n, day) for n, b in files.items())]); top.append(entry(0x8427, len(files) + 2, put(inside), folder, day))
    put(b''.join(top), 0)
    for c, v in fat.items(): struct.pack_into('<I', clusters[9 + c // 256], 4 * (c % 256), v)
    for i in range(32): struct.pack_into('<I', clusters[8], 4 * i, 9 + i)
    h = clusters[0]; h[:28] = b'Sony PS2 Memory Card Format '; struct.pack_into('<HHHH', h, 0x28, 512, 2, 16, 0xff00); struct.pack_into('<IIII', h, 0x30, 8192, first, 8135, 0); struct.pack_into('<I', h, 0x50, 8)
    raw = b''.join(clusters); return b''.join(raw[i:i + 512] + b'E' * 16 for i in range(0, len(raw), 512)) if ecc else raw


PS2 = {'BESLES-50330RMHG': ('Silent Harbour', {'BESLES-50330RMHG': bytes(range(256)) * 30}, 3), 'BASLUS-20000ZZ': ('Other Thing', {'data': b'zz' * 900}, 9)}


class Cards(unittest.TestCase):
    def test_the_first_playstation(self):
        long = bytes(i % 251 for i in range(9000)); raw = one({'BESLES-00552SAVE01': ('ＭＯＯＮ　ＲＡＣＥＲ　１', long), 'BESLES-00001A': ('OTHER', b'x' * 50)})
        for head in (0, 64, 3904):
            got = cards.saves(bytes(head) + raw); self.assertEqual([(s['name'], s['title']) for s in got], [('BESLES-00552SAVE01', 'MOON RACER 1'), ('BESLES-00001A', 'OTHER')])
            self.assertEqual(cards.take(bytes(head) + raw, 'BESLES-00552SAVE01')[128:128 + 9000], long)
        self.assertEqual(cards.take(raw, 'BESLES-00552SAVE07'), cards.take(raw, 'BESLES-00552SAVE01'))  # somebody else's save of the same game
        with self.assertRaises(ValueError): cards.take(raw, 'BESLES-99999X')

    def test_the_second(self):
        for ecc in (True, False):
            raw = two(PS2, ecc); self.assertEqual([(s['name'], s['title']) for s in cards.saves(raw)], [('BASLUS-20000ZZ/data', 'Other Thing'), ('BESLES-50330RMHG/BESLES-50330RMHG', 'Silent Harbour')])
            self.assertEqual(cards.take(raw, 'BESLES-50330RMHG/BESLES-50330RMHG'), PS2['BESLES-50330RMHG'][1]['BESLES-50330RMHG'])

    def test_nonsense(self):
        for raw in (b'', b'MC', b'MC' + bytes(131070), b'Sony PS2 Memory Card Format ' + b'\xff' * 9000, two(PS2)[:900000]):
            try: self.assertEqual([x for x in cards.saves(raw)] if cards.is_card(raw) else [], [])
            except ValueError: pass
        loop = bytearray(one({'BESLES-00552S': ('A', b'x' * 9000)})); struct.pack_into('<H', loop, 128 * 2 + 8, 0); self.assertEqual(len(cards.saves(bytes(loop))), 1)

    def test_picked_mapped_and_followed(self):
        home = Path(tempfile.mkdtemp()); was = playsync.place; playsync.place = lambda name: home / name; card = home / 'documents/PCSX2/memcards/Mcd001.ps2'
        try:
            for n in ('documents', 'saved-games', 'locallow', 'localappdata', 'appdata', 'steam', 'programdata', 'public'): (home / n).mkdir(parents=True)
            card.parent.mkdir(parents=True); card.write_bytes(two(PS2)); found = savekit.look_for('Silent Harbour'); self.assertEqual(found['files'][0][0], str(card)); self.assertIn(0, savekit.picks(found))
            token = savekit.take([str(card)], 'Silent Harbour'); one_ = savekit.state(token)['files'][0]; self.assertEqual(one_['card']['name'], 'BESLES-50330RMHG/BESLES-50330RMHG'); self.assertIsNone(one_['newest'])
            self.assertEqual(one_['size'], 7680)  # never the whole card: that has other games on it
            self.assertTrue(all(len(b) == 7680 for b in savekit.attachments(token).values()))
            source = savekit.source(savekit.get(token)['files'][0]); self.assertEqual(source['unpack'], [{'card': 'BESLES-50330RMHG/BESLES-50330RMHG'}])
            m = playsync.understand({'version': 2, 'game': 'Silent Harbour', 'sources': [{**source, 'format': 'bytes', 'read': {'n': {'at': 0, 'step': 1, 'size': 1, 'values': [7, 7]}}, 'items': {'a': ['n', 7], 'b': ['n', 0]}}]})
            done = lambda: playsync.read(card.read_bytes(), m['sources'][0])[0]; self.assertTrue(done().get('a')); self.assertFalse(done().get('b'))
            card.write_bytes(two({**PS2, 'BASLUS-20000ZZ': ('Other Thing', {'data': b'changed' * 900}, 11)})); self.assertTrue(done().get('a'))
            savekit.pick_save(token, 0, 'BASLUS-20000ZZ/data'); self.assertEqual(savekit.state(token)['files'][0]['size'], 6300)
            learn.FOLDER = home / 'learn'; savekit.pick_save(token, 0, 'BESLES-50330RMHG/BESLES-50330RMHG'); learn.start(5, token); f = learn.load(5)['files'][0]; self.assertEqual(f['card'], 'BESLES-50330RMHG/BESLES-50330RMHG')
        finally: playsync.place = was


if __name__ == '__main__': unittest.main()
