"""Is there a newer version? Asks GitHub for this project's newest release, and nothing else. Installing it is the setup program's job.

Asked when Settings is opened, at most every six hours, or when someone presses the button. Nothing about the person or this PC is sent.
"""
import json, os, re, threading, time, urllib.error, urllib.request

REPO = 'TomWhite95/YourMediaDashboard'
PAGE = f'https://github.com/{REPO}/releases'
_TEST = os.environ.get('MEDIA_UPDATE_TEST', '')  # the tests' stand-in for GitHub, on this PC only
_TEST = _TEST if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', _TEST) else ''
KEEP = 6 * 3600
LOCK = threading.Lock()
_last = {'at': 0.0, 'found': None}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_): return None


def numbers(version):
    parts = re.fullmatch(r'v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})', str(version or '')); return tuple(map(int, parts.groups())) if parts else (0, 0, 0)


def newest(fresh=False):
    """{'version', 'ready'} of the newest release. ready: its installer is there; GitHub builds it in the first minutes."""
    with LOCK:
        if _last['found'] and not fresh and time.time() - _last['at'] < KEEP: return _last['found']
        request = urllib.request.Request((_TEST or 'https://api.github.com') + f'/repos/{REPO}/releases/latest', headers={'User-Agent': 'YourMediaDashboard', 'Accept': 'application/vnd.github+json'})
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as reply: body = json.loads(reply.read(4 << 20))
            version = '.'.join(map(str, numbers(body['tag_name'])))
            ready = any(a.get('name') == 'YourMediaDashboardSetup.exe' and a.get('state') == 'uploaded' for a in body.get('assets') or [])
        except urllib.error.HTTPError as error: raise ValueError(f'GitHub can’t answer right now ({error.code}). Try again in an hour.')
        except OSError: raise ValueError('Could not reach GitHub from this PC. Check its internet connection.')
        except (ValueError, KeyError, TypeError, AttributeError): raise ValueError('GitHub gave an answer this version doesn’t understand.')
        _last.update(at=time.time(), found={'version': version, 'ready': ready}); return _last['found']


def look(have, fresh=False):
    found = newest(fresh); return {'version': have, 'latest': found['version'], 'newer': numbers(found['version']) > numbers(have), 'ready': found['ready'], 'page': PAGE}
