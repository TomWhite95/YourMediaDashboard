"""The top of a guide, finished before the AI starts: the header, the banner and Import art are the same in every guide, and only the game's name differs.
Also what the AI is told about it, and about the icons it draws for the achievements."""
import html, re, unicodedata

import guides

LEFT_OUT = ('hero-reference.html', 'Hero Example 1.png', 'Hero Example 2.png')
SMALL = {'the', 'a', 'an', 'of', 'and', 'in', 'to', 'for', 'at', 'on'}


def code_for(title, used=()):
    """A short name for the guide, such as tpq, that no other guide of theirs has. Its ticks are filed under it, so it's never one that was used before."""
    plain = unicodedata.normalize('NFKD', str(title or '')).encode('ascii', 'ignore').decode().lower(); words = re.findall(r'[a-z0-9]+', plain) or ['guide']
    own = [w for w in words if w not in SMALL] or words; base = ''.join(w if w.isdigit() else w[0] for w in words)[:6]
    if len(base) < 3 or not base[0].isalpha(): base = re.sub(r'^\d+', '', ''.join(own))[:5] or 'guide'
    code, n = base, 2
    while code in used: code = f'{base}{n}'; n += 1
    return code


def page(title, code):
    """hero-reference.html, set up for one game and without what's only there to explain it."""
    raw = guides.contents('hero-reference.html', guides.ROOT / 'shared' / 'hero-reference.html').decode('utf-8'); name = html.escape(guides.one_line(title, 150), quote=True)
    def once(pattern, new, flags=0):
        nonlocal raw
        raw, n = re.subn(pattern, lambda m: new, raw, count=1, flags=flags)
        if n != 1: raise ValueError('The banner couldn’t be prepared: ' + pattern[:40])
    once(r'<html lang="en" data-code="code" data-game="Game Name" data-file="code-hero\.html">', f'<html lang="en" data-code="{code}" data-game="{name}" data-file="{code}-tracker.html">')
    once(r'<title>[^<]*</title>', f'<title>{name}</title>')
    once(r'\n<!--\s*\n?\s*Hero reference for Stage 1.*?-->', '', re.S)
    once(r'\n  /\* Reference-only guides.*?(?=\n\n|\n  /\*|\n</style>)', '', re.S)
    once(r'\n<p class="note">.*?</p>', '', re.S)
    once(r'<div class="crumb">Game Name / <b>Current View</b></div>', f'<div class="crumb">{name} / <b>Current View</b></div>')
    once(r'<section class="hero" aria-label="Game Name">', f'<section class="hero" aria-label="{name}">')
    once(r'<span class="hero-name">Game Name</span>', f'<span class="hero-name">{name}</span>')
    return raw.encode('utf-8')


def about(code, file):
    return f'''## Stage 1 is done

`{file}` in this pack is finished for this game: the header, the banner, the colours and the whole Import art feature. **Skip Stage 1.** Don’t design it, build it, render it or test it again, and don’t send it to me. Start with Stage 2.

- The game code is `{code}` and the storage key is `{code}-tracker-v1`. Use them everywhere.
- Stage 4 copies the header, the banner and Import art from that file word for word. Do that with a script when you can run code, instead of typing them out. Put the name of the first view in the crumb.
- `hero-reference.html` and the two example pictures were left out on purpose. Where another file mentions one of them, use `{file}`. The colours, the type and the dark mode rules in `01_Design_the_Hero.md` still hold for the rest of the page.
- **Everything below the banner is still yours to design for this game.** Give it a look and an idea of its own, that fits this game and no other.

'''


