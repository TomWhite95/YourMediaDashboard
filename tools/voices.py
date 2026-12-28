#!/usr/bin/env python3
"""Voices, for whoever looks after them.

  python tools/voices.py                 look at every file in voices/ and write voices/list.json from the checked ones
  python tools/voices.py from-issue 52   turn a voice shared as issue 52 into a file, not checked yet
  python tools/voices.py checked NAME…   mark files as read and approved ("all" for every one), then write the list

Only a voice with "checked: yes" in its file is ever offered in the dashboard. Read all of it before you say yes.
"""
import json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'dashboard'))
import sharing, voices

FOLDER = ROOT / 'voices'
# The headings of the form people fill in: .github/ISSUE_TEMPLATE/share-a-voice.yml
HEADINGS = {'name of the voice': 'name', 'in one line': 'short', 'made by': 'by', 'how it writes titles': 'titles', 'how it writes pop-ups': 'popups', 'lines for the story': 'story', 'lines for beating a boss': 'boss', 'lines for side quests': 'side', 'lines for challenges': 'challenge',
            'lines for collectibles': 'collect', 'lines for levelling up': 'build', 'lines for playing online': 'online', 'line for finishing the game': 'win'}


def approved(raw): return str(raw.get('checked', '')).strip().lower() == 'yes'


def everything():
    out = {}
    for path in sorted(FOLDER.glob('*.txt')):
        raw = voices.parse(path.read_text(encoding='utf-8'))
        try: voice = voices.check(raw)
        except ValueError as error: raise ValueError(f'{path.name}: {error}')
        if voices.slug(voice['name']) != path.stem: raise ValueError(f'{path.name}: call the file {voices.slug(voice["name"])}.txt')
        out[path] = (voice, approved(raw))
    return out


def text(): return json.dumps({'v': 1, 'voices': [v for v, ok in everything().values() if ok]}, ensure_ascii=False, indent=1) + '\n'


def from_issue(body):
    """The answers in the form, as a voice."""
    parts = re.split(r'^### +(.+?)\s*$', body.replace('\r', ''), flags=re.M); out = {'lines': {}}
    for head, answer in zip(parts[1::2], parts[2::2]):
        key = HEADINGS.get(head.strip().lower()); answer = '' if answer.strip() == '_No response_' else answer.strip()
        if key in voices.LIMITS: out[key] = ' '.join(answer.split())
        elif key: out['lines'][key] = [re.sub(r'^[-*•]\s+', '', r.strip()) for r in answer.splitlines() if r.strip()]
    return voices.check(out)


def main(args):
    if args[:1] == ['from-issue']:
        with urllib.request.urlopen(f'https://api.github.com/repos/{sharing.REPO}/issues/{int(args[1])}', timeout=30) as r: voice = from_issue(json.load(r)['body'] or '')
        path = FOLDER / (voices.slug(voice['name']) + '.txt')
        if path.exists(): raise ValueError(f'{path.name} is there already.')
        path.write_text(f'# Shared in issue {int(args[1])}\nchecked: no\n' + voices.write(voice), encoding='utf-8'); print('Written:', path.name, '(not checked yet)')
    elif args[:1] == ['checked']:
        for path in FOLDER.glob('*.txt') if args[1:] == ['all'] else [FOLDER / (Path(a).stem + '.txt') for a in args[1:]]:
            now = re.sub(r'^checked:.*\n', '', path.read_text(encoding='utf-8'), flags=re.M); path.write_text(re.sub(r'^(?=name:)', 'checked: yes\n', now, count=1, flags=re.M), encoding='utf-8'); print('Checked:', path.stem)
    (FOLDER / 'list.json').write_text(text(), encoding='utf-8')
    for path, (voice, ok) in everything().items(): print('  offered    ' if ok else '  not checked', voice['name'], f'({sum(map(len, voice["lines"].values()))} lines)')


if __name__ == '__main__':
    try: main(sys.argv[1:])
    except ValueError as error: sys.exit(str(error))
