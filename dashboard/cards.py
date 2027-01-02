"""PlayStation memory cards, as emulators keep them: which saves are on one, and one save out of it. Read only.

A PlayStation card is one file with 15 blocks. A PlayStation 2 card is one file too, with folders in it, and may have error-checking bytes between its
pages. Each save carries its game's code in its name, such as BESLES-00552SAVE01. Nothing here opens a file: it only reads bytes somebody else read.
"""
import re, struct, unicodedata

NAME = re.compile(r'[A-Za-z0-9 _.\-~+&!#$%()@=]{1,40}(?:/[A-Za-z0-9 _.\-~+&!#$%()@=]{1,40})?')
HEADS = {0: 131072, 64: 131136, 3904: 134976}  # a bare card, and the same with a header some programs put in front


def title_of(raw): return ' '.join(unicodedata.normalize('NFKC', raw.split(b'\0\0')[0].split(b'\0')[0].decode('shift_jis', 'ignore')).split())


def one(raw):
    """Where a PlayStation card begins in this file, or None."""
    return next((at for at, size in HEADS.items() if len(raw) >= size and len(raw) < size + 4096 and raw[at:at + 2] == b'MC' and raw[at + 8192 - 128:at + 8192 - 126] in (b'MC', b'\0\0', b'\xff\xff')), None)


def two(raw): return raw[:28] == b'Sony PS2 Memory Card Format '
def is_card(raw): return two(raw) or one(raw) is not None


def saves_one(raw):
    at = one(raw); out = []
    for n in range(1, 16):
        d = raw[at + 128 * n:at + 128 * n + 128]
        if d[0] != 0x51: continue
        name = d[10:30].split(b'\0')[0].decode('ascii', 'replace'); blocks, here, seen = [], n, set()
        while 1 <= here <= 15 and here not in seen:
            seen.add(here); blocks.append(here); here = struct.unpack_from('<H', raw, at + 128 * here + 8)[0]
            here = here + 1 if here != 0xffff else 0
        body = b''.join(raw[at + 8192 * b:at + 8192 * (b + 1)] for b in blocks)
        if name and body[:2] == b'SC': out.append({'name': name, 'title': title_of(body[4:68]), 'when': 0, 'raw': body})
    return out


class Two:
    """A PlayStation 2 card, a folder at a time."""
    def __init__(self, raw):
        self.raw = raw; self.page, self.per = struct.unpack_from('<HH', raw, 0x28); self.clusters, self.first, _, self.root = struct.unpack_from('<IIII', raw, 0x30); self.ifc = struct.unpack_from('<32I', raw, 0x50)
        if self.page != 512 or self.per not in (1, 2, 4, 8) or not 0 < self.clusters <= 1 << 20: raise ValueError('not a card that can be read')
        pages = self.clusters * self.per; self.step = 528 if len(raw) >= pages * 528 else 512; self.size = self.page * self.per
        if len(raw) < pages * self.step: raise ValueError('not all of the card is there')

    def cluster(self, n):
        if not 0 <= n < self.clusters: raise ValueError('not a card that can be read')
        first = n * self.per; return b''.join(self.raw[p * self.step:p * self.step + self.page] for p in range(first, first + self.per))

    def after(self, n):
        each = self.size // 4; a, b = divmod(n, each); c, d = divmod(a, each)
        if c > 31: raise ValueError('not a card that can be read')
        table = struct.unpack_from('<I', self.cluster(self.ifc[c]), 4 * d)[0]; return struct.unpack_from('<I', self.cluster(table), 4 * b)[0]

    def bytes_of(self, start, length):
        out, n, seen = [], start, 0
        while seen * self.size < length:
            out.append(self.cluster(self.first + n)); seen += 1; n = self.after(n)
            if not n & 0x80000000 or n == 0xffffffff: break
            n &= 0x7fffffff
        return b''.join(out)[:length]

    def folder(self, start, count):
        raw = self.bytes_of(start, min(count, 4000) * 512)
        for at in range(0, len(raw) - 511, 512):
            mode, length = struct.unpack_from('<HxxI', raw, at); n, = struct.unpack_from('<I', raw, at + 16); t = raw[at + 24:at + 32]; name = raw[at + 64:at + 96].split(b'\0')[0].decode('ascii', 'replace')
            if mode & 0x8000 and name not in ('.', '..', ''): yield {'name': name, 'folder': bool(mode & 0x20), 'length': length, 'start': n, 'when': (t[6] + (t[7] << 8)) * 10 ** 10 + t[5] * 10 ** 8 + t[4] * 10 ** 6 + t[3] * 10 ** 4 + t[2] * 100 + t[1]}


def saves_two(raw):
    card = Two(raw); top = card.bytes_of(card.root, 512); out = []
    for d in card.folder(card.root, struct.unpack_from('<I', top, 4)[0]):
        if not d['folder'] or d['name'].startswith('B') and d['name'][6:].startswith('DATA-SYSTEM'): continue
        inside = [f for f in card.folder(d['start'], d['length']) if not f['folder']]; icon = next((f for f in inside if f['name'].lower() == 'icon.sys'), None); skip, title = {'icon.sys'}, ''
        if icon:
            about = card.bytes_of(icon['start'], min(icon['length'], 964))
            if about[:4] == b'PS2D': title = title_of(about[0xc0:0x104]); skip |= {about[x:x + 64].split(b'\0')[0].decode('ascii', 'replace').lower() for x in (0x104, 0x144, 0x184)}
        for f in sorted(inside, key=lambda f: -f['length']):
            if f['name'].lower() in skip or f['name'].lower().endswith('.ico') or not f['length']: continue
            out.append({'name': d['name'] + '/' + f['name'], 'title': title, 'when': max(f['when'], d['when']), 'raw': (card, f['start'], f['length'])})
    return out


def saves(raw):
    """[{'name', 'title', 'when': bigger is newer, 0 when the card doesn't say}], the newest first."""
    try: found = saves_two(raw) if two(raw) else saves_one(raw)
    except (struct.error, IndexError): raise ValueError('That memory card can’t be read.') from None
    return sorted((s for s in found if NAME.fullmatch(s['name'])), key=lambda s: -s['when'])


def code(name): return name[:12]  # the country and the game: BESLES-00552


def take(raw, name):
    """One save, out of a card. Bytes that aren't a card are given back as they are: that save was taken out already."""
    if not is_card(raw): return raw
    found = saves(raw); hit = next((s for s in found if s['name'] == name), None)
    if not hit:  # somebody else's card: fine when it has just one save like it
        like = [s for s in found if code(s['name']) == code(name) and s['name'].split('/')[1:] == name.split('/')[1:]] or [s for s in found if code(s['name']) == code(name)]
        if len(like) != 1: raise ValueError('that save isn’t on the card')
        hit = like[0]
    raw = hit['raw']; return raw if isinstance(raw, bytes) else raw[0].bytes_of(*raw[1:])
