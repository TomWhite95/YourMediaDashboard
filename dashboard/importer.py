"""Bring in a collection from a CSV, Excel or JSON file, or a ZIP of them.

read()     opens the file and guesses what each sheet and column is
prepare()  turns rows into entries, using the guesses or the person's corrections
Nothing is saved here. app.py saves what prepare() returns, after the person has seen a preview.

Works with hand-made lists and with exports from Goodreads, StoryGraph, Letterboxd, IMDb,
Trakt, Backloggd, HowLongToBeat, Playnite and similar. Python standard library only.
"""
import csv, difflib, io, json, re, unicodedata, zipfile
from datetime import date, datetime, timedelta
from xml.etree import ElementTree

import shelf

MAX_FILE = 25 * 1024 * 1024
MAX_UNPACKED = 200 * 1024 * 1024
MAX_ROWS, MAX_COLUMNS, MAX_SHEETS = 20000, 120, 40
TYPES = ('games', 'books', 'movies', 'shows')

# What a column can become, and the headings people and other sites use for it. Best names first.
FIELDS = {
    'title': 'title|name|game|game title|game name|book|book title|movie|movie title|film|film title|show|show title|tv show|series title|item',
    'type': 'type|media type|title type|media|medium|kind|category|library',
    'status': 'status|state|completion status|play status|read status|watch status|exclusive shelf|shelf|bookshelf|list|backlog status|where am i',
    'completed_flag': 'completed|complete|finished|beaten|done|read|watched|played|completed y n|have i finished it',
    'rating': 'rating|my rating|your rating|score|my score|stars|star rating|personal rating|user rating|out of 5|out of 10',
    'completed_date': 'completion date|completed date|date completed|completed on|finished on|finish date|finished date|date finished|end date|date read|last date read|read date|date watched|watched date|watched at|last watched|date beaten|beaten on|date played|date rated|completed|finished',
    'start_date': 'start date|started|date started|started on|begin date|started reading',
    'creator': 'creator|developer|developers|studio|author|authors|written by|writer|director|directors|directed by|network|channel|artist',
    'platform': 'platform|platforms|console|system|played on|watched on|viewing platform|streaming service|service|store|format|binding|device',
    'genre': 'genre|genres|style|tags',
    'year': 'year|release year|year released|released|release date|publication year|original publication year|year published|published|date published|first published',
    'length': 'hours|hours played|playtime|play time|time played|playthrough hours|completion time|time to beat|how long|pages|number of pages|page count|runtime|runtime mins|running time|duration|length|minutes',
    'progress_percent': 'progress|percent|percentage|complete percent|reading progress|percent complete',
    'series': 'series|franchise|collection|saga',
    'series_number': 'series number|number in series|book number|volume|season|season number|part|entry',
    'categories': 'categories|my categories|your categories|custom categories|labels',
    'ownership': 'ownership|owned|own|owned copies|do i own it|physical or digital',
    'subscription': 'subscription|game pass|ps plus',
    'cost': 'cost|price|price paid|paid|money spent|amount spent|purchase price',
    'installation_size': 'installation size|install size|size|file size',
    'narrator': 'narrator|narrated by|read by',
    'listening_platform': 'listening platform|audiobook app',
    'quote': 'quote|top quote|favourite quote|favorite quote',
    'review': 'review|my review|brief review|thoughts|opinion',
    'private': 'private|hidden from friends',
    'notes': 'notes|note|private notes|my notes|comments|comment|remarks|description',
    'links': 'link|links|url|website|letterboxd uri|imdb link|steam link|goodreads link|walkthrough|walkthrough url|guide|guide url|guide link',
}
FIELDS = {field: names.split('|') for field, names in FIELDS.items()}
LABELS = {'title': 'Title', 'type': 'Library (game, book…)', 'status': 'Status', 'completed_flag': 'Finished? (yes/no)', 'rating': 'Rating', 'completed_date': 'Date finished',
          'start_date': 'Date started', 'creator': 'Made by', 'platform': 'Platform or format', 'genre': 'Genre', 'year': 'Release year',
          'length': 'Hours or pages', 'progress_percent': 'Reading progress %', 'series': 'Series', 'series_number': 'Number in series', 'categories': 'Your categories', 'ownership': 'Ownership', 'subscription': 'Subscription',
          'cost': 'Money spent', 'installation_size': 'Installation size', 'narrator': 'Narrator', 'listening_platform': 'Listening platform', 'quote': 'Quote',
          'review': 'Review', 'notes': 'Notes', 'links': 'Links', 'private': 'Private, hidden from friends (yes/no)'}
# Numbers that belong to other people, or that would mislead if they landed in a personal field.
IGNORE = re.compile(r'\b(average|avg|imdb rating|metacritic|critic|num votes|votes|members|isbn|asin|ean|const|id|position|rank|bayesian|read count|year read)\b')
ONLY = {'narrator': {'books'}, 'listening_platform': {'books'}, 'progress_percent': {'books'}, 'subscription': {'games'}, 'cost': {'games'},
        'installation_size': {'games'}, 'review': {'books', 'movies', 'shows'}, 'series': {'books', 'movies', 'shows'}, 'series_number': {'books', 'movies', 'shows'}}

