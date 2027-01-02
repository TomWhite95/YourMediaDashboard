"""Builds a guide without any AI: rules, word lists and arithmetic, all on this PC.

  read_list()         a pasted list of achievements, in the shapes people copy them from websites
  read_walkthrough()  a pasted walkthrough: finds its chapters, bosses, side quests and collectibles
  sort()              what goes in for each guide type, and why something was left out
  share()             exactly 1000 G, by importance or in proportion to the official points
  page()              the finished tracker, from the same header, hero and artwork code the AI guides use

Rules can be wrong, so every result goes back to the person to check before anything is built.
"""
import html, json, re, unicodedata

import guides, packs
from steam import plain, tidy_name

KINDS = {'story': 'Story', 'side': 'Side content', 'challenge': 'Challenges', 'collect': 'Collectibles', 'build': 'Levelling and upgrades', 'online': 'Online'}
MOST = 1500
VOICES = ('neutral', 'creators-vision', 'epic')


def line(value, limit):
    text = ''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in str(value or ''))
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(' ', 1)[0].rstrip(' ,;:-') + '…'


# ---------------------------------------------------------------- what kind of thing is it?

WORDS = [(kind, re.compile(pattern, re.I)) for kind, pattern in (
    ('online', r'\bonline\b|multi-?player|\bco-?op|matchmaking|ranked (?:match|game)|leaderboard|\bpvp\b|\bversus match|other players|another player|with a friend|with friends|public match|\bguild\b|private match'),
    ('challenge', r'difficult|\bon (?:hard|normal|expert|nightmare|insane|legendary|veteran|very hard)\b|hardcore|permadeath|without (?:dying|taking|being|using|getting|losing|killing|alerting)|no (?:damage|deaths?|hits?)\b|speed ?run|\b(?:under|within|less than|in) (?:under |less than )?(?:\d+|\w+) (?:min|sec|hour)|\b(?:second|another|third) play ?through|flawless|perfect(?:ly)?\b|[sa]\+? rank|\bgold medal|all medals|new game ?(?:\+|plus)|\bng\+|combo|in a (?:row|single)|at once|simultaneous|untouched|undetected'),
    ('collect', r'\b(?:light|open|destroy|visit|solve|activate|climb|scan|break|ring|repair|clear) (?:\w+ ){0,1}?(?:all|every|each)\b|\bcollect(?:ed|ible|ibles|or)?\b|\b(?:find|found|discover|gather|pick up|get|obtain|unlock|locate|read|hear|see|catch|photograph|own) (?:\w+ ){0,2}?(?:all|every|each|\d{2,})\b|\bhidden (?:items?|objects?|packages?)|\brelics?\b|\bartifacts?\b|\btreasures?\b|\bjournals?\b|\baudio ?logs?\b|\bfeathers?\b|\btrinkets?\b|\bdocuments?\b|\bfigurines?\b|\bpostcards?\b|\bcodex\b|\bintel\b|\bmemorabilia\b'),
    ('build', r'\blevel (?:up|\d+)|\breach (?:character )?(?:level|rank) \d|\bmax(?:imum|ed)?(?: out)?\b|\bupgrad|\bskills?\b|\bperks?\b|\btalents?\b|\babilit(?:y|ies)\b|\bcraft|\bpurchase|\bbuy\b|\bbought\b|\bspend\b|\bspent\b|\bearn (?:a total of )?[\d,.]+|\baccumulate|\bequip|\bkill (?:a total of )?[\d,]{2,}|\bplay for\b|\bhours?\b'),
    ('side', r'\bside[- ]?(?:quest|mission|job|stor)|\boptional\b|\bbount(?:y|ies)\b|\bcontracts?\b|\bhunts?\b|\braces?\b|\barena\b|\bmini-?games?\b|\bfish|\bgambl|\bpoker\b|\bpuzzle|\bchallenge|\bsecret\b|\beaster egg|\bpet\b|\bdance|\bromance'),
    ('story', r'\bchapter\b|\bact (?:\d|[ivx]+|one|two|three|four|five)\b|\bprologue|\bepilogue|\bepisode\b|\bmission\b|\bstory\b|\bcampaign\b|\bmain quest|\bthe game\b|\bending\b|\bcredits\b|\bdefeat|\bescape|\breach\b|\barrive|\bsurvive|\brescue|\bcomplete\b|\bfinish|\bbeat\b|\bboss\b|\bleave\b|\bmeet\b|\bstop\b'))]
WIN = re.compile(r'\b(?:complete|finish|beat|clear|end|win)(?:ed)? (?:the )?(?:entire |whole |main |single[- ]player )*(?:game|story|storyline|campaign|main quest|adventure)\b|\bcredits\b|\bfinal boss\b|\bthe end\b', re.I)
RIVAL = re.compile(r'\b(?:side|sided) with\b|\bjoin(?:ed)? (?:the|forces)|\bally with\b|\bbetray|\bspared?\b|\bchoose\b|\bchose\b|\bromance|\b(?:good|bad|true|secret|best|worst|alternat\w+|different|second|third|other|evil|neutral|[a-e]) ending|\bending [a-e\d]\b|\bbecome the\b|\binstead of\b', re.I)
AGAIN = re.compile(r'new game ?(?:\+|plus)|\bng\+|second (?:play|time)|another play|play(?:ed)? (?:it |the game )?(?:again|twice)|\ball (?:the )?(?:endings|difficult\w+|routes|characters|classes)|\bevery ending|\bevery difficulty|\bon (?:hard|expert|nightmare|insane|legendary|veteran|very hard)\b|hardcore|permadeath|speed ?run', re.I)


