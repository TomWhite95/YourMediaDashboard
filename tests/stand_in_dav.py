"""A WebDAV folder for the tests: one person, one folder, in memory."""
import base64, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit


def start(move=True):
    files, asked = {}, []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def answer(self, code, body=b''): self.send_response(code); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        def go(self):
            body = self.rfile.read(int(self.headers.get('Content-Length') or 0)); asked.append((self.command, self.path)); name = unquote(self.path).removeprefix('/dav/Backups').strip('/')
            if self.headers.get('Authorization') != 'Basic ' + base64.b64encode(b'ann:app-pass').decode(): return self.answer(401)
            if not self.path.startswith('/dav/Backups'): return self.answer(404)
            if self.command == 'PROPFIND': return self.answer(207, ('<d:multistatus xmlns:d="DAV:">' + ''.join(f'<d:response><d:href>/dav/Backups/{quote(n)}</d:href></d:response>' for n in ['', *files]) + '</d:multistatus>').encode())
            if self.command == 'PUT': files[name] = body; return self.answer(201)
            if self.command == 'MOVE':
                if not move: return self.answer(405)
                files[unquote(urlsplit(self.headers['Destination']).path).rsplit('/', 1)[-1]] = files.pop(name); return self.answer(201)
            if self.command == 'DELETE': return self.answer(204 if files.pop(name, None) is not None else 404)
            return self.answer(200, files[name]) if name in files else self.answer(404)
        do_GET = do_PUT = do_MOVE = do_DELETE = do_PROPFIND = do_MKCOL = go
    h = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=h.serve_forever, daemon=True).start(); return h, f'http://127.0.0.1:{h.server_port}/dav/Backups', files, asked
