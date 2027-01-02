"""Covers for the demo: drawn here, from the title alone, so nobody's artwork is in it."""
import hashlib, html, math, random

PAPER = ('#FDF7ED', '#F7DEB6', '#FECDC3', '#C2D6CA', '#E9C46A', '#F4A261')
INK = ('#23332C', '#2F3E5C', '#5B2A3C', '#3B2F63', '#1F5A58', '#7A3B1E', '#14304A', '#4A4E28')


def cover(kind, title):
    r = random.Random(int(hashlib.sha256((kind + title).encode()).hexdigest()[:12], 16)); back = r.choice(INK); a, b, c = r.sample(PAPER, 3); w, h = 400, 600; art = []
    scene = r.choice(('sun', 'hills', 'stripes', 'rings', 'tower', 'waves', 'window'))
    if scene in ('sun', 'hills', 'waves', 'tower'): art.append(f'<circle cx="{r.randint(110, 290)}" cy="{r.randint(150, 270)}" r="{r.randint(60, 105)}" fill="{a}"/>')
    if scene == 'hills':
        for n, col in enumerate((b, c)): y = 330 + n * 70; art.append(f'<path d="M0 {y}Q{r.randint(60, 140)} {y - r.randint(70, 130)} 200 {y}T400 {y - 20}V600H0Z" fill="{col}" opacity="{.75 + n * .2}"/>')
    if scene == 'waves':
        for n in range(6): y = 300 + n * 38; art.append(f'<path d="M0 {y}' + ''.join(f'q25 -26 50 0t50 0' for _ in range(4)) + f'V{y + 60}H0Z" fill="{(b, c)[n % 2]}" opacity=".{6 + n // 2}"/>')
    if scene == 'tower':
        for n in range(r.randint(4, 7)): x = 20 + n * 56; t = r.randint(230, 380); art.append(f'<rect x="{x}" y="{t}" width="44" height="{600 - t}" fill="{(b, c)[n % 2]}"/><rect x="{x + 16}" y="{t + 24}" width="12" height="18" fill="{back}"/>')
    if scene == 'stripes':
        turn = r.randint(-35, 35); art.append(f'<g transform="rotate({turn} 200 300)">' + ''.join(f'<rect x="-200" y="{n * 70 - 60}" width="800" height="{r.randint(18, 44)}" fill="{(a, b, c)[n % 3]}"/>' for n in range(11)) + '</g>')
    if scene == 'rings':
        x, y = r.randint(120, 280), r.randint(170, 300); art += [f'<circle cx="{x}" cy="{y}" r="{260 - n * 42}" fill="{(a, back, b, back, c, back)[n]}"/>' for n in range(6)]
    if scene == 'window':
        for n in range(6): art.append(f'<rect x="{70 + n % 2 * 140}" y="{70 + n // 2 * 120}" width="120" height="100" rx="8" fill="{r.choice((a, b, c))}"/>')
        art.append(f'<circle cx="{r.randint(100, 300)}" cy="{r.randint(110, 350)}" r="26" fill="{back}"/>')
    lines, line = [], ''
    for word in title.upper().split():
        if len(line + ' ' + word) > 13 and line: lines.append(line); line = word
        else: line = (line + ' ' + word).strip()
    lines.append(line); size = 46 if max(map(len, lines)) < 11 else 38; top = 596 - len(lines) * size * 1.02
    art.append(f'<rect y="{top - 46:.0f}" width="400" height="{646 - top:.0f}" fill="{back}"/>')
    art += [f'<text x="28" y="{top + n * size * 1.02 + 8:.0f}" font-family="Georgia,serif" font-weight="700" font-size="{size}" fill="{a}">{html.escape(x)}</text>' for n, x in enumerate(lines)]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="{back}"/>{"".join(art)}</svg>'


def face(name, colours):
    a, b = colours
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="{a}"/><circle cx="50" cy="40" r="18" fill="{b}"/><path d="M14 104c0-26 16-40 36-40s36 14 36 40z" fill="{b}"/></svg>'
