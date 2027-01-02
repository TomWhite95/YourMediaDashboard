"""Guide builder mode in a guide that's finished: nothing on the screen, and no alerts. When somebody opens their overlay, the guide itself asks about
what their save points at, once, and what they say yes to counts by itself from then on. Ticking something in the guide by hand is an answer as well."""
import time

import catalogue as C, checklist, guidemake, matching
import builder as B

GROW = lambda item: []   # set when the dashboard starts: puts what was found out into the guide, and says which achievements that gave


def on(item):
    d = B.load(item); return bool(d and d['on'] and d.get('keep'))


def turn(item, yes):
    d = B.load(item)
    if not d: raise ValueError('This guide wasn’t made with the guide builder. Open guide builder mode from its options.')
    B.change(item, on=bool(yes), keep=bool(yes), later=[]); B.WAKE()


def wanted(item, w):
    """The things the guide still can't see by itself. None when that isn't known, so everything is."""
    made = guidemake.load(item)
    if not made: return None
    out = set()
    for r in made['rows']:
        for i in guidemake.ids_in(r.get('needs')) if r.get('needs') is not None and not r.get('out') else ():
            if (w['facts'].get(i) or w['counts'].get(i) or {}).get('v') != 'proven': out.add(i)
    return out


def asks(item):
    """[{'id', 'name', 'n', 'say', 'count'}]: what the newest save points at and nobody has answered yet."""
    d = B.load(item); c = C.load(item)
    if not d or not c or len(d['saves']) < 2: return []
    last = B.event_end(d, d['saves'][-1]['n'])
    if any(r.get('auto') and r['to'] and B.event_end(d, r['to']) == last for r in d['reports']): return []
    w = matching.work(item, d); only = wanted(item, w); here = {C.of_report(c, r) for r in d['reports'] if r['to'] and B.event_end(d, r['to']) == last}
    return [{'id': x['id'], 'name': c['facts'][x['id']]['name'], 'n': x['n'], 'say': x['say'], 'count': c['facts'][x['id']]['kind'] == 'number'} for x in checklist.hints(item, d, c, w, bool(B.skipped(d, item)[1]))['ask'] if x['id'] not in here and (only is None or x['id'] in only)][:6]


def thing(c, i, n=1):
    f = c['facts'][i]; k = f['kind']; return {'kind': 'mission' if k == 'story' else 'found' if k == 'collect' else 'other', 'what': f['name'][:60] if k == 'number' else '' if k in ('story', 'collect') else {'side': 'Side mission', 'challenge': 'Challenge', 'build': 'Upgrade', 'online': 'Online'}[k], 'detail': '' if k == 'number' else f['name'][:150], 'many': n if k == 'number' else 1, 'fact': i}


def yes(item, i, n):
    """It's right. {'grown': [titles that count by themselves from now on], 'proven'}"""
    c = C.load(item)
    if not c or i not in c['facts']: raise ValueError('That one isn’t there any more.')
    B.happened(item, [thing(c, i, n if type(n) is int and 0 < n < 1000 else 1)], covers=True, agreed=True); d = B.need(item); w = matching.work(item, d)
    return {'grown': GROW(item), 'once': c['facts'][i]['kind'] != 'number', 'proven': (w['facts'].get(i) or w['counts'].get(i) or {}).get('v') == 'proven'}


def ticked(item, titles):
    """Somebody ticked these in the guide by hand, so it happened: in the save that was just made, or else in the next one."""
    d = B.load(item); c = C.load(item); made = guidemake.load(item)
    if not d or not c or not made or not d['saves']: return
    w = matching.work(item, d); now, later = [], []; last = B.event_end(d, d['saves'][-1]['n']); told = any(r['to'] and B.event_end(d, r['to']) == last for r in d['reports'] if r['kind'] == 'start')
    for r in made['rows']:
        i = r.get('needs')
        if r['title'] not in titles or not isinstance(i, str) or i not in c['facts'] or w['facts'].get(i, {}).get('v') == 'proven': continue
        there = checklist.on_now(w, i); (now if not told and (there or there is None and time.time() - d['saves'][-1]['at'] < 600) else later).append(i)
    if now: B.happened(item, [thing(c, i) for i in now], covers=True, agreed=all(checklist.on_now(w, i) for i in now)); GROW(item)
    if later: B.change(item, later=[*(d.get('later') or []), *[[i, last] for i in later]][-20:])


def saved(item):
    """A new save came in: what was ticked just before it belongs to it."""
    d = B.load(item); c = C.load(item)
    if not d or not d.get('keep') or not d.get('later') or not c: return
    w = matching.work(item, d); now = [i for i, _ in d['later'] if i in c['facts'] and checklist.on_now(w, i) is not False]; B.change(item, later=[])
    if now: B.happened(item, [thing(c, i) for i in dict.fromkeys(now)], covers=True); GROW(item)