MODES = r'very hard|hard(?:est|er)?|hardcore|expert|nightmare|insane|insanity|legendary|veteran|extreme|brutal|master|realistic|merciless|impossible|permadeath|iron ?man|survivor|hell|torment|heroic|very difficult|maximum|highest'
HARD = re.compile(rf'\b(?:on|in|at|with) (?:the |a )?(?:{MODES})\b|\b(?:{MODES}) (?:mode|difficulty|setting|run|playthrough)\b|\bhardcore\b|\bpermadeath\b', re.I)
# "On Normal or higher", "on any difficulty": still the ordinary ending.
ORDINARY = re.compile(r'\b(?:on|in|at) (?:the )?(?:any|every|either|easy|easiest|normal|standard|casual|story|medium|lowest|default)\b(?: (?:difficulty|mode|setting|level))*(?:,? (?:or|and) (?:higher|above|harder|up|better))?(?: (?:difficulty|mode|setting|level))*|\bregardless of (?:the )?difficulty\b', re.I)
FOES = r'enem(?:y|ies)|foes?|guards?|soldiers?|troops?|monsters?|zombies?|bandits?|creatures?|demons?|opponents?|kills?|hostiles?|minions?|infected|undead|skeletons?|goblins?|orcs?|wolves|aliens?|robots?|bosses|players?|npcs?|people|animals?|targets?|raiders?|pirates?|cops?|thugs?|henchmen|grunts?|spiders?|rats?|dragons?|vampires?|ghosts?|mutants?|humans?|nazis?|mercenar(?:y|ies)|elites?'
WORDED = r'an?(?: total of)? (?:hundred|thousand|million|dozen|couple)|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|dozens?'
SLAY = r'(?:defeat|kill|slay|slain|eliminat|destroy|beat|take (?:down|out)|dispatch|murder|execut|assassinat|headshot|shoot|vanquish|neutrali[sz]|knock out|wipe out|get|score|earn|rack up)(?:e?d|en|ing)?'
# A number of enemies is a total to reach, whatever the number is. A boss with a number in its name ("Agent 47", "Unit 01") is not.
TOTAL = re.compile(rf'\b{SLAY} (?:(?:a )?(?:total|sum) of |at least |over |more than |up to |another |any )?(?:\d[\d,.]*[km]?\+? (?:of )?(?!(?:g|gs|gamerscore|points?|coins?|gold|times?|xp|%)\b)(?=[^\W\d_])(?!(?:medals?|stars?|trophies|achievements?)\b)|(?:{WORDED}) (?:[\w-]+ ){{0,3}}?(?:{FOES})\b)|\b(?:\d[\d,.]*|{WORDED}) (?:[\w-]+ ){{0,3}}?(?:kills|(?:{FOES}) (?:killed|defeated|slain|destroyed|eliminated))\b', re.I)
# "Defeat an enemy with a rock" is anyone at all; "Kill the Hollow King" is someone.
ANYONE = re.compile(rf'\b{SLAY} (?:(?:an?|any|another|some|many|your first) )?(?:[\w-]+ ){{0,2}}?(?:{FOES})\b(?! (?:king|queen|lord|leader|captain|boss|general|commander|chief|god|mother|prince))', re.I)
NAMED_FOE = re.compile(r'\b[Kk]ill(?:ed)? (?:the )?[A-Z\d]|\b[Ss]l(?:ay|ain) (?:the )?[A-Z\d]')
FIGHT = re.compile(rf'\b(?:defeat|kill|slay|slain|eliminat|destroy|beat|take (?:down|out)|dispatch|murder|execut|assassinat|headshot|shoot|vanquish|neutrali[sz]|knock out|wipe out)|\b(?:{FOES})\b', re.I)
# A trophy for having all the others adds nothing of its own.
REST = re.compile(r'\bplatinum trophy\b|\b(?:unlock|earn|collect|obtain|get|acquire|win|achieve|receive|gain)\w* (?:absolutely )?(?:all|every|each|the)(?: of)?(?: the| your)?(?: (?:other|remaining|rest of the|base[- ]?game|main[- ]?game|bronze|silver|gold|and|,))* ?(?:trophies|trophy|achievements?)\b', re.I)


def ending(title, about=''):
    """Does it stand for finishing the game? 'plain', 'hard' (a difficulty), 'feat' (a speedrun, New Game+, no deaths…), 'rival', or ''."""
    said = about or title
    if not WIN.search(said): return ''
    said = ORDINARY.sub(' ', f'{said}. {title}')
    if HARD.search(said): return 'hard'
    if AGAIN.search(said) or next(p for k, p in WORDS if k == 'challenge').search(said): return 'feat'
    return 'rival' if RIVAL.search(said) else 'plain'


def total(title, about=''): said = about or title; return bool(TOTAL.search(said) and FIGHT.search(said))


def the_rest(title, about=''):
    said = about or title
    if re.fullmatch(r'(?:the )?platinum(?: trophy)?', title.strip(), re.I) and not re.search(r'\bplatinum (?:medal|rank)', about, re.I): return True
    m = REST.search(said)
    # "Get all gold trophies in the race cups" is something in the game. "Unlock all other trophies" isn't.
    return bool(m and (re.search(r'other|remaining|rest of|platinum', m.group(), re.I) or re.match(r'\s*(?:$|[.!,(]|(?:in|for|of|from) (?:the |this )?(?:game|base|main)\b|available|needed|required|to unlock)', said[m.end():], re.I)))



def kind_of(title, about='', hidden=False):
    if any(p.search(f'{title}. {about}') for k, p in WORDS if k == 'online'): return 'online'
    if the_rest(title, about): return 'challenge'
    end = ending(title, about)
    if end: return 'story' if end in ('plain', 'rival') else 'challenge'
    # The description says what to do; a title is often a joke, so it only decides when there is nothing else.
    for source in ((about, title) if about else (title,)):
        for kind, pattern in WORDS:
            if kind == 'collect' and total(source): return 'build'
            if kind == 'story' and ANYONE.search(source): return 'side'
            if pattern.search(source): return kind
    return 'story' if hidden and not about or NAMED_FOE.search(about or title) else 'side'


def row(title, about='', kind='', **more):
    title, about = line(title, 90), line(about, 180)
    kind = kind if kind in KINDS else kind_of(title, about, more.get('hidden', False))
    return {'title': title, 'desc': about, 'kind': kind, 'worth': 2, 'on': True, 'why': '',
            'id': '', 'parts': [], 'missable': False, 'hidden': False, 'api': '', 'ref': '', 'official': None, 'win': kind == 'story' and ending(title, about) == 'plain', **more}


# ---------------------------------------------------------------- official lists

def from_steam(rows):
    """Steam gives no order. The ones most players have come earliest in nearly every game, so that is the best guess."""
    out = [row(r['name'], r['description'], api=r['api'], ref=r['api'], hidden=r['hidden'], percent=r['percent']) for r in rows]
    return sorted(out, key=lambda r: -(r['percent'] if r['percent'] is not None else 50))


def from_retro(rows):
    """RetroAchievements marks its own story and missable ones, and has an order."""
    out = []
    for a in sorted(rows, key=lambda a: (a['order'], a['id'])):
        end = ending(a['title'], a['about'])
        kind = 'story' if a['type'] in ('progression', 'win_condition') and end not in ('hard', 'feat') and not total(a['title'], a['about']) else ''
        out.append(row(a['title'], a['about'], kind, api=str(a['id']), ref=str(a['id']), official=a['points'], missable=a['type'] == 'missable', **({'win': True} if kind and a['type'] == 'win_condition' else {})))
    return out


# ---------------------------------------------------------------- a pasted list

G = r'(\d{1,4})\s*(?:G|GS|gamerscore|pts|points)\b'
NOISE = re.compile(r'^(?:[\d,.()\s]+|\d+(?:\.\d+)?\s?%.*|(?:un)?locked\b.*|won\b.*|earned\b.*|rar(?:e|ity)\b.*|common\b.*|uncommon\b.*|epic\b.*|(?:\d+ )?(?:guides?|solutions?|comments?)\b.*|achievement icon|image|secret achievement|offline game mode.*|single player\W*|share|show more|sort by.*|[\W_]+)$', re.I)


