#!/usr/bin/env python3
"""Spreadsheet import: what each kind of file is understood as. Run: python tests/test_import.py"""
import io, sys, unittest, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard'))
import importer


def workbook(sheets, dates=()):
    """A minimal .xlsx. Numbers in `dates` columns get a date style, as Excel saves them."""
    out = io.BytesIO(); z = zipfile.ZipFile(out, 'w'); strings = []
    names = ''.join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1))
    z.writestr('xl/workbook.xml', f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>{names}</sheets></workbook>')
    z.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + '</Relationships>')
    z.writestr('xl/styles.xml', '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>')
    for i, rows in enumerate(sheets.values(), 1):
        body = ''
        for r, row in enumerate(rows, 1):
            body += f'<row r="{r}">'
            for c, value in enumerate(row):
                if value is None: continue
                ref = f'{importer.letters(c)}{r}'
                if isinstance(value, str): strings.append(value); body += f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
                else: body += f'<c r="{ref}" s="{int(c in dates)}"><v>{value}</v></c>'
            body += '</row>'
        z.writestr(f'xl/worksheets/sheet{i}.xml', f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{body}</sheetData></worksheet>')
    z.writestr('xl/sharedStrings.xml', '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + ''.join(f'<si><t>{escape(s)}</t></si>' for s in strings) + '</sst>')
    z.close(); return out.getvalue()


def run(name, text, existing=(), choices=None, **kw):
    sheets = importer.read(name, text if isinstance(text, bytes) else text.encode())
    return importer.prepare(sheets, choices or {}, set(existing), filename=name, **kw), sheets


class Import(unittest.TestCase):
    maxDiff = None

    def test_goodreads(self):
        result, sheets = run('goodreads_library_export.csv', 'Book Id,Title,Author,Author l-f,Additional Authors,ISBN,ISBN13,My Rating,Average Rating,Publisher,Binding,Number of Pages,Year Published,Original Publication Year,Date Read,Date Added,Bookshelves,Bookshelves with positions,Exclusive Shelf,My Review,Spoiler,Private Notes,Read Count,Owned Copies\n'
            '1,"Harbour, Lit",Ana Voss,"Voss, Ana",,"=""0""","=""9""",4,4.27,Tern,Paperback,312,2012,1998,2024/03/09,2024/01/02,,,read,Loved it,,,1,0\n'
            '2,Second Tide,Ana Voss,"Voss, Ana",,,,0,3.90,Tern,Kindle Edition,401,2019,2019,,2024/05/01,to-read,to-read (#1),to-read,,,,0,0\n'
            '3,Third Tide,Ana Voss,"Voss, Ana",,,,0,3.90,Tern,Hardcover,220,2020,2020,,2024/05/01,currently-reading,,currently-reading,,,,0,0\n')
        first, second, third = result['entries']
        self.assertEqual(first['type'], 'books'); self.assertEqual(first['title'], 'Harbour, Lit')
        for key, value in {'creator': 'Ana Voss', 'rating': '4', 'length': '312', 'completed_date': '2024-03-09', 'status': 'Completed', 'platform': 'Paperback', 'review': 'Loved it'}.items(): self.assertEqual(first['attrs'].get(key), value, key)
        self.assertIn(first['attrs']['year'], ('1998', '2012'))
        self.assertEqual(second['attrs']['status'], 'Wishlist'); self.assertNotIn('rating', second['attrs']); self.assertNotIn('completed_date', second['attrs'])
        self.assertEqual(third['attrs']['status'], 'In-Progress')

    def test_letterboxd_and_imdb(self):
        result, _ = run('diary.csv', 'Date,Name,Year,Letterboxd URI,Rating,Rewatch,Tags,Watched Date\n2024-02-01,Long Night,2019,https://boxd.it/a,3.5,,,2024-01-31\n')
        entry = result['entries'][0]; self.assertEqual((entry['type'], entry['title'], entry['attrs']['rating'], entry['attrs']['completed_date'], entry['attrs']['year'], entry['attrs']['status']), ('movies', 'Long Night', '3.5', '2024-01-31', '2019', 'Completed'))
        result, _ = run('ratings.csv', 'Const,Your Rating,Date Rated,Title,Original Title,URL,Title Type,IMDb Rating,Runtime (mins),Year,Genres,Num Votes,Release Date,Directors\ntt1,8,2023-11-05,Long Night,Long Night,https://imdb.com/title/tt1,Movie,7.1,121,2019,"Drama, Mystery",1000,2019-05-01,J. Moor\ntt2,9,2023-11-06,Quiet Town,Quiet Town,https://imdb.com/title/tt2,TV Series,8.1,45,2015,Drama,900,2015-01-01,\n')
        film, show = result['entries']; self.assertEqual((film['type'], film['attrs']['rating'], film['attrs']['creator'], film['attrs']['length'], film['attrs']['year']), ('movies', '4', 'J. Moor', '2.02', '2019')); self.assertEqual(show['type'], 'shows')

    def test_own_games_workbook(self):
        rows = [['My games 2024'], [], ['Game', 'Console', 'Developer', 'Finished', 'Hours Played', 'Score /10', 'Completed?', 'Notes'],
                ['Lanterns of Vell', 'PS5', 'Small Hill', 45360, 31.5, 9, 'Yes', 'Great'], ['Salt Road', 'Switch', 'Ferry', None, None, None, 'No', None], [None, None, None, None, 31.5]]
        result, sheets = run('list.xlsx', workbook({'Games': rows, 'Films': [['Film', 'Director', 'Watched'], ['Long Night', 'J. Moor', 'Y']]}, dates=(3,)))
        first, second, film = result['entries']
        self.assertEqual((first['type'], first['title'], first['row']), ('games', 'Lanterns of Vell', 4))
        self.assertEqual({k: first['attrs'].get(k) for k in ('platform', 'creator', 'completed_date', 'length', 'rating', 'status', 'notes')}, {'platform': 'PS5', 'creator': 'Small Hill', 'completed_date': '2024-03-09', 'length': '31.5', 'rating': '4.5', 'status': 'Completed', 'notes': 'Great'})
        self.assertEqual(second['attrs']['status'], 'Backlog'); self.assertEqual((film['type'], film['attrs']['status'], film['attrs']['creator']), ('movies', 'Completed', 'J. Moor')); self.assertEqual(result['skipped']['no_title'], 1)

    def test_dates_and_separators(self):
        result, _ = run('films.csv', 'Film;Date watched;Rating\nLong Night;25/12/2023;★★★½\nQuiet Town;03/04/2024;★★★★★\nOld Sea;2022;\nOdd;last summer;\n')
        a, b, c, d = result['entries']; self.assertEqual((a['attrs']['completed_date'], b['attrs']['completed_date'], a['attrs']['rating']), ('2023-12-25', '2024-04-03', '3.5'))
        self.assertEqual(c['attrs']['completed_date'], '2022'); self.assertNotIn('notes', c['attrs']); self.assertEqual(c['attrs']['status'], 'Completed'); self.assertIn('last summer', d['attrs']['notes']); self.assertEqual(result['problem_count'], 1)
        month_first, _ = run('films.csv', 'Film,Date watched\nA B,03/04/2024\nC D,03/25/2024\n'); self.assertEqual([e['attrs']['completed_date'] for e in month_first['entries']], ['2024-03-04', '2024-03-25'])
        choice, _ = run('films.csv', 'Film,Date watched\nA B,03/04/2024\n', day_first=False); self.assertEqual(choice['entries'][0]['attrs']['completed_date'], '2024-03-04')
        for text, iso in {'9 March 2024': '2024-03-09', 'March 9th, 2024': '2024-03-09', '09-Mar-24': '2024-03-09', '2024-03-09T18:20:00Z': '2024-03-09', '9.3.2024': '2024-03-09', 'Sat 9 Mar 2024': '2024-03-09', '45360': '2024-03-09'}.items(): self.assertEqual(importer.parse_date(text, True)[0], iso, text)
        for text, part in {'Mar 2024': '2024-03', '2024': '2024', '3/2024': '2024-03', '2024-11': '2024-11'}.items(): self.assertEqual(importer.parse_date(text, True), (None, part), text)
        self.assertEqual(importer.parse_date('31/02/2024', True)[0], None)

    def test_mixed_list(self):
        result, _ = run('everything.csv', 'Title,Type,Status,Rating\nLanterns of Vell,Video Game,Playing,8\nLong Night,Movie,Watched,6\nQuiet Town,TV Show,Dropped,10\nHarbour,Book,TBR,\nMystery,Podcast,Done,7\n')
        self.assertEqual([(e['type'], e['attrs']['status']) for e in result['entries']], [('games', 'In-Progress'), ('movies', 'Completed'), ('shows', 'Abandoned'), ('books', 'Backlog')])
        self.assertEqual(result['entries'][0]['attrs']['rating'], '4'); self.assertEqual(result['skipped']['no_type'], 1)

    def test_no_heading_row(self):
        result, sheets = run('games.csv', 'Lanterns of Vell,12/03/2024\nSalt Road,14/05/2024\nOld Sea,\n')
        self.assertEqual([e['title'] for e in result['entries']], ['Lanterns of Vell', 'Salt Road', 'Old Sea']); self.assertEqual(result['entries'][0]['attrs']['completed_date'], '2024-03-12'); self.assertEqual(result['entries'][0]['type'], 'games')
        plain_list, _ = run('games to play.txt', 'Lanterns of Vell\nSalt Road\n'); self.assertEqual(len(plain_list['entries']), 2)

    def test_duplicates_and_existing(self):
        result, _ = run('games.csv', 'Game\nSalt Road\nsalt road\nOld Sea\n', existing={('games', 'old sea')}); self.assertEqual([e['exists'] for e in result['entries']], [False, True]); self.assertEqual((result['skipped']['duplicate'], result['skipped']['existing']), (1, 1))

    def test_corrections_win(self):
        sheets = importer.read('x.csv', b'Name,Thing\nLong Night,Harbour\n')
        result = importer.prepare(sheets, {0: {'type': 'books', 'map': {1: 'title', 0: 'to_notes'}}}, set()); self.assertEqual((result['entries'][0]['title'], result['entries'][0]['type'], result['entries'][0]['attrs']['notes']), ('Harbour', 'books', 'Name: Long Night'))

    def test_steam_style_and_backlog(self):
        result, _ = run('games.csv', 'game,id,hours,last_played\nSalt Road,10,12.4,2024-01-02\n'); self.assertEqual((result['entries'][0]['attrs']['length'], result['entries'][0]['type']), ('12.4', 'games'))
        result, _ = run('HLTB_Games.csv', 'Title,Platform,Playing,Backlog,Completed,Main Story,Completion Date,Rating\nSalt Road,PC,,,X,12h 30m,2024-02-03,80\nOld Sea,PC,,X,,,,\n')
        a, b = result['entries']; self.assertEqual((a['attrs']['status'], a['attrs']['completed_date'], a['attrs']['rating']), ('Completed', '2024-02-03', '4')); self.assertEqual(b['attrs']['status'], 'Backlog')

    def test_encodings_and_bad_files(self):
        for encoding in ('utf-8', 'utf-8-sig', 'utf-16', 'cp1252'): self.assertEqual(run('films.csv', 'Film,Director\nCafé Nöel,Zoë\n'.encode(encoding))[0]['entries'][0]['title'], 'Café Nöel', encoding)
        for name, raw in {'a.xls': b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1xx', 'a.xlsx': b'PK\x03\x04broken', 'a.csv': b'   ', 'a.pdf': b'%PDF-1.4', 'b.csv': b'a\0b\0c'}.items():
            with self.assertRaises(ValueError, msg=name): importer.read(name, raw)
        bomb = io.BytesIO(); z = zipfile.ZipFile(bomb, 'w', zipfile.ZIP_DEFLATED); z.writestr('xl/workbook.xml', '<!DOCTYPE x [<!ENTITY a "aaaa">]><workbook/>'); z.close()
        with self.assertRaises(ValueError): importer.read('a.xlsx', bomb.getvalue())

    def test_backlog_and_wishlist(self):
        for text, status in {'Backlog': 'Backlog', 'Owned': 'Backlog', 'Owned, not started': 'Backlog', 'Unplayed': 'Backlog', 'Not started': 'Backlog', 'To Play': 'Backlog', 'TBR': 'Backlog', 'Purchased': 'Backlog', 'Wishlist': 'Wishlist', 'Wish List': 'Wishlist', 'Want to buy': 'Wishlist', 'Not owned': 'Wishlist',
                             'to-read': 'Wishlist', 'Want to Read': 'Wishlist', 'Watchlist': 'Wishlist', 'Owned - completed': 'Completed', 'Owned, playing': 'In-Progress', 'Completed': 'Completed', 'Read': 'Completed', 'Up next': 'Up Next', 'Dropped': 'Abandoned', 'On hold': 'On Hold', 'Currently playing': 'In-Progress', 'Unfinished': 'Backlog', 'Not finished': 'Backlog'}.items():
            self.assertEqual(importer.STATUS_NAMES.get(importer.status_group(text)), status, text)
        statuses = lambda name, text: [e['attrs']['status'] for e in run(name, text)[0]['entries']]
        self.assertEqual(statuses('games.csv', 'Game,Platform,Owned\nA B,PC,Yes\nC D,PC,No\nE F,PC,\nG H,PC,Physical\n'), ['Backlog', 'Wishlist', 'Backlog', 'Backlog'])
        self.assertEqual(statuses('books.csv', 'Title,Author,Status,Owned\nA B,X,Want to read,Yes\nC D,X,Want to read,No\nE F,X,Read,No\nG H,X,Wishlist,No\n'), ['Backlog', 'Wishlist', 'Completed', 'Wishlist'])
        self.assertEqual(statuses('wishlist.csv', 'Game,Platform\nA B,PC\n'), ['Wishlist']); self.assertEqual(statuses('games.csv', 'Game,Platform\nA B,PC\n'), ['Backlog'])

    def test_seasons_and_formats(self):
        got, _ = run('shows.csv', 'Show,Season,Network,Episodes watched\nQuiet Town,1,BBC One,6\nQuiet Town,2,BBC One,8\nQuiet Town,2,BBC One,8\nLong Night,,HBO,5\n', {importer.entry_key('shows', 'Quiet Town', '1')}, {0: {'type': 'shows', 'map': {0: 'title', 1: 'series_number', 2: 'creator'}}})
        self.assertEqual([(e['title'], e['attrs'].get('series_number'), e['attrs'].get('scope'), e['exists']) for e in got['entries']], [('Quiet Town', '1', 'One season', True), ('Quiet Town', '2', 'One season', False), ('Long Night', None, None, False)]); self.assertEqual(got['skipped']['duplicate'], 1)
        for raw, tidy in (('Kindle Edition', 'Kindle / e-reader'), ('Mass Market Paperback', 'Paperback'), ('Hardcover', 'Hardback'), ('Audible Audio', 'Audiobook'), ('Leather', 'Leather')): self.assertEqual(importer.book_format(raw), tidy)


if __name__ == '__main__': unittest.main()
