"""The places barcodes are looked up, made up for the tests. And a barcode as a picture, with the small one next to it."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

L = '0001101 0011001 0010011 0111101 0100011 0110001 0101111 0111011 0110111 0001011'.split()
G = [x[::-1].translate(str.maketrans('01', '10')) for x in L]; R = [x.translate(str.maketrans('01', '10')) for x in L]
FIRST = 'LLLLLL LLGLGG LLGGLG LLGGGL LGLLGG LGGLLG LGGGLL LGLGLG LGLGGL LGGLGL'.split(); FIVE = 'GGLLL GLGLL GLLGL GLLLG LGGLL LLGGL LLLGG LGLGL LGLLG LLGLG'.split()


def check(twelve): return twelve + str(-sum(int(c) * (3 if n % 2 == 0 else 1) for n, c in enumerate(reversed(twelve))) % 10)


def bars(code, small=''):
    """A string of 0 and 1, one for each bar or gap."""
    out = '101' + ''.join({'L': L, 'G': G}[s][int(c)] for s, c in zip(FIRST[int(code[0])], code[1:7])) + '01010' + ''.join(R[int(c)] for c in code[7:]) + '101'
    if small: n = (3 * sum(map(int, small[::2])) + 9 * sum(map(int, small[1::2]))) % 10; out += '0' * 9 + '1011' + '01'.join({'L': L, 'G': G}[s][int(c)] for s, c in zip(FIVE[n], small))
    return out


ASKED = []


def start():
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            u = urlsplit(self.path); host, path = u.path.split('/')[1], '/' + '/'.join(u.path.split('/')[2:]); q = {k: v[0] for k, v in parse_qs(u.query).items()}; ASKED.append((host, q)); code, d = 200, {}
            if host == 'openlibrary.org': d = {'docs': [{'key': '/works/OL1W', 'title': 'A Paper Book', 'author_name': ['A. Writer'], 'first_publish_year': 1999, 'number_of_pages_median': 320}] if q.get('isbn') == '9780306406157' else []}
            elif host == 'musicbrainz.org': d = {'releases': [{'title': 'Loud Songs', 'date': '1984-01-02', 'track-count': 11, 'artist-credit': [{'name': 'The Band'}], 'media': [{'format': 'CD'}], 'release-group': {'id': '0' * 8 + '-1111-2222-3333-' + '4' * 12}}] if '5012345678900' in q['query'] else []}
            elif host == 'versedb.com':
                upc = path.rsplit('/', 1)[-1]
                if self.headers.get('Authorization') != 'Bearer vdb_a_good_token': code = 401
                elif upc.startswith('76194134192'): d = {'data': {'id': 7, 'issue_number': str(int(upc[-5:-2])), 'release_date': '2016-06-15', 'cover_date': '2016-08-01', 'cover_url': '', 'images': {}, 'series': {'name': 'Night Owl', 'start_year': 2016}}, 'variants': [], 'suggested_variant_id': None}
                elif upc.startswith('07447031009'): code, d = 409, {'matches': [{'issue_id': 1, 'series_name': 'Old Tales', 'issue_number': '99', 'release_date': '1990-01-01', 'start_year': 1981}, {'issue_id': 2, 'series_name': 'Older Tales', 'issue_number': '99', 'release_date': '1984-01-01', 'start_year': 1970}]}
                else: code = 404
            elif host == 'metron.cloud':
                if not self.headers.get('Authorization', '').startswith('Basic YW5uO'): code = 401
                else: d = {'results': [{'id': 7, 'series': {'name': 'Night Owl', 'year_began': 2016}, 'number': str(int(q['upc'][-5:-2])), 'cover_date': '2016-08-01', 'image': ''}] if q['upc'].startswith('76194134192') else []}
            else: d = {'items': [{'title': {check('570201661722'): 'LEGO Space Base 10497 Building Set (1,254 pcs) NEW', check('505188888888'): 'Heat [Blu-ray] [1995] Region Free'}.get(q['upc'], '')}]}
            o = json.dumps(d).encode(); self.send_response(code); self.send_header('Content-Length', str(len(o))); self.end_headers(); self.wfile.write(o)
    h = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=h.serve_forever, daemon=True).start(); return h, f'http://127.0.0.1:{h.server_port}'
