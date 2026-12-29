"""Reads what a finished guide says about itself, whoever's AI made it: its achievements, as plain data.

A guide writes its achievements out as a list in its script. That text is read here, letter by letter, as a list of names,
numbers and words. Nothing in it is ever run, and anything that isn't plain data is left out.
"""
import json, re

MOST = 12 * 1024 * 1024


class Not(Exception): pass


class Reader:
    """One value written in JavaScript's way: "x", 'x', `x` without parts to fill in, numbers, lists, {a: 1}. Anything else is GAP."""
    SPACE = re.compile(r'(?:\s+|//[^\n]*|/\*.*?\*/)*', re.S)
    NAME = re.compile(r'[A-Za-z_$][\w$]*')
    NUMBER = re.compile(r'[-+]?(?:0[xX][0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)')
    PLAIN = {q: re.compile(r'[^\\\n' + q + ']*') for q in '"\''} | {'`': re.compile(r'[^\\`$]*')}
    WORDS = {'true': True, 'false': False, 'null': None, 'undefined': None}
    ESCAPES = {'n': '\n', 't': '\t', 'r': '', 'b': '', 'f': '', 'v': '', '0': ''}

    def __init__(self, text): self.t, self.steps = text, 0
    def skip(self, i): return self.SPACE.match(self.t, i).end()

    def text(self, i):
        q = self.t[i]; i += 1; out = []; plain = self.PLAIN[q]
        while True:
            m = plain.match(self.t, i); out.append(m.group()); i = m.end(); c = self.t[i:i + 1]
            if c == q: return ''.join(out), i + 1
            if c == '\\':
                e = self.t[i + 1:i + 2]; i += 2
                if e == 'u' and self.t[i:i + 1] == '{': end = self.t.find('}', i); out.append(self.sign(self.t[i + 1:end])); i = end + 1
                elif e in 'ux' and e: n = 4 if e == 'u' else 2; out.append(self.sign(self.t[i:i + n])); i += n
                elif e == '\n': pass
                elif e: out.append(self.ESCAPES.get(e, e))
                else: raise Not
            elif c == '$' and self.t[i + 1:i + 2] != '{': out.append(c); i += 1
            else: raise Not

    @staticmethod
    def sign(code):
        try: return chr(int(code, 16))
        except (ValueError, OverflowError): raise Not from None

    def value(self, i, deep=0):
        """(what's written there, where it ends)."""
        i = self.skip(i); c = self.t[i:i + 1]; self.steps += 1
        if deep > 24 or self.steps > 3_000_000: raise Not
        if c and c in '"\'`':
            out, i = self.text(i); j = self.skip(i)
            while self.t[j:j + 1] == '+':  # "one" + "two"
                j = self.skip(j + 1)
                if self.t[j:j + 1] not in ('"', "'", '`'): raise Not
                more, i = self.text(j); out += more; j = self.skip(i)
            return out, i
        if c == '[': return self.many(i, deep)
        if c == '{': return self.pairs(i, deep)
        if m := self.NUMBER.match(self.t, i):
            text = m.group(); n = int(text, 16) if 'x' in text.lower() else float(text); return int(n) if n == n and abs(n) < 1e15 and n == int(n) else n, m.end()
        if self.t[i:i + 2] in ('!0', '!1'): return self.t[i + 1] == '0', i + 2
        m = self.NAME.match(self.t, i)
        if m and m.group() in self.WORDS: return self.WORDS[m.group()], m.end()
        raise Not

    def many(self, i, deep):
        out = []; i += 1
        while True:
            i = self.skip(i); c = self.t[i:i + 1]
            if c == ']': return out, i + 1
            if c == ',': i += 1; continue
            v, i = self.part(i, deep); i = self.skip(i)
            if v is not GAP: out.append(v)
            if self.t[i:i + 1] not in (',', ']'): raise Not

    def pairs(self, i, deep):
        out = {}; i += 1
        while True:
            i = self.skip(i); c = self.t[i:i + 1]
            if c == '}': return out, i + 1
            if c == ',': i += 1; continue
            if c and c in '"\'': key, i = self.text(i)
            elif self.t.startswith('...', i): _, i = self.past(i); continue
            elif m := self.NAME.match(self.t, i): key, i = m.group(), m.end()
            elif m := self.NUMBER.match(self.t, i): key, i = m.group(), m.end()
            else: raise Not
            i = self.skip(i)
            if self.t[i:i + 1] != ':':
                if self.t[i:i + 1] in (',', '}'): continue  # {name}: something from elsewhere in the script
                raise Not
            v, i = self.part(i + 1, deep); i = self.skip(i)
            if v is not GAP: out[key] = v
            if self.t[i:i + 1] not in (',', '}'): raise Not

    def part(self, i, deep):
        """A value, or GAP for something that would have to be worked out."""
        try:
            v, end = self.value(i, deep + 1)
            if self.t[self.skip(end):][:1] in (',', ']', '}'): return v, end
        except Not:
            if self.steps > 3_000_000 or deep > 20: raise
        return self.past(i)

    def over(self, i, deep=0):
        """Past some text in quotes, also `one with ${parts} to fill in`."""
        q = self.t[i]; i += 1
        while i < len(self.t):
            c = self.t[i]
            if c == '\\': i += 2; continue
            if c == q: return i + 1
            if c == '\n' and q != '`' or deep > 6: raise Not
            if q == '`' and self.t.startswith('${', i):
                level, i = 1, i + 2
                while level and i < len(self.t):
                    if self.t[i] in '"\'`': i = self.over(i, deep + 1); continue
                    level += {'{': 1, '}': -1}.get(self.t[i], 0); i += 1
                continue
            i += 1
        raise Not

    def past(self, i):
        """To the end of something that isn't plain data."""
        level, start = 0, i
        while i < len(self.t) and i - start < 20000:
            c = self.t[i]
            if c in '"\'`':
                i = self.over(i); continue
            if c in '([{': level += 1
            elif c in ')]}':
                if not level: return GAP, i
                level -= 1
            elif c == ',' and not level: return GAP, i
            i += 1
        raise Not


class _Gap: pass


GAP = _Gap()
START = re.compile(r'(?:\b(?:const|let|var)\s+|[,;]\s*)([A-Za-z_$][\w$]*)\s*=\s*(?=[\[{])')
BLOCK = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S | re.I)


def tables(page):
    """{name: value} for everything written out as data in a guide's scripts."""
    if len(page) > MOST: raise ValueError('That guide is too big.')
    out = {}
    for m in BLOCK.finditer(page):
        head, text = m.groups(); ident = re.search(r'\bid=["\']([\w-]+)', head)
        if 'json' in head.lower():
            try: v = json.loads(text)
            except (ValueError, RecursionError): continue
            if ident and ident.group(1) != 'hero-art-data': out[ident.group(1)] = v
            continue
        if re.search(r'\bsrc=', head): continue
        r, at = Reader(text), 0
        while m2 := START.search(text, at):
            at = m2.end()
            try: v, end = r.value(at)
            except (Not, RecursionError): continue
            if v and m2.group(1) not in out: out[m2.group(1)] = v
            at = end
    return out


def block(raw, name):
    """One of the parts of a guide that are plain JSON, or None."""
    found = re.search(rb'<script\b[^>]*\bid="' + name.encode() + rb'"[^>]*>(.*?)</script>', raw or b'', re.S)
    try: v = json.loads(found.group(1)) if found else None
    except (ValueError, RecursionError): return None
    return v if isinstance(v, dict) else None
