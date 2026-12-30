"""Starting a guide again from nothing, for a second time through a game or a show.

What's ticked, the score and the dates go. The guide, its artwork, and the entry with its status, notes and rating stay. What
was there is kept, so it can be put back, and then what came after it is kept in turn.

What ticks a guide by itself would bring everything straight back, so each of them starts afresh as well:
- A save (playsync.py) only counts once the game writes it again, and what the old game had done doesn't count until it's done anew.
- Steam and RetroAchievements never take an unlock back by themselves. So the owner chooses: keep theirs ticked, or start those
  again too. Then only what is unlocked after this moment counts, which is what happens to somebody who resets them over there.

A page that was open all along would save its old ticks again. Every start has a number, and a page from before it is turned away.
"""
import json, time
import learn, playsync, steam, undo


def table(c):
    c.execute('''CREATE TABLE IF NOT EXISTS guide_starts (item_id INTEGER PRIMARY KEY, rev INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL DEFAULT 0,
      site TEXT NOT NULL DEFAULT 'keep', old TEXT NOT NULL DEFAULT '[]', before TEXT, FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE)''')


def row(c, item): return c.execute('SELECT * FROM guide_starts WHERE item_id=?', (item,)).fetchone()
def rev(c, item): return (row(c, item) or {'rev': 0})['rev']


def counts(c, item, have):
    """What Steam or RetroAchievements has, {name: when}, without what was there already when this guide started again."""
    now = row(c, item)
    if not now or now['site'] != 'wipe': return have
    old = set(json.loads(now['old'])); return {a: t for a, t in have.items() if t > now['at'] or not t and a not in old}


def ticked(progress):
    """How many things are ticked, as far as the guide says."""
    p = progress or {}
    if isinstance(p.get('achievements'), list) and p['achievements']: return len(p['achievements'])
    return sum(p[k]['done'] for k in ('core', 'optional', 'episodes') if isinstance(p.get(k), dict) and type(p[k].get('done')) is int)


def keep(c, entry):
    """Everything that starting again takes away, as it is now."""
    item = entry['id']; now = row(c, item); progress = json.loads(entry['guide_progress'] or 'null'); score = (progress or {}).get('gamerscore') or {}
    return {'at': int(time.time() * 1000), 'many': ticked(progress), 'score': score.get('earned'), 'state': entry['guide_state'], 'progress': entry['guide_progress'], 'save': playsync.again_of(item), 'runs': playsync.runs_of(item) if playsync.FILE else None, 'undo': undo.load(item, entry['title']),
            'unlocks': [list(r) for r in c.execute('SELECT objective_id,title,points,earned_at FROM achievement_unlocks WHERE item_id=? AND checked=1', (item,))], 'start': {'at': now['at'], 'site': now['site'], 'old': now['old']} if now else None}


def write(c, item, at, site, old, before):
    c.execute('''INSERT INTO guide_starts(item_id,rev,at,site,old,before) VALUES(?,1,?,?,?,?)
      ON CONFLICT(item_id) DO UPDATE SET rev=rev+1,at=excluded.at,site=excluded.site,old=excluded.old,before=excluded.before''', (item, at, site, old, json.dumps(before, ensure_ascii=False)))


def start(c, entry, site, chart, have):
    """Back to nothing. have: what Steam or RetroAchievements has unlocked in this game, in all."""
    item = entry['id']; before = keep(c, entry)
    write(c, item, int(time.time()), 'wipe' if site == 'wipe' else 'keep', json.dumps(sorted(have)), before)
    c.execute('UPDATE items SET guide_state=NULL,guide_progress=NULL WHERE id=?', (item,)); c.execute('UPDATE achievement_unlocks SET checked=0 WHERE item_id=?', (item,))
    undo.store(item, entry['title'], []); learn.again(item, playsync.start_again(item, chart))
    return before


def back(c, entry):
    """What was there before, put back. What's there now takes its place, so this works both ways."""
    item = entry['id']; now = row(c, item); old = json.loads(now['before']) if now and now['before'] else None
    if not old: raise ValueError('There’s nothing to go back to.')
    here = keep(c, entry); was = old.get('start') or {'at': 0, 'site': 'keep', 'old': '[]'}
    write(c, item, was['at'], was['site'], was['old'], here)
    c.execute('UPDATE items SET guide_state=?,guide_progress=? WHERE id=?', (old['state'], old['progress'], item)); c.execute('UPDATE achievement_unlocks SET checked=0 WHERE item_id=?', (item,))
    c.executemany('INSERT INTO achievement_unlocks(item_id,objective_id,title,points,earned_at,checked) VALUES(?,?,?,?,?,1) ON CONFLICT(item_id,objective_id) DO UPDATE SET title=excluded.title,points=excluded.points,earned_at=excluded.earned_at,checked=1', [(item, *u) for u in old['unlocks']])
    undo.store(item, entry['title'], old.get('undo') or []); playsync.put_again(item, old.get('save')); learn.again(item)
    if old.get('runs'): playsync.put_runs(item, old['runs'])
    return old


def told(c, entry, chart, guide, live, have):
    """What the window says before anything happens."""
    now = row(c, entry['id']); progress = json.loads(entry['guide_progress'] or 'null'); before = json.loads(now['before']) if now and now['before'] else None; got = {a['id'] for a in (progress or {}).get('achievements') or []}
    theirs = [a for a in guide['achievements'] if a['id'] in got] if guide else []  # ticked here, and one of Steam's or RetroAchievements'
    return {'title': entry['title'], 'type': entry['type'], 'many': ticked(progress), 'score': ((progress or {}).get('gamerscore') or {}).get('earned'), 'site': guide['site'] if guide else '', 'live': bool(live), 'theirs': len(theirs), 'held': sum(a['api'] in have for a in guide['achievements']) if guide and live else 0,
            'only': bool(guide) and len(guide['achievements']) == guide['count'], 'save': 'on' if chart and playsync.choice(entry['id'], chart) and not playsync.refused(chart) else '', 'learns': bool(learn.there(entry['id'])), 'before': {'at': before['at'], 'many': before['many'], 'score': before.get('score')} if before else None}
