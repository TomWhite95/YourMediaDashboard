#!/usr/bin/env python3
"""Builds the browser demo: a folder of plain files that any web host can serve, also in a subfolder.

It starts the real dashboard with a made-up library, walks through every page, and writes down what the server answered. The pages themselves are
copied from dashboard/static, so the demo always looks like the version it was built from. tools/demo/demo.js answers in the browser.

  pip install playwright pillow && playwright install chromium
  python tools/demo.py                     build/demo and build/YourMediaDashboard-Demo.zip
  python tools/demo.py --chrome /usr/bin/google-chrome
"""
import argparse, base64, datetime, io, json, os, re, shutil, sqlite3, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True; sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools/demo')]
from test_dashboard import Dashboard, PASSWORD
import covers, library

PAGES = ('home', 'games', 'books', 'movies', 'shows', 'achievements', 'championships', 'rewind', 'guides', 'friend-library', 'help', 'categories', 'import', 'calendar', 'unlocks', 'what-next', 'new-library', 'report',
         'episodes', 'scan-games', 'scan-barcode', 'watched', 'spotlight', 'guide-requests', 'build', 'make', 'ask-ai', 'add-guide', 'maps', 'find-guide', 'phone', 'steam', 'sort-list')
SETTINGS = ('you', 'look', 'friends', 'phone', 'connections', 'guides', 'backups', 'updates')
DARES = [('Left is the new right', 'Get to your next objective without turning right.'), ('Tourist', 'Stop somewhere nice for a full minute. Look at it. Then carry on.'), ('Quiet please', 'Do the next bit without your main weapon.'),
         ('Say hello', 'Greet the next three people you see. Out loud.'), ('The long way round', 'Take the longest route you can find to your next objective.'), ('Nothing up my sleeve', 'Finish the next objective without healing.')]


def fill(d, text, today): return [d.api('/items', {'type': t, 'title': title, 'attrs': a})['item'] for t, title, a in library.rows(text, today)]


