"""Asks the real Steam pictures and Wikidata, never as part of the tests that must pass: how long do 40 games take, and are the answers right?"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard')); sys.dont_write_bytecode = True
import lookup, steam
KNOWN = {400: 'Portal', 620: 'Portal 2', 220: 'Half-Life 2', 550: 'Left 4 Dead 2', 105600: 'Terraria', 413150: 'Stardew Valley', 367520: 'Hollow Knight', 292030: 'The Witcher 3: Wild Hunt', 489830: 'The Elder Scrolls V: Skyrim Special Edition', 1145360: 'Hades',
         1245620: 'ELDEN RING', 1091500: 'Cyberpunk 2077', 271590: 'Grand Theft Auto V', 1174180: 'Red Dead Redemption 2', 374320: 'DARK SOULS III', 570: 'Dota 2', 730: 'Counter-Strike 2', 440: 'Team Fortress 2', 8930: "Sid Meier's Civilization V", 289070: "Sid Meier's Civilization VI",
         255710: 'Cities: Skylines', 252950: 'Rocket League', 322330: "Don't Starve Together", 304930: 'Unturned', 236430: 'DARK SOULS II', 268910: 'Cuphead', 504230: 'Celeste', 588650: 'Dead Cells', 646570: 'Slay the Spire', 632470: 'Disco Elysium', 753640: 'Outer Wilds', 210970: 'The Witness',
         391540: 'Undertale', 48700: 'Mount & Blade: Warband', 72850: 'The Elder Scrolls V: Skyrim', 17410: "Mirror's Edge", 7670: 'BioShock', 8870: 'BioShock Infinite', 35140: 'Batman: Arkham Asylum GOTY', 200260: 'Batman: Arkham City GOTY'}
start = time.time(); got = {a: raw for a, raw, again in steam.covers(list(KNOWN))}
print(f'covers: {sum(bool(r) for r in got.values())} of {len(KNOWN)} in {time.time() - start:.1f}s, {sum(len(r or b"") for r in got.values()) // 1024} KB; without:', [KNOWN[a] for a, r in got.items() if not r])
start = time.time(); shown = list(KNOWN)[:16]; names = steam.store_assets(shown); art = {a: steam.banner(a) for a in shown}
print('names Steam gives its pictures:', sorted({k for v in names.values() for k in v}))
print(f'banners: {sum(bool(b["wall"]) for b in art.values())} wallpapers and {sum(bool(b["logo"]) for b in art.values())} logos of {len(shown)} in {time.time() - start:.1f}s; largest', max(len(b['wall'] or b'') for b in art.values()) // 1024, 'and', max(len(b['logo'] or b'') for b in art.values()) // 1024, 'KB; without a wallpaper:', [KNOWN[a] for a, b in art.items() if not b['wall']], 'without a logo:', [KNOWN[a] for a, b in art.items() if not b['logo']])
start = time.time(); ready = lookup.steam_batch(KNOWN); listed = [a for a in KNOWN if ready and ready['items'][a]]
print(f'Wikidata: {len(listed)} of {len(KNOWN)} listed in {time.time() - start:.1f}s; not:', [KNOWN[a] for a in KNOWN if a not in listed])
for a in listed: found = steam.details(KNOWN[a], a, 'facts', True, ready); assert not found['asked'] and not found['again']; print('  ', KNOWN[a], '|', {k: v for k, v in found['attrs'].items() if k != 'links'})
time.sleep(30)
for a in listed[:4]:
    start = time.time(); alone = steam.details(KNOWN[a], a, 'facts', True); took = time.time() - start; many = steam.details(KNOWN[a], a, 'facts', True, ready)
    print('on its own:', KNOWN[a], f'{took:.1f}s', 'busy, not compared' if alone['again'] else 'the same' if alone['attrs'] == many['attrs'] else f'DIFFERENT {alone["attrs"]}'); assert alone['again'] or alone['attrs'] == many['attrs']; time.sleep(8)
assert sum(bool(b['wall']) for b in art.values()) > 10 and sum(bool(b['logo']) for b in art.values()) > 8
assert len(listed) > 25 and sum(bool(r) for r in got.values()) > 30
