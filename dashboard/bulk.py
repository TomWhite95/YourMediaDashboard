"""Guides for many Steam games at once, by the rules in noai.py. app.py keeps the queue; this makes one guide.

A guide made here carries a mark, so it can be made again in another style. Changing it in Build without AI takes the mark away,
and it is then left alone, like every guide that somebody else made.
"""
import base64, json, re
from datetime import datetime, timezone

import guides, noai, steam

FEW = 3  # below this a style has found next to nothing in a list


def choices(d, usual):
    kind, voice = d.get('type'), d.get('voice')
    return {'type': kind if kind in guides.TYPES else usual.get('type', 'creators-vision'), 'voice': voice if voice in noai.VOICES else 'neutral',
            'online': d.get('online') is True, 'art': d.get('art') is not False}


def pick(rows, how):
    """The rows with the right ones ticked, and whether the style had to be widened. A game with hardly any story achievements still gets a guide."""
    wanted = [how['type'], *(k for k in ('creators-vision', 'completionist', 'sandbox') if k != how['type'])]
    for kind in wanted:
        noai.sort(rows, kind, how['online'])
        if sum(r['on'] for r in rows) >= min(FEW, len(rows)): return rows, kind != how['type']
    for r in rows: r['on'] = True; r['why'] = ''
    return rows, True


def make(appid, title, how, code=''):
    rows, wider = pick(noai.from_steam(steam.achievements(appid)), how)
    return {**noai.page(title, rows, how['type'], how['voice'], appid=appid, platform='PC (Steam)', code=code, bulk=True), 'wider': wider}


def ours(raw):
    """Its code if it was made here and nobody changed it since, or ''."""
    found = re.search(rb'<script\b[^>]*\bid="guide-data"[^>]*>(.*?)</script>', raw, re.S); code = re.search(rb'<html\b[^>]*\bdata-code="(own-[a-z0-9-]{1,80})"', raw[:4000])
    try: return code.group(1).decode() if found and code and json.loads(found.group(1)).get('bulk') is True else ''
    except (ValueError, AttributeError): return ''


def art(appid):
    """Steam's own wallpaper and logo for a game, ready for a guide's artwork slot. None without either."""
    kind = lambda raw: 'jpeg' if raw[:2] == b'\xff\xd8' else 'png' if raw[:4] == b'\x89PNG' else 'webp'
    found = {k: f'data:image/{kind(raw)};base64,{base64.b64encode(raw).decode()}' for k, raw in steam.banner(appid).items() if raw}
    return {'savedAt': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'), **found} if found else None