TYPE_WORDS = {
    'games': 'game games videogame videogames videogames gaming steam xbox playstation nintendo switch pc ps1 ps2 ps3 ps4 ps5 backloggd hltb',
    'books': 'book books ebook audiobook audiobooks novel reading goodreads storygraph library kindle manga comic comics',
    'movies': 'movie movies film films cinema letterboxd tvmovie',
    'shows': 'show shows tv series tvseries tvminiseries miniseries television anime season seasons tvepisode',
}
TYPE_WORDS = {kind: set(words.split()) for kind, words in TYPE_WORDS.items()}
TYPE_HINTS = {  # headings that give a sheet away
    'games': 'developer|developers|console|playtime|play time|hours played|time to beat|playthrough hours|dlc|dlc completed|game pass|installation size|game|game title|achievements|play status|beaten|gamertag|walkthrough',
    'books': 'author|authors|isbn|isbn13|pages|number of pages|page count|binding|publisher|book|book title|exclusive shelf|date read|narrator|bookshelves|started reading',
    'movies': 'director|directors|directed by|letterboxd uri|movie|movie title|film|film title|date watched|watched date|runtime',
    'shows': 'season|seasons|episodes|episode|network|show|show title|tv show|channel|season number',
}
TYPE_HINTS = {kind: set(words.split('|')) for kind, words in TYPE_HINTS.items()}

YES = {'yes', 'y', 'true', '1', 'x', '✓', '✔', '☑', '✅', 'done', 'complete', 'completed', 'finished'}
NO = {'no', 'n', 'false', '0', '', '-', '✗', '✘', '☐', '❌', 'not yet'}
STATUS = [  # (what people write, group)
    (r'not (owned|bought|yet (owned|bought))|(want|need|plan|hope|going) to (buy|own|get)|to buy|to get', 'wishlist'),
    (r'(not|un) ?(yet )?(started|played|read|watched|finished|opened)|backlog|to be read|tbr|to play|someday|later|pile', 'todo'),
    (r'want to|plan to|to read|to watch|watchlist', 'want'),
    (r'abandon|dropped|did not finish|dnf|gave up|quit|retired|shelved', 'dropped'),
    (r'on hold|paused|hiatus|stalled', 'hold'),
    (r'wish ?list', 'wishlist'),
    (r'up next|next up|next|soon', 'next'),
    (r'playing|currently|in progress|started|ongoing|watching|reading|active|now', 'active'),
    (r'complete|finish|beat|done|100|platinum|master|read|watched|played|seen|yes|true', 'done'),
    (r'own(ed)?|bought|purchased|have it|in (my )?(library|collection)', 'todo'),
]
STATUS_NAMES = {'done': 'Completed', 'active': 'In-Progress', 'next': 'Up Next', 'hold': 'On Hold', 'dropped': 'Abandoned', 'wishlist': 'Wishlist', 'want': 'Wishlist', 'todo': 'Backlog'}
# todo is what someone has but hasn't started; want is something they'd like to get to, which only counts as theirs if they say they own it.
MONTHS = {m: i for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}


def plain(value):
    """'Date Finished (approx.)' -> 'date finished approx'"""
    text = unicodedata.normalize('NFKD', re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(value or '')))
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower().replace('%', ' percent ').replace('#', ' number ')
    return ' '.join(re.sub(r'[^\w]+|_', ' ', text).split())


def tidy(value):
    text = ''.join(c for c in str(value if value is not None else '') if c in '\n\t' or unicodedata.category(c) != 'Cc')
    return text.strip()


# ---------------------------------------------------------------- opening files