def read_list(text):
    lines = [x.strip() for x in str(text or '')[:2_000_000].replace('\r', '').split('\n')]
    if sum('\t' in x for x in lines) >= max(2, .5 * sum(bool(x) for x in lines)):  # copied out of a table or spreadsheet
        out = []
        for x in lines:
            cells = [c.strip() for c in x.split('\t') if c.strip()]
            words = [c for c in cells if not re.fullmatch(rf'{G}|[\d,.%]+', c, re.I)]
            points = next((int(m.group(1)) for c in cells if (m := re.fullmatch(rf'{G}|(\d{{1,4}})', c, re.I)) and m.group(1)), None) or next((int(c) for c in reversed(cells) if re.fullmatch(r'\d{1,4}', c)), None)
            if words and not re.fullmatch(r'(?:title|name|achievement|trophy)s?', words[0], re.I): out.append((words[0], words[1] if len(words) > 1 else '', points))
        return finish(out)
    lines = [re.sub(r'^(?:[-*•▪◦]|\[\s?[x✓]?\]|\d{1,3}[.)])\s+', '', x) for x in lines]
    lines = [re.sub(r'^[\d,.]+ \((\d{1,4})\)$', r'\1G', x) for x in lines]  # "1,234 (20)", as one well-known site shows it
    alone = lambda x: re.fullmatch(rf'\(?{G}\)?', x, re.I)
    kept = [x for x in lines if x and (alone(x) or not NOISE.match(x))]
    marks = [i for i, x in enumerate(kept) if alone(x)]
    out = []
    if len(marks) >= 2:  # the points stand on a line of their own: before, between or after the words
        before, after = marks[0], len(kept) - 1 - marks[-1]
        for n, i in enumerate(marks):
            points = int(alone(kept[i]).group(1)); nearest = kept[(marks[n - 1] + 1 if n else 0):i]; following = kept[i + 1:(marks[n + 1] if n + 1 < len(marks) else len(kept))]
            if before == 0: words = following[:2]
            elif after == 0: words = nearest[-2:]
            else: words = nearest[-1:] + (following[:1] if n + 1 == len(marks) or len(following) > 1 else [])
            if words: out.append((words[0], words[1] if len(words) > 1 else '', points))
        return finish(out)
    joined = 0
    for x in kept:
        points = re.search(rf'[\s(\[–—-]*{G}[)\]]*', x, re.I); value = int(points.group(1)) if points else None
        if points: x = (x[:points.start()] + ' - ' + x[points.end():]).strip(' -–—:|')
        bits = [b.strip(' -–—:|') for b in re.split(r'\s+[-–—|]\s+|:\s+', x, maxsplit=1)]; joined += len(bits) > 1
        out.append((bits[0], re.sub(r'\s+-\s+$', '', bits[1]) if len(bits) > 1 else '', value))
    if joined < .5 * len(out):  # title on one line, what to do on the next
        groups = [g for g in ([y for y in part.split('\n') if y.strip()] for part in re.split(r'\n\s*\n', '\n'.join(x if not x or alone(x) or not NOISE.match(x) else '\x00' for x in lines).replace('\x00\n', '').replace('\x00', ''))) if g]
        if len(groups) > 1 and sum(len(g) in (2, 3) for g in groups) >= .6 * len(groups): return finish([(g[0], g[1] if len(g) > 1 else '', None) for g in groups])
        looks = lambda a, b: len(b) > len(a) and (b[-1:] == '.' or re.match(r'(?:complete|finish|beat|defeat|collect|find|kill|reach|win|get|earn|unlock|use|survive|escape|discover|upgrade|buy|craft|play|open|destroy|visit|talk|solve|obtain|perform)\b', b, re.I))
        pairs = list(zip(kept[::2], kept[1::2]))
        if len(kept) > 3 and len(kept) % 2 == 0 and sum(bool(looks(a, b)) for a, b in pairs) >= .6 * len(pairs): return finish([(a, b, None) for a, b in pairs])
    return finish(out)


def finish(found):
    out, seen = [], set()
    for title, about, points in found[:MOST]:
        title = line(re.sub(r'\s*\[\w+\]$', '', title), 90); key = plain(title)
        if not re.search(r'\w', title) or not key or (key, plain(about)) in seen: continue
        seen.add((key, plain(about))); out.append(row(title, about, official=points if points and points <= 2000 else None))
    return out


# ---------------------------------------------------------------- a pasted walkthrough

STEP = r'chapter|act|part|mission|level|stage|episode|world|quest|area|case|day|night|prologue|epilogue|scene|dungeon|region|zone|floor|sequence|memory|operation|interlude|finale|intermission'
NUMBER = r'(?:\d{1,3}(?:[.-]\d{1,2})*[a-z]?|[ivxl]{1,6}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
NAMED = re.compile(rf'^(?:{STEP})\b(?:\s*#?\s*{NUMBER}\b)?\s*(?:[:.–—-]\s*(.*))?$', re.I)
SKIP = re.compile(r'^(?:the )?(?:table of )?contents?$|^(?:introduction|intro|foreword|preface|overview|about(?: this| the)?.*|version(?: history| info.*)?|updates?|revision.*|history|changelog|copyright.*|legal.*|disclaimer|credits(?: and.*)?|thanks.*|special thanks|acknowledg\w+|contact.*|faqs?|frequently asked.*|controls?(?: .*)?|basics|game ?play(?: basics)?|tips.*|general (?:tips|info|strateg).*|hints.*|strateg(?:y|ies)|how to use.*|how to play|legend|key|notes?|links?|sources?|references|see also|navigation|comments?|related.*|system requirements|characters?|enem(?:y|ies)(?: list)?|bestiary|glossary|donat\w+|share.*|author.*|conclusion|closing.*|rating.*|review.*|walkthrough by.*|spoiler warning.*|(?!walkthrough$).*\b(?:walk ?through|guide|faq)\b.*)$', re.I)
HOLDER = re.compile(r'^(?:the |full |complete |game |main |story )*(walkthrough|story|main story|main (?:quests?|missions?)|story missions?|side[- ]?(?:quests?|missions?|jobs?|content|activities)|optional (?:content|quests?|missions?|bosses|areas?)|collectibles?(?: locations?| guide)?|hidden (?:items|objects|packages)|secrets?|extras?|achievements?|trophies|missables?|missable (?:items|achievements|trophies)|post[- ]?game|bosses|boss (?:guide|fights?)|upgrades?|weapons?|skills?|abilities|items?(?: list| locations?)?)(?: walkthrough| guide| list)?$', re.I)
THINGS = r'collectible|relic|artifact|treasure|journal|diary|note|letter|document|audio ?log|recording|tape|feather|trinket|figurine|statue|coin|gem|chest|page|scroll|photo(?:graph)?|postcard|key ?item|intel|emblem|medallion|token|orb|shard|skull|heart piece|poster|record|comic|magazine|badge|egg|mask|book|crate|cache|stash|toy|doll|card|fragment|crystal|plaque|totem|insignia|blueprint|recipe|map'
THING = re.compile(rf'^(?:(?:hidden|secret|optional|missable)\s+)?({THINGS})s?\s*(?:#|no\.?|number)?\s*\d{{1,3}}(?:\s*(?:/|of)\s*\d{{1,3}})?\s*(?:[:.)–—-]\s*(.*))?$', re.I)
TAKE = re.compile(rf'\b(?:collect|find|grab|pick up|take|get|loot|open|read|look for|there(?:’|\')?s|there is|contains?)\b.{{0,60}}\b(?:{THINGS})s?\b', re.I)
LOST = re.compile(r'\bmissable\b|point of no return|(?:can(?:no|\W?)t|unable to|won\W?t be able to) (?:go back|return|come back|get (?:it|this|these|them) later)|last chance|permanently (?:lost|missed)|before you leave|before leaving', re.I)
BULLET = re.compile(r'^(?:[-*•▪◦+»→]|\[\s?[xX✓]?\]|☐|□)\s+(.+)$')


EDIT = '\u2063'  # marks a heading that came from a wiki page, where the level is lost in copying
BACK = re.compile(rf'^(chapter|act|part|mission|level|stage|episode|world|sequence|prologue|epilogue|finale|interlude)\b\s*#?\s*({NUMBER}\b)?', re.I)
RANK = '=#*+~-_.'
COUNT = {w: n for n, w in enumerate('one two three four five six seven eight nine ten eleven twelve'.split(), 1)}