ICONS = '''
## An icon for every achievement

Draw one small icon of your own for each achievement, in one style that suits this game. My overlay shows it in the pop-up when I earn it.

- **Your own drawings.** Not Steam’s icons, not a logo, and not a character or a picture that belongs to somebody else.
- **SVG, as small as you can:** about 500 characters each at most. `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>`, a few simple shapes, plain `#hex` colours. It has to be clear at 48 pixels, on light and on dark. No text, gradients, filters, scripts, styles, `currentColor`, or links to anything outside the icon.
- **All of them in one block**, once, just before the tracker’s main script, under the exact IDs of the achievements. Use single quotes inside each SVG:

```html
<script type="application/json" id="achievement-icons" data-guide>{"v":1,"icons":{"[code]-ach-0001-iconunlocked":"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>…</svg>","secret-iconlocked":"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>…</svg>"}}</script>
```

- **One drawing, two looks.** Don’t draw a second one for what isn’t earned yet: show the same one in grey and fainter. A secret achievement shows `secret-iconlocked`, one padlock for all of them, until it’s earned or I reveal it.
- On the achievement’s card, show it as an `<img alt="">` made from that block, never as SVG in the page itself, or dark mode changes its colours. Give it `data-icon="[ID]-iconlocked"` or `data-icon="[ID]-iconunlocked"`, whichever it is now. The guide’s own pop-up shows it too.
- Check with code that every achievement has one, that each is valid XML, and that they really show. Say in your final message how many KB the block is.
'''


def into(extra, saves, title, code, ai):
    """The choices and the files of a pack, with the finished banner in it."""
    zip_ = guides.AIS.get(ai, guides.AIS['other'])['zip']; file = f'{code}-hero.html'
    return add(extra, about(code, file)) + ICONS, {file + ('' if zip_ else '.txt'): page(title, code), **saves}


HEAD = '# My choices for this guide\n\nRead this after Project_Instructions.txt. Where it differs from any other file here, this file wins. Everything it does not mention stays exactly as the other files say.\n\n'


def add(extra, text): return HEAD + text + (extra[len(HEAD):] if extra.startswith(HEAD) else extra)


def has(saves): return any(re.fullmatch(r'[a-z0-9-]+-hero\.html(\.txt)?', n) for n in saves or {})


# For another version of a guide that has a look of its own already.
AGAIN = ICONS.replace('## An icon for every achievement\n', '## An icon for every achievement\n\nIf the guide has an `achievement-icons` block already, keep every icon that still fits, and only draw what is new or changed.\n', 1)

# For a finished guide that only learns to read a save: nothing about the page itself changes.
ADDED = """

## One more addition: an icon for every achievement

This guide has no icons yet. My overlay shows them in the pop-up when I earn something, so add them too. This is the third and last thing that may differ from the original. **The page itself stays as it is**: don’t show the icons in it.
""" + ICONS.split("Draw one small icon of your own", 1)[1].join(("\nDraw one small icon of your own", "")).split("- **One drawing, two looks.**")[0].replace(',"secret-iconlocked":"<svg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 48 48\'>…</svg>"', '') + "- Use the IDs the guide has. Check with code that every achievement has one and that each is valid XML.\n"


def needs_icons(raw): return b'achievement-icons' not in raw and b'-iconunlocked' not in raw


# With a save or a map to read: what should tick by itself is the owner's to say, before anything is built.
ASK = '''## Ask me one thing first

**This is the one time you stop and ask me something.** It goes before every rule elsewhere that says not to ask, and it comes before you make anything. In your first reply, read what is known about my save further on, and show me in plain, short words:

1. **Ticks by itself.** My saves showed it, or it’s clear from its name in the save or from the map.
2. **Probably ticks by itself.** Your best guess, with the reason in a few words.
3. **You’d tick this by hand.** Worth having, but the save doesn’t seem to show it.

- Put things that belong together on one line, such as “All five bosses” or “Fishbones, a count for each level”. Number the lines straight through, 25 at most.
- No spoilers: what I haven’t done yet gets a name that gives nothing away.
- No names out of the save, no code and no points yet.
- End with: “Which of these do you want in your guide? Say all, or give me the numbers to leave out. Anything you want to add?” Then stop, and wait for my answer.

After my answer, build everything without asking anything else. What I leave out doesn’t become an achievement. What I want goes in, also when the guide type would leave it out. A guess I said yes to goes in the map, even where a rule says never to guess, and your final message names it as a guess.

'''
