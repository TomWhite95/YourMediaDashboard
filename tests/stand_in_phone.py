"""Stands in for the phone link's helper: the same lines, without Tailscale. Files in its folder say when "someone" has signed in."""
import argparse, json, sys, threading, time
from pathlib import Path
ap = argparse.ArgumentParser()
for name in ('-dir', '-name', '-to'): ap.add_argument(name, required=True)
args = ap.parse_args(); folder = Path(args.dir); word = []
say = lambda **event: print(json.dumps(event), flush=True)
def listen():
    for line in sys.stdin:
        word.append(line.strip()); break
    word.append('stop')
threading.Thread(target=listen, daemon=True).start()
(folder / 'door').write_text(args.to); (folder / 'name').write_text(args.name); shown = None
while not word:
    has = lambda name: (folder / name).exists()
    now = (dict(state='login', url='https://login.tailscale.com/a/test') if not has('signed') else dict(state='enable', url='https://login.tailscale.com/f/funnel?node=test') if not has('allowed')
           else dict(state='ready', address=f'https://{args.name}.tail-test.ts.net', expires=1900000000))
    if has('crash'): (folder / 'crash').unlink(); sys.exit(3)
    if has('odd'): (folder / 'odd').unlink(); print('not json'); say(state='enable', url='file:///etc/passwd'); say(state='ready', address='https://evil.example/"><script>'); time.sleep(.5); shown = None
    if now != shown: say(state='starting') if shown is None else None; say(**now); shown = now
    time.sleep(.05)
if word[0] == 'forget': (folder / 'signed').unlink(missing_ok=True); say(state='gone')