def number_of(text):
    """3, 'III' and 'three' are all 3."""
    text = str(text or '').lower()
    if text in COUNT: return COUNT[text]
    if m := re.match(r'\d+', text): return int(m.group())
    value = {'i': 1, 'v': 5, 'x': 10, 'l': 50}; total = 0
    if not text or set(text) - set(value): return 0
    for a, b in zip(text, text[1:] + ' '): total += -value[a] if value.get(b, 0) > value[a] else value[a]
    return total


def inside(step, look, holder, last):
    """Is this numbered chapter part of the side section above it, or the story going on? last: {'mission': 4}, the latest story numbers."""
    if look['number'] and holder['number']: return look['number'].startswith(holder['number'] + '.')
    if look['level'] and holder['level'] and not look['edit'] and not holder['edit']: return look['level'] > holder['level']
    word, count = step.group(1).lower(), number_of(step.group(2)); before = last.get(word, 0)
    if count and before and count > before: return False  # Chapter 4 after Chapter 3: the story carries on
    if look['rule'] and holder['rule'] and look['rule'] != holder['rule']: return RANK.find(look['rule']) > RANK.find(holder['rule'])
    return bool(count and before)  # counting starts again: Mission 1 under Side Missions


def titled(text):
    """Written like a name rather than a sentence."""
    words = re.findall(r"[^\W\d_][\w’']*", text)
    big = [w for w in words if len(w) > 3]
    return bool(words) and len(text) <= 70 and len(words) <= 11 and not re.search(r'[.,;!]$|\.\s', text) and sum(w[0].isupper() for w in big or words) >= .7 * len(big or words)


def tidy_heading(text):
    text = re.sub(r'\.{3,}.*$|\s*\[\s*(?:edit(?: source)?|[A-Z0-9_.-]{2,10})\s*\]\s*$|\s*\((?:edit|cont(?:inued|\W?d)?\.?)\)\s*$|^\[[A-Z0-9_.-]{2,10}\]\s*', '', text.strip(' \t|*=+#~_-–—:<>/\\'), flags=re.I).strip(' \t|*=+#~_-–—:')
    if text.isupper() and len(text) > 3: text = re.sub(r"[^\W\d_][^\W_’']*(?:[’'][^\W_]+)?", lambda m: m.group() if re.fullmatch('[IVXL]+', m.group()) and m.group() != 'I' else m.group().capitalize(), text); text = re.sub(r'(?<=[^\W\d_] )(?:Of|The|And|A|An|In|On|At|To|For|By|From|With)(?=\s)', lambda m: m.group() if re.fullmatch(rf'(?:.*[:.)–—-]\s+)?(?:(?:{STEP})\s+)?(?:[IVXL]+|{NUMBER})\s+', text[:m.start()], re.I) else m.group().lower(), text)
    return text


def headings(lines):
    """[(line number, title, how sure)] for lines that look like a heading."""
    rule = lambda i: 0 <= i < len(lines) and re.fullmatch(r'[\s=\-~_*#+|.<>/\\oO]{4,}', lines[i]) and not re.search(r'\w', lines[i].replace('_', '').replace('o', '').replace('O', ''))
    blank = lambda i: not (0 <= i < len(lines)) or not lines[i].strip()
    out, looks = [], {}
    for i, raw in enumerate(lines):
        text = raw.strip()
        if not text or rule(i) or re.search(r'\.{4,}|https?://', text) or len(text) > 110: continue
        mark = re.match(r'^#{1,5}\s+(.+?)\s*#*$|^={2,5}\s*([^=]+?)\s*={2,5}(?:\s*\[edit\])?$', text)
        clean = tidy_heading((mark.group(1) or mark.group(2) if mark else text).replace(EDIT, ''))
        if not re.search(r'[^\W\d_]{2}', clean) or len(clean) > 90: continue
        numbered = re.match(r'^(?:\d{1,2}(?:\.\d{1,2}){0,3}|[IVXL]{1,6})[.):]?\s+(?=[A-Z“"‘\'])', clean); bare = clean[numbered.end():] if numbered else clean
        framed = rule(i + 1) and not BULLET.match(text) and not re.search(r'[.!?]$', text); boxed = bool(re.fullmatch(r'[|*=+#~<\-]{1,4}\s*.+?\s*[|*=+#~>\-]{1,4}', text)) and rule(i - 1)
        shout = text.isupper() and len(re.findall(r'[A-Z]', text)) > 3 and len(clean) <= 60
        named = NAMED.match(bare) and not re.search(r'[.,;!?]$', bare) and len(bare) <= 80
        boss = re.match(r'^(?:mini-?|final |optional )?boss(?: fight| battle)?\s*[:–—-]\s*\S', bare, re.I) and len(bare) <= 70
        lone = blank(i - 1) and titled(bare) and not BULLET.match(text) and len(bare.split()) <= 8 and (blank(i + 1) or len(lines[i + 1].strip()) >= 60) and next((len(x.strip()) for x in lines[i + 1:i + 4] if x.strip()), 0) >= 45
        level = len(re.match(r'^[#=]+', text).group()) if mark else 0; ruler = next((c for x in (lines[i + 1] if framed else '', lines[i - 1] if boxed else '') for c in x.strip()[:1]), '')
        looks[i] = {'number': numbered.group().strip(' .):') if numbered else '', 'level': level, 'rule': ruler, 'edit': text.startswith('## ') and text.endswith(EDIT)}
        if mark or framed or boxed or shout or named or boss or numbered and titled(bare) and blank(i - 1) or lone or HOLDER.match(bare) and (blank(i - 1) or titled(bare) and re.search(r'\bside|optional|collectib|\bmain\b|\bstory\b', bare, re.I)) or SKIP.match(bare) and blank(i - 1) and titled(bare):
            out.append((i, bare if numbered else clean, looks[i]))
    return out


def name_below(body):
    """The name of a level when it's on the line under the number: LEVEL 1, then La Roca."""
    first = next((x.strip() for x in body if x.strip()), '')
    ok = first and len(first) <= 45 and len(first.split()) <= 6 and titled(first) and not BULLET.match(first) and not re.search(r'[:.!?]$|\d{2,}|^(?:boss|side|optional|collectible|objective|goal|tip|note|hint|items?|enemies)\b', first, re.I) and not THING.match(first)
    return first if ok else ''


def boss_in(said):
    """Boss: Le Rauxe. Hit him three times. The groups are what sort of boss it is, and the name."""
    m = re.match(r'^(mini-?|final |optional )?boss(?: fight| battle)?\s*[:–—-]\s*(.{2,300}?)\.?$', said, re.I)
    if not m: return None
    whole = m.group(2).strip(); name = re.split(r'(?<!\bDr)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bSt)[.!?;,(]|\s[–—-]\s', whole)[0].strip()
    named = lambda t: titled(re.sub(r'\b(Dr|Mrs?|Ms|St)\.', r'\1', t))
    if not named(whole) and len(name) >= 2 and named(name): return re.match(rf'^(mini-?|final |optional )?boss.*?[:–—-]\s*({re.escape(name)})', said, re.I)
    if whole[:1].islower() and len(whole.split()) > 4: return None  # advice, not a name
    return m if len(whole) <= 60 and '.' not in whole.replace('Dr.', '').replace('Mr.', '').replace('Mrs.', '').replace('St.', '') else None


