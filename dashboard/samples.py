"""The sample entries a new dashboard starts with, and taking them away again.

They are ordinary entries. Their ids are kept in the settings table, so removing them never
touches anything the person added.
"""
import json, re, secrets, shutil
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent / 'samples'
CAPTURED = date(2026, 12, 25)  # the last day in the sample progress files; moved to yesterday when they are added
DATED = {'completed_date': None, 'start_date': None}

# Listed so that the liveliest ones end up newest. Dates are days ago.
ENTRIES = [
    ('books', 'The Time Machine', 'the-time-machine', {'status': 'Abandoned', 'creator': 'H. G. Wells', 'genre': 'Science fiction', 'year': '1895', 'length': '118', 'platform': 'Paperback', 'start_date': 70}),
    ('books', 'Dracula', 'dracula', {'status': 'In-Progress', 'creator': 'Bram Stoker', 'genre': 'Gothic horror', 'year': '1897', 'length': '418', 'platform': 'Kindle / e-reader', 'progress_percent': '42', 'start_date': 12}),
    ('shows', 'Fawlty Towers', 'fawlty-towers', {'status': 'On Hold', 'creator': 'BBC Two', 'genre': 'Sitcom', 'year': '1975', 'length': '6', 'start_date': 40}),
    ('shows', 'Planet Earth', 'planet-earth', {'status': 'Completed', 'creator': 'BBC One', 'genre': 'Nature documentary', 'year': '2006', 'length': '11', 'rating': '5', 'start_date': 62, 'completed_date': 48}),
    ('movies', 'Nosferatu', 'nosferatu', {'status': 'Wishlist', 'creator': 'F. W. Murnau', 'genre': 'Horror', 'year': '1922', 'length': '1.6'}),
    ('movies', 'Metropolis', 'metropolis', {'status': 'Completed', 'creator': 'Fritz Lang', 'genre': 'Science fiction', 'year': '1927', 'length': '2.5', 'rating': '4.5', 'completed_date': 9}),
    ('games', 'LEGO Star Wars: The Complete Saga', 'lego-star-wars', {'status': 'Up Next', 'creator': 'Traveller’s Tales', 'genre': 'Action-adventure', 'year': '2007', 'platform': 'PC', 'ownership': 'Steam'}),
    ('games', 'Commandos 3: Destination Berlin', 'commandos-3', {'status': 'Completed', 'creator': 'Pyro Studios', 'genre': 'Real-time tactics', 'year': '2003', 'platform': 'PC', 'ownership': 'Steam', 'length': '26', 'rating': '4', 'start_date': 35, 'completed_date': 20}),
    ('games', 'Middle-earth: Shadow of Mordor', 'shadow-of-mordor', {'status': 'In-Progress', 'creator': 'Monolith Productions', 'genre': 'Action-adventure', 'year': '2014', 'platform': 'PC', 'ownership': 'Steam', 'start_date': 13}),
]


def ids(c):
    row = c.execute("SELECT value FROM settings WHERE key='samples'").fetchone()
    try: found = json.loads(row[0]) if row else []
    except ValueError: found = []
    return [i for i in found if c.execute('SELECT 1 FROM items WHERE id=?', (i,)).fetchone()]


def add(c, walks, media, scores=True):
    today = date.today(); shift = (today - CAPTURED).days - 1; made = []
    ago = lambda days: (today - timedelta(days=days)).isoformat()
    move = lambda text: re.sub(r'\b(20\d\d)-(\d\d)-(\d\d)(?=T\d)', lambda m: (date(*map(int, m.groups())) + timedelta(days=shift)).isoformat(), text)

    def picture(name):
        file = HERE / f'{name}.webp'
        if not file.is_file(): return None
        stored = f'user-{secrets.token_hex(16)}.webp'; shutil.copyfile(file, media / stored); return '/static/assets/' + stored

    for kind, title, name, attrs in ENTRIES:
        attrs = {k: ago(v) if k in DATED else v for k, v in attrs.items()}; folder = entry = state = progress = None
        guide = HERE / f'{name}-tracker.html'
        if guide.is_file():
            folder, entry = secrets.token_hex(18), 'index.html'; (walks / folder).mkdir(parents=True); shutil.copyfile(guide, walks / folder / entry)
            saved = HERE / f'{name}-progress.json'
            if saved.is_file():
                data = json.loads(move(saved.read_text(encoding='utf-8'))); state, progress = json.dumps(data['storage'], ensure_ascii=False), data['progress']
        won = (progress or {}).get('achievements') or []
        if progress and not scores: progress = {k: v for k, v in progress.items() if k not in ('achievements', 'gamerscore')}
        item = c.execute('INSERT INTO items(type,title,attrs,cover,hero,walkthrough_dir,walkthrough_entry,guide_state,guide_progress) VALUES(?,?,?,?,?,?,?,?,?)',
                         (kind, title, json.dumps(attrs, ensure_ascii=False), picture(name), picture(name + '-wide'), folder, entry, state, json.dumps(progress, ensure_ascii=False) if progress else None)).lastrowid
        if progress and scores:
            c.execute('INSERT INTO achievement_tracking(item_id,initialized_at) VALUES(?,?)', (item, ago(36) + 'T09:00:00Z'))
            c.executemany('INSERT INTO achievement_unlocks(item_id,objective_id,title,points,earned_at,checked) VALUES(?,?,?,?,?,1)', [(item, a['id'], a['title'], a['points'], a.get('earnedAt')) for a in won])
        made.append(item)
    c.execute("INSERT INTO settings(key,value) VALUES('samples',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(made),))
    return made


def keep(c): c.execute("DELETE FROM settings WHERE key='samples'")


def remove(c):
    """Delete the entries. Returns the files that belonged only to them, to delete once this is saved."""
    folders, pictures = [], []
    for item in ids(c):
        row = c.execute('SELECT cover,hero,walkthrough_dir FROM items WHERE id=?', (item,)).fetchone()
        pictures += [p for p in row[:2] if p]; folders += [row[2]] if row[2] else []
        for table in ('achievement_unlocks', 'achievement_tracking'): c.execute(f'DELETE FROM {table} WHERE item_id=?', (item,))
        c.execute('DELETE FROM items WHERE id=?', (item,))
    keep(c)
    pictures = [p for p in pictures if not c.execute('SELECT 1 FROM items WHERE cover=? OR hero=?', (p, p)).fetchone()]
    return folders, pictures
