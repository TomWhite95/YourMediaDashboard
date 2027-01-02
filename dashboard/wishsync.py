"""The Wishlist tab in Games and Your Wishlist, kept the same. Which belongs to which is remembered once. What was deleted in one place is asked about, never
guessed, and the same game twice is worse than one that's missing. DLC and packages stay in Your Wishlist."""
import json, re, urllib.error, urllib.request

from gamescan import plain


def talk(port, key, body=None):
    """Ask Your Wishlist on this PC. None when it isn't running."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(f'http://127.0.0.1:{int(port)}/api/link', data=None if body is None else json.dumps(body).encode(), headers={'X-Wishlist-Key': key, 'Content-Type': 'application/json'}), timeout=180 if body else 15) as r: d = json.loads(r.read(20_000_000))
    except (OSError, ValueError, urllib.error.HTTPError): return None
    return d if isinstance(d, dict) and isinstance(d.get('games'), list) else None


def plan(wish, mine, kept):
    """What has to happen. wish: its games. mine: [{'id', 'title', 'appid', 'waits': on the wishlist here}] with every game here. kept: what's remembered.

    {'pairs', 'add_here': [wish], 'add_there': [mine], 'got': [wish ids to take off, because you've got it], 'ask': [{'side', 'title', 'id', 'wish'}]}"""
    W = {g['id']: g for g in wish if g.get('kind') == 'game'}; M = {m['id']: m for m in mine}; pairs, got, ask = {}, [], []; apart_w, apart_m = set(kept.get('apart_wish', [])), set(kept.get('apart_mine', []))
    for w, m in kept.get('pairs', {}).items():
        a, b = W.get(w), M.get(m)
        if a and b and b['waits']: pairs[w] = m
        elif a and b: got.append(w)
        elif a and w not in apart_w: ask.append({'side': 'wish', 'title': a['title'], 'id': w, 'wish': w, 'mine': m})   # deleted here, still there
        elif b and b['waits'] and m not in apart_m: ask.append({'side': 'mine', 'title': b['title'], 'id': m, 'wish': w, 'mine': m})
    asked_w, asked_m = {x['wish'] for x in ask}, {x['mine'] for x in ask}; taken = set(pairs.values()); free = [m for m in mine if m['id'] not in taken and m['id'] not in asked_m and m['id'] not in apart_m]; add_here = []
    for w, g in W.items():
        if w in pairs or w in got or w in asked_w or w in apart_w: continue
        same = [m for m in free if g.get('app_id') and m.get('appid') == g['app_id']] or [m for m in free if plain(m['title']) == plain(g['title'])]
        hit = next((m for m in same if m['waits']), None)
        if hit: pairs[w] = hit['id']; free.remove(hit)
        elif same or any(m.get('appid') and m['appid'] == g.get('app_id') or plain(m['title']) == plain(g['title']) for m in mine): apart_w.add(w)   # you have it already, or played it: its place on the wishlist is yours to judge
        else: add_here.append(g)
    add_there = [m for m in free if m['waits'] and m['id'] not in pairs.values()]
    return {'pairs': pairs, 'add_here': add_here, 'add_there': add_there, 'got': got, 'ask': ask, 'apart_wish': sorted(apart_w), 'apart_mine': sorted(apart_m)}