def read_walkthrough(text):
    text = str(text or '')[:2_000_000].replace('\r', '').replace('\t', ' ').replace('\xa0', ' ')
    lines = [re.sub(r'^(.{2,90}?)\s*\[\s*edit(?: source)?\s*(?:\|.*)?\]\s*$', rf'## \1{EDIT}', x) for x in text.split('\n')]; heads = headings(lines)
    sections = [{'title': t, 'look': look, 'body': [x.strip(' |') for x in lines[i + 1:(heads[n + 1][0] if n + 1 < len(heads) else len(lines))]]} for n, (i, t, look) in enumerate(heads)]
    words = lambda s: sum(len(x) for x in s['body'] if re.search(r'\w', x))
    # The same names come first in a contents list: keep the one that has the text.
    best = {}
    for s in sections:
        k = plain(s['title']); best[k] = s if k not in best or words(s) > words(best[k]) else best[k]
    # A run of headings with nothing under them, before the first one with text, is that contents list too.
    out, mode, seen, under, last = [], 'story', set(), None, {}
    def add(title, about, kind, **more):
        r = row(title, about, kind, **more); key = (plain(r['title']), r['kind'])
        if key[0] and key not in seen and len(out) < MOST: seen.add(key); out.append(r)
    skipping = False
    for s in sections:
        title = s['title']
        if best[plain(title)] is not s: continue
        holder = HOLDER.match(title); step = NAMED.match(title)
        if SKIP.match(title): skipping = True; continue
        skipping = False
        if holder:
            h = holder.group(1).lower()
            mode = ('story' if re.search(r'walkthrough|story|main', h) else 'collect' if re.search(r'collectible|hidden|item|missable', h) else 'boss' if 'boss' in h else 'build' if re.search(r'upgrade|weapon|skill|abilit', h) else 'any' if re.search(r'achievement|troph', h) else 'side')
            under = s['look'] if mode != 'story' else None
        elif step and mode != 'story' and (back := BACK.match(title)) and (back.group(2) or back.group(1).lower() in ('prologue', 'epilogue', 'finale', 'interlude')) and not (under and inside(back, s['look'], under, last)): mode, under = 'story', None
        elif mode == 'story' and not step and (guess := next((k for k, p in WORDS if k in ('collect', 'build', 'online') and p.search(title)), '')): holder, mode, under = True, guess, s['look']
        if mode == 'story' and step and (back := BACK.match(title)): last[back.group(1).lower()] = number_of(back.group(2))
        boss = re.match(r'^(?:mini-?|final |optional )?boss(?: fight| battle)?\s*(?:#?\d+)?\s*[:–—-]\s*(.+)$|^(.+?)\s*\((?:mini-?|final |optional )?boss\)$', title, re.I)
        if (more := boss_in(title)): boss = re.match('(.+)', more.group(2))
        elif boss and boss.group(1) and boss.group(1)[:1].islower(): continue
        extra = re.match(r'^(?:side[- ]?(?:quest|mission|job)|optional(?: quest| area| boss)?|bonus(?: level| mission)?|secret (?:level|area|mission)|bounty|contract|hunt)\s*(?:#?\d+)?\s*[:–—-]\s*(.+)$', title, re.I)
        name = (boss and next((g for g in boss.groups() if g), '')) or (extra and extra.group(1)) or title
        short = step.group(1).strip() if step and step.group(1) and step.group(1).strip() else name
        if step and short == title and (under_it := name_below(s['body'])): short = under_it; title = f'{title}, {under_it}'; s['body'] = s['body'][next(n for n, x in enumerate(s['body']) if x.strip() == under_it) + 1:]
        lost = any(LOST.search(x) for x in s['body']); has_text = words(s) > 0
        kind = 'side' if extra else 'story' if boss and mode != 'side' else {'boss': 'side', 'any': ''}.get(mode, mode)
        if not holder and (has_text or step or boss or extra):
            if boss or mode == 'boss': add(name, f'Defeat {name}', kind, worth=2 if not re.search('final', title, re.I) else 3, win=bool(re.match('final', title, re.I)))
            elif mode == 'collect' and not extra: pass  # its things are gathered below
            elif mode == 'any': add(name, next((x for x in s['body'] if x), ''), '')
            elif kind == 'story' and not step and total(name): add(name, '', 'build')
            else: add(short, f'{"Finish" if kind == "side" else "Complete"} {title if not extra else name}', kind, worth=2 if step or kind != 'story' else 1, missable=lost and kind == 'side', sure=bool(step))
        things, inline = [], 0
        for x in s['body']:
            x = x.strip()
            if not x or len(x) > 400 and not BULLET.match(x): x = x[:400]
            point = BULLET.match(x) or re.match(r'^\d{1,3}[.)]\s+(.+)$', x); said = point.group(1) if point else x
            if m := boss_in(said): add(m.group(2), f'Defeat {m.group(2)}', 'story' if mode == 'story' and (m.group(1) or '').lower() != 'optional ' else 'side', win=(m.group(1) or '').lower() == 'final ')
            elif m := re.match(r'^(?:side[- ]?(?:quest|mission)|optional(?: quest| area| boss)?)\s*[:–—-]\s*([^.]{2,110})\.?', said, re.I):
                bits = re.split(r'\s+[-–—]\s+', m.group(1), maxsplit=1); add(bits[0], bits[1][:1].upper() + bits[1][1:] if len(bits) > 1 else f'Finish {bits[0]}', 'side', missable=lost)
            elif m := re.match(r'^(?:achievement|trophy)(?: unlocked)?\s*[:–—-]\s*(.{2,150})$', said, re.I):
                bits = re.split(r'\s+[-–—]\s+|:\s+|\s+\(', m.group(1).rstrip(')'), maxsplit=1); add(bits[0], bits[1] if len(bits) > 1 else '', '')
            elif m := THING.match(said): things.append(line(said, 110))
            elif mode == 'collect' and point: things.append(line(re.split(r'(?<=[.!])\s', said)[0], 110))
            elif mode in ('side', 'build', 'any') and point and holder:
                bits = re.split(r'\s+[-–—]\s+|:\s+', said, maxsplit=1); add(bits[0], bits[1] if len(bits) > 1 else '', '' if mode == 'any' else mode, missable=lost)
            elif point and TAKE.search(said): things.append(line(re.split(r'(?<=[.!])\s', said)[0], 110))
        things = list(dict.fromkeys(things))
        if things:
            where = 'the Whole Game' if holder else short
            if len(things) == 1:
                m = THING.match(things[0]); about = (m.group(2) or '').strip(' .') if m else ''
                add(f'{m.group(1).capitalize()}: {about}' if about else things[0], f'Find it in {where}', 'collect', missable=lost)
            else:
                for n in range(0, len(things), 200): add(f'Everything in {where}', f'Find {"both" if len(things) == 2 else "all " + str(len(things[n:n + 200]))} collectibles in {where}', 'collect', parts=things[n:n + 200], missable=lost)
    # The last piece of story is the finish, unless the walkthrough names one.
    story = [r for r in out if r['kind'] == 'story']
    if story and not any(r['win'] for r in story): next((r for r in reversed(story) if r.get('sure')), story[-1])['win'] = True
    for r in out: r.pop('sure', None)
    return out