def read_csv(raw):
    for encoding in ('utf-8-sig', 'utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else ('utf-8-sig',):
        try: text = raw.decode(encoding); break
        except UnicodeError: text = None
    if text is None and raw[:2] in (b'\xff\xfe', b'\xfe\xff'): text = raw.decode('utf-16', 'replace')
    if text is None: text = raw.decode('cp1252', 'replace')
    if '\0' in text: raise ValueError('That file is not a text list. Save it as CSV or .xlsx and try again.')
    lines = text.lstrip().splitlines()
    delimiter = None
    if lines and re.fullmatch(r'sep=(.)', lines[0].strip()):  # a hint that Excel understands
        delimiter = lines[0].strip()[4]; text = '\n'.join(lines[1:])
    if not delimiter:
        # The separator that splits the first rows into the most, and most even, columns.
        best = (0, ',')
        for candidate in ',;\t|':
            widths = [len(row) for _, row in zip(range(25), csv.reader(io.StringIO(text), delimiter=candidate)) if row]
            if widths:
                common = max(set(widths), key=widths.count)
                best = max(best, ((common > 1) * widths.count(common) / len(widths) * min(common, 12), candidate), key=lambda b: b[0])
        delimiter = best[1]
    csv.field_size_limit(1 << 20)
    try: return [('', [[tidy(v) for v in row[:MAX_COLUMNS]] for _, row in zip(range(MAX_ROWS + 60), csv.reader(io.StringIO(text), delimiter=delimiter))])]
    except csv.Error: raise ValueError('That CSV file could not be read. Open it in Excel, save it as .xlsx and try again.')


NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def read_xlsx(raw):
    try: book = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile: raise ValueError('That Excel file is damaged. Open it in Excel, save it again and retry.')
    if sum(i.file_size for i in book.infolist()) > MAX_UNPACKED: raise ValueError('That workbook is too large. Save only the sheets you need.')
    names = set(book.namelist())

    def part(name):
        data = book.read(name)
        if b'<!DOCTYPE' in data[:2000] or b'<!ENTITY' in data: raise ValueError('That workbook contains something unexpected and was not opened.')
        root = ElementTree.fromstring(data)
        if root.tag.startswith('{http://purl.oclc.org/ooxml/'):  # "Strict" workbooks use other names for the same things
            data = data.replace(b'http://purl.oclc.org/ooxml/spreadsheetml/main', NS['m'].encode()).replace(b'http://purl.oclc.org/ooxml/officeDocument/relationships', REL[1:-3].encode())
            root = ElementTree.fromstring(data)
        return root
    try:
        workbook = part('xl/workbook.xml')
        targets = {r.get('Id'): r.get('Target', '') for r in part('xl/_rels/workbook.xml.rels')}
        text_of = lambda node: ''.join(t.text or '' for t in node.iter('{%s}t' % NS['m']) )
        shared = []
        if 'xl/sharedStrings.xml' in names:
            for item in part('xl/sharedStrings.xml').findall('m:si', NS):
                for phonetic in item.findall('m:rPh', NS): item.remove(phonetic)
                shared.append(text_of(item))
        dates = set()
        if 'xl/styles.xml' in names:
            styles = part('xl/styles.xml')
            custom = {int(f.get('numFmtId')): f.get('formatCode', '') for f in styles.findall('m:numFmts/m:numFmt', NS)}
            for index, style in enumerate(styles.findall('m:cellXfs/m:xf', NS)):
                number = int(style.get('numFmtId', 0)); code = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', '', custom.get(number, '')).lower()
                if number in (14, 15, 16, 17, 22, *range(27, 37), *range(50, 59)) or re.search(r'[yd]', code): dates.add(index)
        old_mac = (workbook.find('m:workbookPr', NS) is not None and workbook.find('m:workbookPr', NS).get('date1904') in ('1', 'true'))
        sheets = []
        for sheet in workbook.findall('m:sheets/m:sheet', NS)[:MAX_SHEETS]:
            if sheet.get('state', 'visible') != 'visible': continue
            target = targets.get(sheet.get(REL), '')
            path = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            if path not in names or 'worksheets' not in path: continue
            rows = []
            for row in part(path).findall('m:sheetData/m:row', NS):
                number = int(row.get('r') or len(rows) + 1)
                if number > MAX_ROWS + 60: break
                while len(rows) < number - 1: rows.append([])
                cells = []
                for cell in row.findall('m:c', NS):
                    letters = re.match(r'[A-Z]+', cell.get('r') or '')
                    column = len(cells)
                    if letters:
                        column = 0
                        for c in letters.group(): column = column * 26 + ord(c) - 64
                        column -= 1
                    if column >= MAX_COLUMNS: break
                    kind, value = cell.get('t'), cell.find('m:v', NS)
                    value = value.text if value is not None else ''
                    if kind == 's': value = shared[int(value)] if value else ''
                    elif kind == 'inlineStr': value = text_of(cell)
                    elif kind == 'b': value = 'Yes' if value == '1' else 'No'
                    elif kind == 'e': value = ''
                    elif value and kind in (None, 'n'):
                        amount = float(value)
                        if int(cell.get('s') or 0) in dates and 1 <= amount < 2958466: value = (datetime(1904, 1, 1) if old_mac else datetime(1899, 12, 30)).__add__(timedelta(days=amount)).date().isoformat()
                        else: value = str(int(amount)) if amount == int(amount) and abs(amount) < 1e15 else repr(round(amount, 10))
                    while len(cells) < column: cells.append('')
                    cells.append(tidy(value))
                rows.append(cells)
            sheets.append((tidy(sheet.get('name')), rows))
        return sheets
    except ValueError: raise
    except Exception: raise ValueError('That Excel file could not be read. Open it in Excel, save it again as .xlsx and retry.')


# ---------------------------------------------------------------- JSON

THINGS = {'movie': 'movie', 'film': 'movie', 'show': 'show', 'series': 'show', 'tvshow': 'show', 'book': 'book', 'volumeinfo': 'book', 'game': 'game'}
WRAPS = {'attrs', 'attributes', 'fields', 'node', 'item', 'media', 'entry', 'data', 'anime', 'manga', 'metadata', *THINGS}
SKIP = re.compile(r'\b(ids?|uuid|guid|hash|image|images|cover|covers|hero|icon|logo|poster|thumbnail|background|slug|walkthrough file|guide progress|source sheet|source row|created at|updated at|img icon url)\b')


def words_of(value, heading, seconds=False):
    """One JSON value, the way someone would write it in a cell."""
    if value is None: return ''
    if isinstance(value, bool): return 'yes' if value else 'no'
    if isinstance(value, (int, float)):
        when = value / 1000 if 1e12 < value < 4.2e12 else value
        if 6e8 < when < 4.2e9 and re.search(r'\b(date|time|at|on|played|added|started|finished|completed|read|watched|activity)\b', heading) and 'playtime' not in heading:
            return datetime.fromtimestamp(when).strftime('%Y-%m-%d')
        if seconds and heading == 'playtime': value /= 60
        return f'{value:.10g}' if isinstance(value, float) else str(value)
    if isinstance(value, list):
        parts = [words_of(next((v.get(k) for k in ('name', 'title', 'label', 'value') if v.get(k)), None) if isinstance(v, dict) else v, heading) for v in value[:60] if not isinstance(v, list)]
        return ', '.join(p for p in parts if p)
    return tidy(value)


def flatten(row):
    """{'rating': 4, 'movie': {'title': 'Metropolis'}} -> {'title': 'Metropolis', 'type': 'movie', 'rating': '4'}"""
    out, kind = {}, ''
    seconds = any(k in row for k in ('CompletionStatus', 'completionStatus')) and any(k in row for k in ('Playtime', 'playtime'))  # Playnite counts in seconds
    def add(name, value):
        if value != '' and not out.get(name): out[name] = value
    def walk(part, before, depth):
        nonlocal kind
        for key, value in list(part.items())[:200]:
            heading = plain(key)
            if SKIP.search(heading): continue
            if isinstance(value, dict):
                thing = heading.replace(' ', '')
                if thing in THINGS and not kind: kind = THINGS[thing]
                own = value.get('name') or value.get('Name') or value.get('title') or value.get('Title')
                if thing in WRAPS and depth < 4: walk(value, before if thing in WRAPS else heading, depth + 1)
                elif isinstance(own, (str, int, float)): add(tidy(key), words_of(own, heading))  # {"genre": {"id": 3, "name": "Horror"}}
                elif depth < 2: walk(value, heading, depth + 1)
                continue
            name = f'{before} {heading}'.strip() if before else tidy(key)
            if heading == 'playtime forever': name = 'Playtime minutes'  # Steam
            elif seconds and heading == 'playtime': name = 'Playtime minutes'
            add(name, words_of(value, heading, seconds))
    walk(row, '', 0)
    if kind and row_type(next((v for k, v in out.items() if plain(k) == 'type'), '')) is None:
        for k in [k for k in out if plain(k) == 'type']: del out[k]
        out['Type'] = kind
    return out


def joined(keep, rows):
    """In a mixed list, books have pages and games have hours: one column does for both, as long as no entry has two of them."""
    for names in (('hours', 'hours played', 'pages', 'number of pages', 'page count'), ('author', 'authors', 'developer', 'developers', 'director', 'directors', 'studio', 'network', 'creator')):
        same = [k for k, _ in keep if k in names]
        if len(same) > 1 and all(sum(bool(r.get(k)) for k in same) < 2 for r in rows):
            for r in rows: r[same[0]] = next((r[k] for k in same if r.get(k)), '')
            keep = [(k, name) for k, name in keep if k not in same[1:]]
    return keep


def read_json(raw):
    text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig', 'replace')
    try:
        try: data = json.loads(text)
        except ValueError: data = [json.loads(line) for line in text.splitlines() if line.strip()]  # one entry per line
    except (ValueError, RecursionError): raise ValueError('That JSON file is damaged or cut short, so it could not be read. Export it again and retry.')
    found = []
    def named(row): return isinstance(row, dict) and any(re.search(r'(^|\b)(title|name)\b', plain(k)) or plain(k).replace(' ', '') in THINGS and isinstance(v, dict) for k, v in row.items()) or isinstance(row, dict) and any(plain(k) in WRAPS and isinstance(v, dict) and named(v) for k, v in row.items())
    def look(part, name, depth):
        if depth > 7 or len(found) >= MAX_SHEETS: return
        if isinstance(part, dict):
            inner = [v for v in part.values() if isinstance(v, dict)]
            if len(inner) > 1 and len(inner) == len(part) and sum(map(named, inner)) > len(inner) / 2 and not all(plain(k) in WRAPS for k in part): part = [{'title': k, **v} if not named(v) else v for k, v in part.items()]  # {"1": {…}, "2": {…}}
            else:
                for key, value in part.items(): look(value, tidy(key) if plain(key) not in ('items', 'data', 'response', 'results', 'entries', 'list', 'library') else name, depth + 1)
                return
        if not isinstance(part, list) or not part: return
        if all(isinstance(v, str) for v in part):
            if depth < 3 and part: found.append((name, [['Title']] + [[tidy(v)] for v in part[:MAX_ROWS + 1]]))
            return
        rows = [flatten(v) for v in part[:MAX_ROWS + 1] if isinstance(v, dict)]
        if sum(map(named, part)) < max(1, len(part) / 3):
            for value in part[:MAX_SHEETS]: look(value, name, depth + 1)
            return
        heads = {}
        for row in rows:
            for key in row: heads.setdefault(plain(key), key)
        keep = list(heads.items())[:MAX_COLUMNS]
        lined = [{plain(k): v for k, v in row.items()} for row in rows]
        if 'type' in heads: keep = joined(keep, lined)
        found.append((name, [[key for _, key in keep]] + [[row.get(k, '')[:8000] for k, _ in keep] for row in lined]))
    look(data, '', 0)
    if not found: raise ValueError('No list of titles was found in that JSON file. Each entry needs a name or title.')
    return found


# ---------------------------------------------------------------- ZIP

ASIDE = re.compile(r'(^|/)(likes|lists|deleted|orphaned|profile|comments|reviews of others)(/|\.)', re.I)  # in a Letterboxd export: not what you watched


def read_zip(raw, left_out):
    try:
        box = zipfile.ZipFile(io.BytesIO(raw)); files = [i for i in box.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX/') and not i.filename.split('/')[-1].startswith('.')]
    except (zipfile.BadZipFile, ValueError): raise ValueError('That ZIP is damaged or unfinished. Download it again and retry.')
    names = {i.filename.replace('\\', '/') for i in files}
    if 'data/media.sqlite3' in names: raise ValueError('That is a full backup of a dashboard, not a list. To put it back, follow HOW-TO-RESTORE.txt inside it. To merge its entries into this one, choose “Export entry data only” on the other dashboard and import that file.')
    good = [i for i in files if i.filename.lower().rsplit('.', 1)[-1] in ('csv', 'tsv', 'json', 'xlsx', 'xlsm') or i.filename.lower().endswith('.txt') and len(files) < 6]
    left_out += [i.filename.split('/')[-1][:80] for i in files if i not in good]
    if any(i.flag_bits & 1 for i in good): raise ValueError('That ZIP has a password. Unzip it first, then choose the file inside.')
    if not good: raise ValueError('There is no list in that ZIP. It needs a .csv, .xlsx or .json file inside.' + (' For a guide, use “Add one I already have” under Guides.' if any(n.lower().endswith(('.html', '.htm')) for n in names) else ''))
    if sum(i.file_size for i in good) > MAX_UNPACKED: raise ValueError('That ZIP is too large once unpacked. Choose only the files you need.')
    out, problem = [], ''
    for info in sorted(good, key=lambda i: (i.filename.count('/'), i.filename.lower())):
        path = info.filename.replace('\\', '/'); short = path.split('/')[-1]
        try:
            with box.open(info) as f: inside = f.read(MAX_UNPACKED + 1)
            tables = open_one(short, inside)
        except (ValueError, OSError, RuntimeError, NotImplementedError, zipfile.BadZipFile) as error:
            left_out.append(short[:80]); problem = problem or str(error); continue
        stem = re.sub(r'\.[A-Za-z]+$', '', short)[:80]
        out += [(f'{stem} · {name}' if name else stem, rows, made, not ASIDE.search(path)) for name, rows, made, _ in tables]
        if len(out) >= MAX_SHEETS: break
    if not out: raise ValueError(problem if 'unexpected' not in problem and problem else 'Nothing in that ZIP could be read.')
    return out[:MAX_SHEETS]


def open_one(filename, raw):
    """[(name, rows, the first row is certainly the headings, ticked to begin with)]"""
    suffix = filename.lower().rsplit('.', 1)[-1]
    if not raw.strip(): raise ValueError('That file is empty.')
    if raw[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1': raise ValueError('That is an older Excel file (.xls), or it has a password. Open it in Excel, choose Save As, pick “Excel Workbook (.xlsx)” and try again.')
    if raw[:4] == b'PK\x03\x04': return [(name, rows, False, True) for name, rows in read_xlsx(raw)]
    start = raw[:64].replace(b'\0', b'').removeprefix(b'\xef\xbb\xbf').removeprefix(b'\xff\xfe').removeprefix(b'\xfe\xff').lstrip()[:1]
    if suffix == 'json' or suffix in ('txt', 'jsonl') and start in (b'{', b'['): return [(name, rows, True, True) for name, rows in read_json(raw)]
    if suffix in ('csv', 'tsv', 'txt', 'tab', 'xls', 'xlsx', 'xlsm'): return [(name, rows, False, True) for name, rows in read_csv(raw)]
    raise ValueError('Choose a .csv, .xlsx, .json or .zip file.')


# ---------------------------------------------------------------- guessing

def heading_score(heading, name):
    if heading == name: return 1.0
    a, b = heading.split(), name.split()
    if not a: return 0
    if len(b) > 1 and set(b) <= set(a): return .86
    if len(b) == 1 and b[0] in a and len(b[0]) > 3: return .8 if len(a) == 2 else .7
    ratio = difflib.SequenceMatcher(None, heading, name).ratio()
    return ratio * .9 if ratio > .84 and len(heading) > 4 else 0


def best_fields(heading):
    """[(score, field)] for one heading, best first."""
    if not heading: return []
    if IGNORE.search(heading) and heading not in ('id',): return []
    scored = []
    for field, names in FIELDS.items():
        score = max(heading_score(heading, name) - .002 * i for i, name in enumerate(names))
        if score >= .66: scored.append((round(score, 4), field))
    return sorted(scored, key=lambda s: -s[0])


def share(values, test):
    values = [v for v in values if v != '']
    return sum(1 for v in values if test(v)) / len(values) if values else 0


def looks_like_date(value): return bool(re.search(r'\d', value)) and parse_date(value, True)[0] is not None and not re.fullmatch(r'\d{1,4}(\.\d+)?', value)
def is_flag(value): return value.strip().lower() in YES | NO


def find_header(rows):
    """Index of the heading row, or None when the sheet starts with data."""
    best, index = 0, None
    for i, row in enumerate(rows[:15]):
        cells = [plain(c) for c in row]
        filled = [c for c in cells if c]
        if not filled: continue
        hits = sum(1 for c in filled if (best_fields(c) or [(0,)])[0][0] >= .8)
        score = hits + hits / len(filled)
        if hits and score > best + .01 and (hits > 1 or len(filled) <= 2) and share([c for c in row if c], looks_like_date) == 0: best, index = score, i
    return index


def guess_type(words, headings, columns, rows):
    """The library a sheet belongs to, or None when it does not say."""
    points = dict.fromkeys(TYPES, 0)
    for kind in TYPES:
        points[kind] += 3 * len(TYPE_WORDS[kind] & words)
        points[kind] += 2 * sum(1 for h in headings if h in TYPE_HINTS[kind])
        points[kind] += sum(1 for h in headings if h not in TYPE_HINTS[kind] and any(len(w.split()) == 1 and len(w) > 4 and w in h.split() for w in TYPE_HINTS[kind]))
    if 'platform' in columns.values():
        column = next(c for c, f in columns.items() if f == 'platform')
        consoles = re.compile(r'\b(pc|xbox|playstation|ps[1-5]|psp|vita|switch|nintendo|wii|steam|gog|epic|sega|game ?boy|series [xs]|gamecube|dreamcast)\b', re.I)
        if share([r[column] for r in rows[:200] if column < len(r)], lambda v: bool(consoles.search(v))) > .4: points['games'] += 4
    top = max(points, key=points.get)
    second = max(v for k, v in points.items() if k != top)
    return top if points[top] and points[top] > second else None


def row_type(value):
    words = set(plain(value).split()) | {plain(value).replace(' ', '')}
    if words & {'video', 'videogame'} or 'game' in words or 'games' in words: return 'games'
    for kind in ('shows', 'movies', 'books', 'games'):
        if words & TYPE_WORDS[kind]: return kind
    return None


def read(filename, raw, left_out=None):
    """Open a file. Returns the sheets with every guess filled in, ready for prepare(). left_out collects the names of files in a ZIP that hold no list."""
    if len(raw) > MAX_FILE: raise ValueError('That file is over 25 MB.')
    if not raw.strip(): raise ValueError('That file is empty.')
    if raw[:4] == b'PK\x03\x04':
        if filename.lower().endswith('.ods'): raise ValueError('Save that spreadsheet as .xlsx or CSV and try again.')
        try: inside = set(zipfile.ZipFile(io.BytesIO(raw)).namelist())
        except (zipfile.BadZipFile, ValueError): inside = set()
        found = open_one(filename, raw) if 'xl/workbook.xml' in inside or filename.lower().endswith(('.xlsx', '.xlsm')) else read_zip(raw, left_out if left_out is not None else [])
    else: found = open_one(filename, raw)
    stem = re.sub(r'\.[A-Za-z]+$', '', filename.replace('\\', '/').split('/')[-1])[:80]
    sheets = []
    for name, rows, made, on in found:
        header = 0 if made else find_header(rows)
        body = rows[header + 1:] if header is not None else rows
        numbers = range(header + 2 if header is not None else 1, len(rows) + 1)
        keep = [(n, r) for n, r in zip(numbers, body) if any(r)]
        if not keep: continue
        width = min(max(len(r) for _, r in keep + [(0, rows[header] if header is not None else [])]), MAX_COLUMNS)
        rows_ = [r + [''] * (width - len(r)) for _, r in keep][:MAX_ROWS]
        titles = (rows[header] + [''] * width)[:width] if header is not None else [''] * width
        headings = [plain(t) for t in titles]
        columns = match_columns(headings, rows_)
        for i, t in enumerate(titles if made else []):  # our own names for things, as in “Export entry data only”
            if t in FIELDS and i not in columns and t not in columns.values() and any(r[i] for r in rows_): columns[i] = t
        words = set(plain(name).split()) | (set(plain(stem).split()) if len(found) == 1 or not name else set())
        sheets.append({'name': name or stem, 'headers': [t or f'Column {letters(i)}' for i, t in enumerate(titles)], 'rows': rows_, 'numbers': [n for n, _ in keep][:MAX_ROWS],
                       'map': columns, 'type': guess_type(words, headings, columns, rows_), 'truncated': len(keep) > MAX_ROWS, 'on': on})
    if not sheets: raise ValueError('No rows were found in that file.')
    return sheets


def letters(i):
    out = ''
    i += 1
    while i: i, r = divmod(i - 1, 26); out = chr(65 + r) + out
    return out


def match_columns(headings, rows):
    """{column: field}. Each field is used once, by the column that fits it best."""
    sample = rows[:300]
    values = [[r[c] for r in sample] for c in range(len(headings))]
    options = []
    for c, heading in enumerate(headings):
        for score, field in best_fields(heading):
            filled = [v for v in values[c] if v]
            if not filled: score -= .3
            # The contents decide between readings of the same heading, such as "Completed": a date, or yes/no?
            if field in ('completed_date', 'start_date'):
                good = share(filled, looks_like_date)
                if filled and good < .3: continue
                score += .1 * good
            elif field == 'completed_flag':
                if share(filled, is_flag) < .7: continue
            elif field == 'type':
                if share(filled, lambda v: row_type(v) is not None) < .4: continue
            elif field in ('year', 'progress_percent', 'rating', 'length') and filled and share(filled, lambda v: bool(re.search(r'\d|★|½', v))) < .4: continue
            elif field == 'platform' and heading in ('store', 'format') and share(filled, looks_like_date) > .3: continue
            elif field == 'status' and share(filled, looks_like_date) > .3: continue
            options.append((score, -c, c, field))
    chosen = {}
    for score, _, c, field in sorted(options, reverse=True):
        if c not in chosen and field not in chosen.values(): chosen[c] = field
    if 'title' not in chosen.values():
        # No heading says "title": take the free text column whose values repeat least.
        def uniqueness(c):
            filled = [v for v in values[c] if v]
            if not filled or share(filled, lambda v: bool(re.search(r'[^\W\d]{2}', v)) and not looks_like_date(v) and '://' not in v and len(v) < 160) < .7: return -1
            return len(set(filled)) / len(filled) * len(filled) / max(len(values[c]), 1) - c * .01
        free = [c for c in range(len(headings)) if c not in chosen]
        if free and uniqueness(max(free, key=uniqueness)) > 0: chosen[max(free, key=uniqueness)] = 'title'
    if not any(headings):  # no heading row at all: recognise what the contents make obvious
        for c in range(len(headings)):
            if c in chosen: continue
            filled = [v for v in values[c] if v]
            for field, test in (('completed_date', looks_like_date), ('type', lambda v: row_type(v) is not None and len(v) < 20), ('year', lambda v: bool(re.fullmatch(r'(19|20)\d\d', v))),
                                ('status', lambda v: len(v) < 30 and status_group(v) is not None)):
                if field not in chosen.values() and share(filled, test) > .8: chosen[c] = field; break
    for c, heading in enumerate(headings):
        if c not in chosen and heading in FIELDS['notes'] + FIELDS['links'] and any(values[c]): chosen[c] = 'to_notes'
    return dict(sorted(chosen.items()))


# ---------------------------------------------------------------- understanding values

def parse_date(value, day_first):
    """(iso date or None, '2024' or '2024-03' when that is all there is). Never invents a day or month that the file does not give."""
    text = value.strip()
    if not text: return None, False
    text = re.sub(r'[T ]\d{1,2}:\d\d.*$', '', text)
    def build(y, m, d):
        if y < 100: y += 2000 if y < 70 else 1900
        try: return date(y, m, d).isoformat() if 1900 <= y <= 2100 else None
        except ValueError: return None
    m = re.fullmatch(r'(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})', text)
    if m: return build(*map(int, m.groups())), False
    m = re.fullmatch(r'(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})', text)
    if m:
        a, b, y = map(int, m.groups())
        if a > 12: d, mo = a, b
        elif b > 12: d, mo = b, a
        else: d, mo = (a, b) if day_first else (b, a)
        return build(y, mo, d), False
    words = re.sub(r'(\d)(st|nd|rd|th)\b', r'\1', text.lower()).replace(',', ' ').replace('-', ' ').replace('.', ' ').split()
    words = [w for w in words if w not in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun') and not w.endswith('day')]
    month = next((MONTHS[w[:3]] for w in words if w[:3] in MONTHS and w.isalpha()), None)
    if month:
        numbers = [int(w) for w in words if w.isdigit()]
        if len(numbers) == 2:
            d, y = (numbers[1], numbers[0]) if numbers[0] > 31 else numbers
            return build(y, month, d), False
        if len(numbers) == 1 and 1900 <= numbers[0] <= 2100: return None, f'{numbers[0]}-{month:02d}'
    if re.fullmatch(r'(19|20)\d\d', text): return None, text
    m = re.fullmatch(r'(\d{1,2})[-/](\d{4})', text) or re.fullmatch(r'(\d{4})[-/](\d{1,2})', text)
    if m:
        y, mo = sorted(map(int, m.groups()), reverse=True)
        return None, f'{y}-{mo:02d}' if 1 <= mo <= 12 and 1900 <= y <= 2100 else False
    if re.fullmatch(r'[2-6]\d{4}(\.\d+)?', text): return (datetime(1899, 12, 30) + timedelta(days=float(text))).date().isoformat(), False  # an Excel day number
    return None, False


def day_comes_first(values, default):
    for value in values:
        m = re.match(r'(\d{1,2})[-/. ](\d{1,2})[-/. ]\d{2,4}\b', value.strip())
        if m:
            if int(m.group(1)) > 12: return True
            if int(m.group(2)) > 12: return False
    return default


def entry_key(kind, title, season=''):
    """What makes two rows the same entry. Seasons of one show are different entries."""
    return (kind, same_title(title), str(season or '').strip().removesuffix('.0').lstrip('0')) if kind == 'shows' else (kind, same_title(title))


def book_format(value):
    """The form offers four formats; other programs have dozens of names for them."""
    for name, words in (('Audiobook', r'audio|audible'), ('Kindle / e-reader', r'kindle|e-?book|e-?reader|epub|kobo|nook|digital'), ('Hardback', r'hard\s?-?(back|cover|bound)'), ('Paperback', r'paper\s?-?back|soft\s?-?cover|mass market')):
        if re.search(words, value, re.I): return name
    return value


def status_group(value):
    text = plain(value)
    if not text: return None
    for pattern, group in STATUS:
        if re.search(r'\b(?:' + pattern + ')', text): return group
    return None


def owns(value):
    """True or False from an "Owned" column (yes, 1, physical, Steam…), None when it says nothing."""
    text = plain(value)
    if not text: return None
    if text in {plain(n) for n in NO if n} or value.strip().lower() in NO or number(value) == 0 or re.search(r'\b(not|wish|want|don t|borrowed|rented)', text): return False
    return True


def number(value):
    m = re.search(r'-?\d+(?:[.,]\d+)?', re.sub(r'(?<=\d)[, ](?=\d{3}\b)', '', value))
    return float(m.group().replace(',', '.')) if m else None


def rating_scale(values, heading):
    """What a full score is: 5, 10 or 100."""
    m = re.search(r'\b(5|10|100)\b', plain(heading))
    if m: return int(m.group(1))
    for value in values:
        m = re.search(r'/\s*(5|10|100)\b', value)
        if m: return int(m.group(1))
        if '%' in value: return 100
        if '★' in value or '½' in value: return 5
    top = max((number(v) or 0 for v in values), default=0)
    return 5 if top <= 5 else 10 if top <= 10 else 100


def rating(value, scale):
    """Score out of five in half steps, or None. Zero means "not rated" in every export we know."""
    if '★' in value or '½' in value: score = value.count('★') + .5 * value.count('½')
    else:
        amount = number(value)
        if amount is None: return None
        score = amount / scale * 5
    return max(.5, round(score * 2) / 2) if 0 < score <= 5.001 else None


def hours(value, minutes):
    text = value.lower().strip()
    m = re.fullmatch(r'(\d+):([0-5]\d)(?::[0-5]\d)?', text)
    if m: total = int(m.group(1)) + int(m.group(2)) / 60
    elif re.search(r'\d\s*h', text):
        h = re.search(r'(\d+(?:[.,]\d+)?)\s*h', text); rest = re.search(r'(\d+)\s*m', text)
        total = float(h.group(1).replace(',', '.')) + (.5 if '½' in text else 0) + (int(rest.group(1)) / 60 if rest else 0)
    else:
        amount = number(text.replace('½', '.5') if re.search(r'\d½', text) else text)
        if amount is None: return ''
        total = amount / 60 if minutes or re.search(r'\d\s*m(in)?', text) else amount
    return f'{total:.2f}'.rstrip('0').rstrip('.') if 0 < total < 100000 else ''


def same_title(title): return plain(re.sub(r'\s*\((?:19|20)\d\d\)\s*$', '', title)) or title.strip().lower()


def prepare(sheets, choices, existing, day_first=True, libraries=TYPES, filename='', own=()):
    """Turn rows into entries.

    choices: per sheet {'include','type','map':{column:field},'scale'}; missing ones use the guesses.
    existing: {(type, same_title)} already in the collection. own: the statuses this person made.
    """
    entries, problems, skipped, seen, report = [], [], {'no_title': 0, 'duplicate': 0, 'existing': 0, 'no_type': 0, 'library_off': 0, 'joined': 0}, {}, []
    for index, sheet in enumerate(sheets):
        choice = choices.get(index, {})
        if not choice.get('include', True): continue
        columns = choice.get('map', sheet['map']); by_field = {f: c for c, f in columns.items() if f != 'to_notes'}
        extra = [c for c, f in columns.items() if f == 'to_notes']
        fixed = choice.get('type', sheet['type'])
        rows, headers = sheet['rows'], sheet['headers']
        column = lambda f: [r[by_field[f]] for r in rows if r[by_field[f]]] if f in by_field else []
        scale = choice.get('scale') or rating_scale(column('rating'), headers[by_field['rating']] if 'rating' in by_field else '')
        first = {f: day_comes_first(column(f), day_first) for f in ('completed_date', 'start_date')}
        length_head = plain(headers[by_field['length']]) if 'length' in by_field else ''
        lengths = [n for n in map(number, column('length')) if n]
        says_minutes = bool(re.search(r'\bmin', length_head)) or length_head in ('runtime', 'running time', 'duration')
        # A film "Runtime" of 121 is minutes; a "Runtime" of 2.1 is hours.
        minutes = says_minutes and not (lengths and max(lengths) < 13 and not re.search(r'\bmin', length_head))
        added = 0
        for line, row in zip(sheet['numbers'], rows):
            cell = lambda f: row[by_field[f]] if f in by_field else ''
            title = ' '.join(cell('title').split())
            if not title: skipped['no_title'] += 1; continue
            if len(title) > 300: title = title[:300]
            kind = (row_type(cell('type')) if 'type' in by_field else None) or fixed
            if kind not in TYPES: skipped['no_type'] += 1; continue
            if kind not in libraries: skipped['library_off'] += 1; continue
            attrs, extra_notes = {}, []
            for field in by_field:
                value = cell(field)
                if not value or field in ('title', 'type', 'status', 'completed_flag'): continue
                if field in ('completed_date', 'start_date'):
                    found, partial = parse_date(value, first[field])
                    if found: attrs[field] = found
                    elif partial: attrs[field] = partial
                    elif not is_flag(value):
                        extra_notes.append(f'{headers[by_field[field]]}: {value}'); problems.append(f'{sheet["name"]}, row {line}: “{value[:40]}” is not a date, so it was put in the notes.')
                elif field == 'rating':
                    score = rating(value, scale)
                    if score is not None: attrs['rating'] = f'{score:g}'
                    elif number(value) not in (0, None) or not re.search(r'\d', value): extra_notes.append(f'Rating: {value}')
                elif field == 'year':
                    m = re.search(r'\b(1[5-9]\d\d|20\d\d|2100)\b', value)
                    if m: attrs['year'] = m.group(1)
                elif field == 'length':
                    amount = number(value)
                    if kind == 'books': attrs['length'] = str(int(amount)) if amount and amount >= 1 else ''
                    else: attrs['length'] = hours(value, minutes)
                elif field == 'progress_percent':
                    amount = number(value)
                    if amount is not None:
                        if '%' not in value and 0 < amount < 1: amount *= 100
                        if 0 <= amount <= 100 and kind == 'books': attrs[field] = str(round(amount))
                elif field in ONLY and kind not in ONLY[field]: extra_notes.append(f'{LABELS[field]}: {value}')
                elif field == 'private':
                    if value.strip().lower() in YES: attrs[field] = 'yes'
                elif field == 'categories': attrs[field] = shelf.join([value])
                elif field == 'platform' and kind == 'books' and plain(value) in ('unknown binding',): continue
                else: attrs[field] = value[:8000]
            group = status_group(cell('status'))
            flag = cell('completed_flag').strip().lower()
            has = owns(cell('ownership'))
            # With nothing else to go on: a list called "Wishlist" is one, and so is anything marked as not owned.
            unstarted = 'Wishlist' if has is False or has is None and re.search(r'wish ?list|watch ?list|\b(to buy|want)\b', plain(f'{sheet["name"]} {filename}')) else STATUS_NAMES['todo']
            if group == 'want' and has: group = 'todo'
            mine = shelf.named(cell('status'), own); sure = bool(mine or group or cell('status') or 'completed_flag' in by_field)
            # A list that is called after what was done with it, such as watched.csv or diary.csv.
            if unstarted != 'Wishlist' and re.fullmatch(r'(?:.* )?(watched|diary|read|played|finished|completed|beaten|history)(?: (?:games|books|movies|films|shows|list|\d+))*', plain(sheet['name'])) and not re.search(r'\b(to|not|un)\b', plain(sheet['name'])): unstarted = 'Completed'
            if mine: attrs['status'] = mine
            elif group: attrs['status'] = STATUS_NAMES[group]
            elif cell('status'): attrs['status'] = cell('status')[:60]
            elif 'completed_flag' in by_field: attrs['status'] = STATUS_NAMES['done'] if flag in YES else unstarted
            elif attrs.get('completed_date') or 'rating' in attrs: attrs['status'] = 'Completed'
            elif attrs.get('progress_percent') not in (None, '0', '100') or attrs.get('start_date'): attrs['status'] = STATUS_NAMES['active']
            else: attrs['status'] = unstarted
            for c in extra:
                if row[c]: extra_notes.append(f'{headers[c]}: {row[c]}')
            if extra_notes: attrs['notes'] = '\n'.join(filter(None, [attrs.get('notes', ''), *extra_notes]))[:8000]
            if kind == 'shows' and attrs.get('series_number'): attrs['scope'] = 'One season'
            if kind == 'books' and attrs.get('platform'): attrs['platform'] = book_format(attrs['platform'])
            key = entry_key(kind, title, attrs.get('series_number'))
            if key in seen:
                # The same title in another list of the same file, such as ratings.csv next to watched.csv, adds what the first one didn't say.
                skipped['duplicate'] += 1; first_one = seen[key]
                if first_one['index'] != index:
                    had = first_one['entry']['attrs']; skipped['joined'] += 1
                    if not first_one['certain'] and (sure or attrs['status'] == 'Completed'): had['status'] = attrs['status']; first_one['certain'] = sure
                    for k, v in attrs.items():
                        if v != '' and k != 'status' and not had.get(k): had[k] = v
                continue
            entry = {'type': kind, 'title': title, 'attrs': {k: v for k, v in attrs.items() if v != ''}, 'sheet': (filename if len(sheets) == 1 else f'{filename} · {sheet["name"]}')[:200], 'row': line, 'exists': key in existing}
            seen[key] = {'entry': entry, 'index': index, 'certain': sure}
            if entry['exists']: skipped['existing'] += 1
            entries.append(entry); added += 1
        report.append({'index': index, 'scale': scale, 'added': added, 'day_first': first['completed_date']})
    return {'entries': entries, 'skipped': skipped, 'problems': problems[:50], 'problem_count': len(problems), 'sheets': report}