def local(text, css=False):
    """Addresses that start at the top of the site become relative, so the demo works in any folder."""
    if css: return re.sub(r'(url\(\s*["\']?)/static/', r'\1', text)
    text = re.sub(r"import\((['\"`])/static/([^'\"`]+)\1\)", r"import(new URL('static/\2',document.baseURI).href)", text)
    text = text.replace("window.location.href='/api/", "window.demoGo='/api/").replace("location.href='/#", "location.href='./#").replace("href='/'", "href='./'").replace('href="/"', 'href="./"').replace("location.href='/builder/'", "window.demoGo='/builder/'")
    text = re.sub(r'(/cover/\$\{Number\([^)]*\)\})', r'\1.webp', text); text = re.sub(r'(["\'`(])/api/friends/(?=\$\{|"|self/)', r'\1static/demo/friends/', text); text = re.sub(r'(/cover/\$\{[a-z.]*id\})(?!\.webp)', r'\1.webp', text)
    return re.sub(r'(["\'`(])/(static|walkthrough|walkthrough-files|friends-walkthrough)/', r'\1\2/', text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--chrome'); ap.add_argument('--out', type=Path, default=ROOT / 'build'); args = ap.parse_args()
    from playwright.sync_api import sync_playwright
    from PIL import Image
    out = args.out.resolve() / 'demo'; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True); today = datetime.date.today(); version = (ROOT / 'VERSION').read_text().strip()
    me, sam, maya = Dashboard('Alex', samples=True), Dashboard('Sam', samples=True), Dashboard('Maya')
    try:
        mine = fill(me, library.ROWS, today) + fill(me, library.LAST_YEAR, today); fill(sam, library.SAM, today); fill(maya, library.MAYA, today)
        for d in (me, sam):
            d.api('/samples', {'action': 'keep'})   # ordinary entries from now on
        me.api('/friends/address', {'url': f'http://127.0.0.1:{me.peer}/', 'open_port': False})
        for d in (sam, maya): d.api('/friends/address', {'url': f'http://127.0.0.1:{d.peer}/', 'open_port': False}); d.api('/friends/accept', {'code': me.api('/friends/invite', {'name': 'a friend'})['code']})
        answers, page_of, shared = {}, {}, {}; port = me.port
        with sync_playwright() as p:
            b = p.chromium.launch(**({'executable_path': args.chrome} if args.chrome else {}), args=['--no-proxy-server']); c = b.new_context(viewport={'width': 1280, 'height': 900}); g = c.new_page()

            def note(r):
                at = r.url.split(f':{port}', 1)[-1]
                if r.request.method != 'GET' or not at.startswith('/api/') or r.status != 200 or 'json' not in r.headers.get('content-type', ''): return
                try: answers[at[4:]] = r.json()
                except Exception: pass
            g.goto(f'http://127.0.0.1:{port}/'); g.evaluate("p=>fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:p})}).then(r=>r.status)", PASSWORD)
            g.on('response', note); g.reload(); g.wait_for_timeout(2500); page_of['index'] = g.request.get(f'http://127.0.0.1:{port}/').text()
            for x in PAGES: g.evaluate('x=>navigate(x)', x); g.wait_for_timeout(700)
            for x in SETTINGS: g.evaluate("x=>navigate('settings',x)", x); g.wait_for_timeout(500)
            for x in ('/items', '/profile', '/achievements', '/unlocks', '/friends', '/status', '/calendar', '/challenges', '/championships', '/changes'): answers[x] = me.api(x)
            friends = answers['/friends']['friends']; items = answers['/items']['items']
            for f in friends:
                for path in (f'/friends?friend={f["id"]}', f'/friends/library?friend={f["id"]}'): answers[path] = me.api(path)
            for t in ('games', 'books', 'movies', 'shows'): answers[f'/next/friends?type={t}'] = me.api(f'/next/friends?type={t}')
            guides = {}
            for i in items:
                if not i['walkthrough_file']: continue
                n = i['id']; html = g.request.get(f'http://127.0.0.1:{port}/walkthrough/{n}').text(); src = re.search(r'id="guide-frame"[^>]*src="([^"]+)"', html)[1].replace('&amp;', '&'); body = g.request.get(f'http://127.0.0.1:{port}{src}').text()
                q = sqlite3.connect(me.data / 'media.sqlite3'); state = q.execute('SELECT guide_state FROM items WHERE id=?', (n,)).fetchone()[0]; q.close()
                b64 = base64.b64encode(json.dumps(json.loads(state or '{}'), ensure_ascii=False).encode()).decode(); assert b64 in body, i['title']
                guides[n] = {'state': b64}; page_of[n] = (html, src, body); answers[f'/items/{n}/play'] = {**me.api(f'/items/{n}/play'), 'here': False}
            # the covers: drawn from the titles, and the samples' own
            art = out / 'static/demo'; (art / 'covers').mkdir(parents=True); w = b.new_page(viewport={'width': 400, 'height': 600})

            def draw(svg, to, size=(400, 600)):
                w.set_viewport_size({'width': size[0], 'height': size[1]}); w.set_content(f'<body style="margin:0">{svg}</body>'); to.parent.mkdir(parents=True, exist_ok=True); Image.open(io.BytesIO(w.screenshot())).convert('RGB').save(to, 'WEBP', quality=82)
            for i in items:
                to = art / f'covers/{i["id"]}.webp'
                if i['cover']: (to).write_bytes(g.request.get(f'http://127.0.0.1:{port}{i["cover"]}').body())
                else: draw(covers.cover(i['type'], i['title']), to)
                i['cover'] = f'static/demo/covers/{i["id"]}.webp'
                if i['hero']: (art / f'covers/{i["id"]}-wide.webp').write_bytes(g.request.get(f'http://127.0.0.1:{port}{i["hero"]}').body()); i['hero'] = f'static/demo/covers/{i["id"]}-wide.webp'
            art_of = {(i['type'], i['title']): art / f'covers/{i["id"]}.webp' for i in items}; (art / 'friends/self/cover').mkdir(parents=True)
            for i in items: shutil.copy2(art / f'covers/{i["id"]}.webp', art / f'friends/self/cover/{i["id"]}.webp')
            for f in friends:
                for i in answers[f'/friends/library?friend={f["id"]}'].get('items') or answers[f'/friends/library?friend={f["id"]}'].get('library') or []:
                    to = art / f'friends/{f["id"]}/cover/{i["id"]}.webp'; to.parent.mkdir(parents=True, exist_ok=True); i['cover'] = True; have = art_of.get((i['type'], i['title']))
                    if have: shutil.copy2(have, to)
                    else: draw(covers.cover(i['type'], i['title']), to)
            faces = {'Alex': ('#C2D6CA', '#436050'), 'Sam': ('#F7DEB6', '#A0562A'), 'Maya': ('#FECDC3', '#7A3B5E')}
            for name, tones in faces.items(): draw(covers.face(name, tones), art / f'{name.lower()}.webp', (200, 200))
            b.close()
    finally:
        for d in (me, sam, maya): d.close()
    # ---- nothing of this PC, and every picture from the demo's own folder
    keys = {f['id']: f['name'] for f in friends}; text = json.dumps(answers, ensure_ascii=False)
    def face(m): who = next((n for k, n in keys.items() if k in m[0]), 'Alex'); return f'"static/demo/{who.lower()}.webp"'
    text = re.sub(r'"/api/(?:profile|friends/[0-9a-f]+|peer)[^"]*avatar[^"]*"', face, text); text = re.sub(r'"/static/icons/[^"]*"|"/static/[^"]*"', lambda m: m[0].replace('"/static/', '"static/'), text); text = re.sub(r'http://127\.0\.0\.1:\d+', 'https://example.com', text)
    text = re.sub(r'"cover": (?:false|null|"")', '"cover": true', text)   # everything here has one
    answers = json.loads(text); answers['/changes']['changes'] = answers['/changes']['changes'][:4]; answers['/status'].update(csrf='demo', logged_in=True)
    answers['/phone']['can'] = True
    for x in answers['/guides/ready'].get('guides') or answers['/guides/ready'].get('list') or []: x['cover'] = ''   # those come from GitHub
    mordor = next(i['id'] for i in items if 'Mordor' in i['title']); deck = [{'title': t, 'text': x} for t, x in DARES]
    dares = {mordor: {'on': True, 'n': len(deck), 'done': 0, 'left': len(deck), 'past': [], 'now': {**deck[0], 'taken': False, 'ask': False, 'wait': 4}, 'deck': deck[1:]}}
    data = {'version': version, 'built': today.isoformat(), 'colours': {'main': '#436050', 'back': '#fdf7ed'}, 'answers': answers, 'guides': guides, 'dares': dares}
    shutil.copytree(ROOT / 'dashboard/static', out / 'static', dirs_exist_ok=True, ignore=shutil.ignore_patterns('user-*', 'index.html', 'sw.js', '__pycache__'))
    for f in (out / 'static').rglob('*'):
        if f.suffix in ('.js', '.css') and 'zxing' not in f.parts: f.write_text(local(f.read_text(encoding='utf-8'), f.suffix == '.css'), encoding='utf-8', newline='\n')
    for f in ('demo.js', 'demo.css'): shutil.copy2(ROOT / 'tools/demo' / f, out / 'static/demo' / f)
    (out / 'static/demo/demo-data.js').write_text('window.DEMO=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';', encoding='utf-8')
    extra = lambda guide='': f'<link rel="stylesheet" href="static/demo/demo.css?v={version}"><script src="static/look.js?v={version}"></script>' + (f'<script src="static/popcard.js?v={version}"></script>' if not guide else '') + f'<script src="static/demo/demo-data.js?v={version}"></script><script src="static/demo/demo.js?v={version}" data-guide="{guide}"></script>'
    head = lambda s: re.sub(r'csrf":\s*"[0-9a-f]+"', 'csrf":"demo"', re.sub(r'X-CSRF-Token":"[0-9a-f]+"', 'X-CSRF-Token":"demo"', s))
    index = local(page_of['index']).replace('<meta name="robots" content="noindex,nofollow"/>', '<meta name="description" content="Try Your Media Dashboard in your browser. Everything in it is made up."/>'); index = re.sub(r'<title>.*?</title>', '<title>Your Media Dashboard · Demo</title>', index)
    index = re.sub(r'(static/(?:favicon|apple-touch)[^"?]*)\?v=[^"]*', r'\1', index); assert index.count('</body>') == 1
    # the pages' scripts wait for the page; the demo's own go in right before that, and it answers from the first question on
    index = index.replace('</body>', extra() + '</body>'); (out / 'index.html').write_text(index, encoding='utf-8')
    for n in guides:
        html, src, body = page_of[n]; to = out / f'walkthrough/{n}'; to.mkdir(parents=True); files = out / 'walkthrough-files'; files.mkdir(exist_ok=True); (files / f'{n}.html').write_text(body, encoding='utf-8')
        html = head(local(html.replace(html[html.index(re.search(r'src="(/walkthrough-files/[^"]+)"', html)[1]):].split('"')[0], f'/walkthrough-files/{n}.html'))); html = html.replace('<head>', '<head><base href="../../">', 1); html = html.replace(f'src="walkthrough-files/{n}.html"', f'data-src="walkthrough-files/{n}.html"', 1); assert 'data-src' in html; at = html.index('<script src="static/back.js'); html = html[:at] + extra(n) + html[at:]
        (to / 'index.html').write_text(html, encoding='utf-8')
    for kind in ('svg', 'ico'): shutil.copy2(ROOT / f'dashboard/static/icons/Y.{kind}', out / f'static/favicon.{kind}') if (ROOT / f'dashboard/static/icons/Y.{kind}').is_file() else None
    (out / 'READ-ME.txt').write_text(f'Your Media Dashboard {version}: the browser demo\n\nUpload everything in this folder to your website, in any folder you like, such as /demo.\nIt is plain files: no database, no PHP, no settings. Open index.html through your website;\nopened from your own PC by double-clicking, a browser blocks parts of it.\n', encoding='utf-8')
    left = [f'{f.relative_to(out)}: {m[:80]}' for f in out.rglob('*') if f.suffix in ('.js', '.html', '.css', '.txt') for m in re.findall(r'127\.0\.0\.1:(?!8790\b)\d{4,5}[^ ]{0,30}|/home/[a-z]+/|[A-Z]:\\\\Users\\\\[a-z]+', f.read_text(encoding='utf-8', errors='replace'))]
    if left: print('Look at these:', *left[:10], sep='\n  ')
    z = args.out.resolve() / 'YourMediaDashboard-Demo.zip'; z.unlink(missing_ok=True)
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as q:
        for f in sorted(out.rglob('*')):
            if f.is_file(): q.write(f, f.relative_to(out).as_posix())
    print(f'{out} and {z.name}: {z.stat().st_size / 1e6:.1f} MB, {len(answers)} answers, {len(items)} entries')


if __name__ == '__main__': main()