def names_in(text):
    """The names on a page somebody pasted, for the boxes on the page: {'levels', 'bosses', 'collect', 'count', 'part'}."""
    levels, bosses, collect, part, bare = [], [], [], '', 0
    for r in read_walkthrough(text):
        if r['desc'].startswith('Defeat '): bosses.append((r['title'], len(levels), r['win'])); continue
        if r['kind'] == 'story' and r['desc'].startswith('Complete '):
            m = re.match(rf'^Complete ({STEP})\b', r['desc'], re.I); part = part or (m.group(1).lower() if m else '')
            if packs.dull({**r, 'on': True}): bare += 1
            elif m or not levels or not part: levels.append(r['title'])
        elif r['kind'] == 'collect' and (m := re.match(rf'^({THINGS})\b', r['title'], re.I)): collect.append(m.group(1).lower())
        elif r['kind'] == 'collect' and r['parts'] and (m := THING.match(r['parts'][0])): collect.append(m.group(1).lower())
    many = lambda w: w if w.endswith('s') else re.sub(r'y$', 'ie', w) + 's' if re.search(r'[^aeiou]y$', w) else w + 's'
    return {'levels': levels, 'bosses': bosses, 'collect': list(dict.fromkeys(many(c) for c in collect))[:4], 'count': bare, 'part': part}


def merge_names(form, text):
    """(the form with what a pasted page adds, what to say about it). A longer list of levels replaces a shorter one; bosses are added."""
    found = names_in(text); facts = packs.facts_of(form); have = {packs.key(l['name']): l for l in facts['levels']}; same = sum(packs.key(n) in have for n in found['levels'])
    fresh_levels = len(found['levels']) > len(facts['levels'])
    levels = [have.get(packs.key(n)) or {'name': n, 'joke': ''} for n in found['levels']] if fresh_levels else facts['levels']
    known = {packs.key(b['name']): b for b in facts['bosses']}; new = 0
    for name, at, final in found['bosses']:
        k = packs.key(name); same += k in known
        if k not in known: known[k] = {'name': name, 'at': at if fresh_levels or len(levels) == len(found['levels']) else 0, 'final': final and not any(b['final'] for b in known.values())}; new += 1
        elif not known[k]['at'] and (fresh_levels or len(levels) == len(found['levels'])): known[k]['at'] = at
    bosses = sorted(known.values(), key=lambda b: b['at'] or 999); mine = {packs.key(c['many']) for c in facts['collect']}
    facts.update(levels=levels, bosses=bosses, part=found['part'] or facts['part'], collect=facts['collect'] + [{'one': c[:-1], 'many': c, 'n': 0} for c in found['collect'] if packs.key(c) not in mine])
    return packs.as_form(facts), {'levels': len(levels) if fresh_levels else 0, 'bosses': new, 'same': same, 'count': found['count'] if not levels else 0}


# ---------------------------------------------------------------- what goes in, and what each is worth

def hard_ending(rows):
    """The ending on a harder setting, when a list has no ordinary one: the easiest of them."""
    if any(r['kind'] == 'story' and r['win'] for r in rows): return None
    found = [r for r in rows if r['kind'] == 'challenge' and ending(r['title'], r['desc']) == 'hard']
    steps = ('hard', 'veteran', 'expert', 'heroic', 'very hard', 'master', 'extreme', 'nightmare', 'legendary', 'insane', 'impossible', 'hardcore', 'permadeath')
    level = lambda r: next((n for n, s in reversed(list(enumerate(steps))) if re.search(rf'\b{s}\b', f'{r["title"]} {r["desc"]}', re.I)), 5)
    return min(found, key=level, default=None)


def finish_of(chosen):
    """What the 100 G goes to. Only the story can be the finish; harder runs, speedruns and New Game+ are challenges like any other."""
    story = [r for r in chosen if r['kind'] == 'story']
    return next((r for r in reversed(story) if r['win']), None) or hard_ending(chosen) or (story[-1] if story else None)


def sort(rows, kind, online=False):
    """Ticks each row on or off for a guide type. Someone's own choices (row['mine']) always stand."""
    only = hard_ending(rows)
    for r in rows:
        text = f'{r["title"]}. {r["desc"]}'; why = ''
        if the_rest(r['title'], r['desc']): why = 'It only counts the others'
        elif r is only: why = ''
        elif r['kind'] == 'online': why = '' if online else 'Online'
        elif kind in ('main-story', 'curated') and AGAIN.search(text): why = 'Needs another playthrough'
        elif kind in ('main-story', 'curated') and RIVAL.search(text) and not r['win']: why = 'May depend on a choice you make'
        elif kind == 'main-story' and r['kind'] != 'story': why = 'Not part of the story'
        elif kind == 'curated' and r['kind'] in ('collect', 'build'): why = {'collect': 'Collecting', 'build': 'Levelling and upgrades'}[r['kind']]
        elif kind == 'curated' and r['kind'] == 'challenge' and re.search('difficult', text, re.I): why = 'A difficulty setting'
        elif kind == 'creators-vision' and r['kind'] in ('collect', 'build'): why = {'collect': 'Collecting', 'build': 'Levelling and upgrades'}[r['kind']]
        if why in ('Levelling and upgrades', 'Not part of the story') and total(r['title'], r['desc']): why = 'A kill count'
        if not r.get('mine'): r['on'] = not why
        r['why'] = why if not r['on'] else ''
    return rows


TIER = {'story': 4, 'challenge': 2.6, 'side': 2.2, 'online': 1.8, 'collect': 1.2, 'build': 1}


def allowed(weight, pot):
    """Points for each, going by weight: 1, 2 or a multiple of 5, and exactly pot in all. pot is a multiple of 5. None when there are more of them than points."""
    n = len(weight)
    if not n or n > pot: return None
    whole = sum(weight) or 1; ideal = [pot * w / whole for w in weight]; order = sorted(range(n), key=lambda i: (-ideal[i], i))
    usual = sum(x >= 3.5 for x in ideal)   # so many would be 5 or more. The nearest number of them that comes out right is taken
    for big in sorted(range(n + 1), key=lambda b: (abs(b - usual), b)):
        small = n - big; most = pot - 5 * big
        if most < small or not big and not small <= pot <= 2 * small: continue
        sums = [pot] if not big else [s for s in range(small + -small % 5, min(2 * small, most) + 1, 5)]
        if not sums: continue
        little = order[big:]; want = sum(min(2, max(1, ideal[i])) for i in little); s = min(sums, key=lambda s: (abs(s - want), s)); out = [0] * n
        for k, i in enumerate(little): out[i] = 2 if k < s - small else 1
        if big:
            units = (pot - s) // 5; share_ = sum(ideal[i] for i in order[:big]); exact = {i: units * ideal[i] / share_ for i in order[:big]}; got = {i: max(1, int(x + 1e-9)) for i, x in exact.items()}; over = units - sum(got.values())
            while over > 0:
                for i in sorted(got, key=lambda i: got[i] - exact[i])[:over]: got[i] += 1; over -= 1
            while over < 0: i = max(got, key=lambda i: (got[i] - exact[i] if got[i] > 1 else -1e9, got[i])); got[i] -= 1; over += 1
            for i, u in got.items(): out[i] = 5 * u
        return out
    return None


def share(rows, kind, official=False):
    """G for each row that is on: exactly 1000 in all. The finish gets 100, as in every other guide."""
    chosen = [r for r in rows if r['on']]
    for r in rows: r['points'] = 0; r['finish'] = False
    if not chosen: return rows
    if official and all(r['official'] for r in chosen): weight = [r['official'] for r in chosen]; last = None
    elif all(r.get('was') for r in chosen) and abs(sum(r['was'] for r in chosen) - 1000) < .001:  # a finished guide with nothing left out or added: it stays as it was
        for r in chosen: r['points'] = r['was']
        last = next((r for r in chosen if r['win']), None) if len(chosen) > 4 else None
        if last: last['finish'] = True
        return rows
    elif any(r.get('was') for r in chosen):  # from a finished guide: what each was worth there, shared out anew
        usual = sum(r.get('was') or 0 for r in chosen) / sum(1 for r in chosen if r.get('was')); weight = [r.get('was') or usual for r in chosen]; last = next((r for r in chosen if r['win']), None) if len(chosen) > 4 else None
    else:
        def size(r):
            rare = r.get('percent'); return TIER[r['kind']] * {1: .5, 2: 1, 3: 2}[r['worth']] * (1 + (.8 * (1 - rare / 100) ** 2 if isinstance(rare, (int, float)) else 0)) * (1 + min(len(r['parts']), 40) / 25)
        weight = [size(r) for r in chosen]
        last = None if kind == 'sandbox' or len(chosen) < 5 else finish_of(chosen)
    pot = 1000
    if last: last['points'] = 100; last['finish'] = True; pot = 900; weight = [w for w, r in zip(weight, chosen) if r is not last]; chosen = [r for r in chosen if r is not last]
    got = allowed(weight, pot)
    if got is None:   # more than 900 of them: every one gets a little, and that's all there is to give
        got = [.5 if len(chosen) <= 2 * pot else .25] * len(chosen); left = pot - sum(got)
        for k in range(len(got)):
            if left <= 0: break
            got[k] += (more := min(left, .5)); left -= more
    for r, n in zip(chosen, got): r['points'] = int(n) if n == int(n) else n
    return rows


def link_steam(rows, official):
    """Rows whose name is the same as one of Steam's own achievements tick themselves. Only when both names are one of a kind."""
    names, own = {}, {}
    for a in official: names.setdefault(plain(a['name']), []).append(a['api'])
    for r in rows: own.setdefault(plain(r['title']), []).append(r)
    taken = {r['api'] for r in rows if r['api']}
    for name, mine in own.items():
        if len(mine) == 1 and len(names.get(name, [])) == 1 and not mine[0]['api'] and names[name][0] not in taken: mine[0]['api'] = names[name][0]
    return rows


def dealt(r):
    """What a dare from the deck brings along: which one it is, who and where it's about, and whether it's still sealed."""
    about = r.get('about') if isinstance(r.get('about'), dict) else {}; about = {k: line(about.get(k), 80) for k in ('level', 'boss', 'hero')}; about = {k: v for k, v in about.items() if v}
    out = {**({'about': about} if about else {}), **({'dare': r['dare']} if isinstance(r.get('dare'), str) and re.fullmatch(r'[a-z0-9-]{1,30}:[a-z0-9-]{1,60}', r['dare']) else {})}
    if type(r.get('sealed')) is int and 1 <= r['sealed'] <= 95:
        out['sealed'] = r['sealed']; spare = r.get('spare') if isinstance(r.get('spare'), dict) else {}
        if line(spare.get('title'), 90): out['spare'] = {'title': line(spare['title'], 90), 'desc': line(spare.get('desc'), 180)}
    elif line(r.get('hard'), 180): out['hard'] = line(r['hard'], 180)
    return out


def fact_of(f):
    """Which thing in the game's save map an achievement stands for: its ID, or {"fact": ID, "least": how many}."""
    good = lambda i: isinstance(i, str) and len(i) <= 120 and re.fullmatch(r'[a-z0-9/-]+', i)
    if good(f): return f
    if isinstance(f, dict) and len(f) <= 2:   # several at once
        for k in ('all', 'any', 'some'):
            if isinstance(f.get(k), list) and 0 < len(f[k]) <= 1000 and all(map(good, f[k])) and (k != 'some' or type(f.get('least')) is int and 0 < f['least'] <= len(f[k])): return {k: f[k], **({'least': f['least']} if k == 'some' else {})}
    return {'fact': f['fact'], 'least': f['least']} if isinstance(f, dict) and good(f.get('fact')) and type(f.get('least')) is int and 0 < f['least'] < 2 ** 53 else None


def clean(rows):
    """Rows as they come back from the page, checked."""
    if not isinstance(rows, list) or len(rows) > MOST: raise ValueError(f'A guide can have up to {MOST} achievements.')
    out = []
    for r in rows:
        if not isinstance(r, dict) or not line(r.get('title'), 90): continue
        official = r.get('official'); percent = r.get('percent')
        out.append({'id': r['id'] if isinstance(r.get('id'), str) and re.fullmatch(r'[\w.:-]{1,140}', r['id']) else '', 'title': line(r['title'], 90), 'desc': line(r.get('desc'), 180), 'kind': r.get('kind') if r.get('kind') in KINDS else 'side', 'worth': r.get('worth') if r.get('worth') in (1, 2, 3) else 2,
                    'on': r.get('on') is True, 'mine': r.get('mine') is True, 'why': line(r.get('why'), 60), 'parts': [p for p in (line(p, 110) for p in (r.get('parts') if isinstance(r.get('parts'), list) else [])[:200]) if p],
                    'missable': r.get('missable') is True, 'hidden': r.get('hidden') is True, 'win': r.get('win') is True and r.get('kind') == 'story', 'api': str(r.get('api') or '')[:200], 'ref': line(r.get('ref'), 60),
                    'official': official if type(official) is int and 0 < official <= 2000 else None, 'percent': percent if type(percent) in (int, float) and 0 <= percent <= 100 else None, 'points': 0, **dealt(r), **({'fact': f} if (f := fact_of(r.get('fact'))) else {})})
    return out


# ---------------------------------------------------------------- the finished guide

TOASTS = {
    'neutral': {'story': ('That part of the story is behind you.', 'One more chapter done, and the road carries on.', 'The story moves forward from here.', 'Another turning point passed.'),
                'side': ('A detour worth taking.', 'Off the main road, and glad of it.', 'That one is settled.', 'A small story of its own, finished.'),
                'challenge': ('That took some doing.', 'Not many get this one at the first try.', 'Careful work, and it shows.'),
                'collect': ('Found, and on the shelf where it belongs.', 'Nothing left to find there.', 'That was worth looking round for.'),
                'build': ('A little stronger than you were.', 'Time well spent.', 'It all adds up.'), 'online': ('Good company makes the difference.', 'That one took more than one of you.'),
                'win': ('And that is the end of the road. Take a moment before you put it down.',)},
    'creators-vision': {'story': ('Plot successfully advanced. Nobody tell the villain.', 'Onwards. There’s probably a door that needs a key.', 'That’s that bit done. Kettle on?', 'The story thanks you for finally turning up.'),
                        'side': ('A complete stranger is now slightly happier.', 'The world was ending, but this seemed important.', 'Side-tracked, magnificently.', 'Nobody asked you to. Well, one person did.'),
                        'challenge': ('Showing off, are we? Quite right.', 'Your thumbs would like a word.', 'Unreasonable. Well played.'),
                        'collect': ('More clutter for the hoard.', 'You looked behind every last crate, didn’t you?', 'It belongs in a museum. Or your pockets.'),
                        'build': ('Numbers went up. Lovely.', 'All that grinding, and not a coffee in sight.', 'Slightly less rubbish than before.'), 'online': ('Other people. Who knew?', 'Teamwork, or something that looked like it.'),
                        'win': ('Roll credits. You may now go outside, if it’s still there.',)},
    'epic': {'story': ('Another page is written, and it cannot be unwritten.', 'The road behind you closes. The road ahead darkens.', 'So the tale turns, by your hand.', 'What was foretold draws nearer.'),
             'side': ('Even in the darkest hour, you answered the call.', 'Small deeds are also remembered.', 'They will speak of this by the fireside.'),
             'challenge': ('Where others fell, you stood.', 'Let the doubters be silent.', 'Forged in fire, and unbroken.'),
             'collect': ('What was lost to the ages is found.', 'Not one relic escapes your gaze.', 'The past gives up its secrets.'),
             'build': ('Your strength grows, and the world takes note.', 'Steel upon steel, day upon day.'), 'online': ('Together you were more than an army.', 'No legend is made alone.'),
             'win': ('It is finished. Let the songs begin.',)},
}


def slug(text, limit=40): return re.sub(r'[^a-z0-9]+', '-', plain(text)).strip('-')[:limit].strip('-') or 'x'


def code_for(game, kept=''):
    """A guide's own name, which its saved ticks are filed under. One that has been built keeps its name, even if the game is renamed."""
    return kept if isinstance(kept, str) and re.fullmatch(r'own-[a-z0-9-]{1,80}', kept) else 'own-' + slug(tidy_name(game)[:150])


def identify(rows, code):
    """Gives every row an id, once. It comes from the first name it had and stays with it for good, so renaming never loses a tick."""
    used = set()
    for r in rows:
        if r['id'] in used: r['id'] = ''  # the same one twice: the first keeps it
        used.add(r['id'])
    for r in rows:
        if r['id']: continue
        base = f'{code}-{slug(r["ref"] or r["title"], 60)}'; name, n = base, 2
        while name in used: name = f'{base}-{n}'; n += 1
        used.add(name); r['id'] = name
    return rows


def page(game, rows, kind, voice, official=False, appid=0, platform='', code='', bulk=False, chart=None, more=None):
    game = tidy_name(game)[:150]; voice = voice if voice in TOASTS else 'neutral'
    if not game: raise ValueError('Enter the name of the game.')
    rows = share(rows, kind, official); chosen = [r for r in rows if r['on']]
    if not chosen: raise ValueError('Tick at least one achievement.')
    code = code_for(game, code); out = []; identify(rows, code); said = packs.toasts(chosen, voice, game, code, TOASTS[voice])
    for r in chosen:
        out.append({'id': r['id'], 'title': r['title'], 'desc': r['desc'], 'points': r['points'], 'kind': r['kind'], 'toast': r['toast'] if r.get('toast') and (more or {}).get('own') else said[len(out)], 'parts': r['parts'],
                    **{k: r[k] for k in ('missable', 'hidden', 'win', 'ref', 'official', 'percent', 'worth', 'about', 'dare', 'sealed', 'spare', 'fact', 'section', 'label', 'safe', 'safeParts', 'least', 'note', 'made') if r.get(k) and not (k == 'worth' and r[k] == 2)}, **({'api': r['api']} if r['api'] and appid else {})})
    data = {'game': game, 'platform': line(platform, 60), 'type': kind, 'typeName': guides.TYPES[kind][0], 'voice': voice, 'byPoints': bool(official), 'appid': appid, 'kinds': KINDS, 'total': 1000, 'achievements': out, **({'bulk': True} if bulk else {}), **({'based': more['based']} if more and 'based' in more else {}), **({'listed': True} if more and more.get('listed') else {})}
    full = lambda a: f'{a["title"]} - {a["desc"]}' if a['desc'] else a['title']
    linked = [{'api': a['api'], 'id': a['id'], 'title': full(a), 'points': a['points'], 'toast': a['toast']} for a in out if a.get('api')]
    blocks = {'guide-data': data, **({'steam-achievements' if appid > 0 else 'retro-achievements': {'appid' if appid > 0 else 'game': abs(appid), 'total': 1000, 'count': len(out), 'achievements': linked}} if linked else {})}
    save = chart and chart({a['id']: a['fact'] for a in out if a.get('fact')}, {a['id']: full(a) for a in out})  # the places in the game's save, for the ones that are known
    if save: blocks['play-sync'] = save
    if more and more.get('icons'): blocks['achievement-icons'] = {'v': 1, 'icons': more['icons']}
    text = guides.wrap('no-ai', 'tracker', game, code, blocks, more['made'] if more and more.get('made') else 'Made with “Make my own version” in Your Media Dashboard.' if more else 'Made with “Build without AI” in Your Media Dashboard.', lambda script: script.replace('/*STEAM*/', guides.STEAM_JS).replace('/*SAVE*/', (guides.ROOT / 'save-sync.js').read_text(encoding='utf-8').strip()) + '\n' + pad_js() + '\n')
    return {'html': text, 'file': f'{code}-tracker.html', 'count': len(out), 'linked': len(linked), 'saved': len(save['links']) if save else 0, 'total': sum(a['points'] for a in out), 'code': code, 'rows': rows}


def pad_js():
    """Controller support for these guides. Showing a secret looks through the whole achievement, as its button sits under the row here."""
    drive = (guides.ROOT / 'shared' / 'controller-reference.js').read_text(encoding='utf-8'); drive = drive[drive.index('function createGuidePad('):].strip(); was = 'unitOf(a).querySelector(cfg.reveal)'
    if was not in drive: raise ValueError('The guide builder files are missing from this installation. Run the installer again.')
    return (guides.ROOT / 'no-ai' / 'pad.js').read_text(encoding='utf-8').strip().replace('/*PAD*/', drive.replace(was, '(a.closest(".item") || unitOf(a)).querySelector(cfg.reveal)'), 1)


def with_pad(raw):
    """A guide from before it had controller support gets it when it's opened. The file itself stays as it is."""
    if b'id="guide-data"' not in raw or b'data-view="path"' not in raw or b'createGuidePad' in raw: return raw
    at = raw.lower().rfind(b'</body'); at = len(raw) if at < 0 else at
    try: return raw[:at] + b'<script>' + pad_js().encode() + b'</script>\n' + raw[at:]
    except (OSError, ValueError): return raw


def reopen(raw):
    """The rows of a guide that was built here, so it can be changed."""
    found = re.search(rb'<script\b[^>]*\bid="guide-data"[^>]*>(.*?)</script>', raw, re.S)
    try: data = json.loads(found.group(1)) if found else None
    except ValueError: data = None
    if not isinstance(data, dict) or data.get('type') not in guides.TYPES or not isinstance(data.get('achievements'), list): raise ValueError('That guide wasn’t made with Build without AI, so it can’t be opened here.')
    if data.get('based') or data.get('listed'): raise ValueError('That one came from ' + ('a finished guide' if data.get('based') else 'the guide builder') + '. Open it, and press Make my own version to change it.')
    kept = re.search(rb'<html\b[^>]*\bdata-code="([a-z0-9-]{1,90})"', raw[:4000])
    return {'code': code_for(data.get('game'), kept.group(1).decode() if kept else ''), 'game': line(data.get('game'), 150), 'platform': line(data.get('platform'), 60), 'type': data['type'], 'voice': data.get('voice') if data.get('voice') in TOASTS else 'neutral', 'byPoints': data.get('byPoints') is True,
            'appid': data.get('appid') if type(data.get('appid')) is int else 0, 'rows': clean([{**a, 'on': True, 'mine': True} for a in data['achievements'] if isinstance(a, dict)])}
