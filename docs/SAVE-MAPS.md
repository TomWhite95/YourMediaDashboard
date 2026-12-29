# Save maps (experimental)

A **save map** says what there is to know about a game, and where its save keeps each thing. It belongs to the game, not to a guide. So once a game is mapped, any guide for it can tick itself, in any style, and nobody has to learn that save again.

You never need to know this to get a guide that ticks itself. When you make a guide for a game somebody has mapped, one answer is chosen for you: **Yes, it's already worked out**.

It's experimental: it's new and may have bugs, so download a backup first, and check what it ticks.

## The words

- **Fact:** one true thing about a game, such as "The mission The Slaver is finished". It has an ID that belongs to the game, `story/the-slaver`, and keeps it for good, also when its name changes.
- **Checklist:** all the facts worth knowing about a game. It isn't a guide.
- **Place:** where in the save a fact is. A map can be partly done: "143 of 210 tick themselves".
- **Guide:** achievements with titles, points and a voice of their own. Each one points at facts.

## Where names come from

Open **Guides → What ticks itself** to see how each of your games is doing, and pick one to see more. Under **Advanced**, **Everything it knows** has the full list, where you can rename things or take out a wrong one.

- **It never asks you anything**, unless you want it to. Names come from what you tick, from Steam and RetroAchievements unlocks, from names in the save itself, and from lists: if five missions are stored the same way, the sixth is too.
- **Ask me about new things**, also under **Advanced**, is for helping it along. After you've played, it may ask: "3 new things happened. Know what they were?" Pick from a short list, or skip.

A save from a finished game helps too: everything in it is done, so a suggestion that says otherwise was wrong.

One clue makes a suggestion. A second one that agrees, or your word, makes a match. A suggestion never ticks anything.

**Several places for one thing.** Many games flip a few places at once when you finish something, in a list where every row has the same length. Those places count as one thing. When several of the things you ticked point into the same list, at the same spot in its rows, that list is where the game keeps them. A list of what you can do next, which changes at the same moments, is told apart: in a row that has both, being done comes last.

**When it says nothing.** A wrong match is worse than none, so these stay open:

- Two things done between two saves. Which is which can't be said.
- Something two ticks could both have been.
- A game where a lot was done without being ticked. Then something else you ticked could match one of those by chance.

It helps to tick things soon after you do them, and always the same way: just after the game saves, or just before.

## Getting one, and sharing yours

- **From others.** The [maps people shared](../maps) come from this project's page on GitHub, and only the checked ones are offered.
- **From a guide.** What a guide of yours knows is used by itself. **Add what its guide knows** does it again, for one you changed.
- **From your AI.** **Ask my AI**, above a guide, has your AI work on what your dashboard couldn't place. **Let my AI fill in the names** gets you a checklist with proper names, and doesn't need your save.
- **From a friend.** **Add a file somebody sent you** joins it with what you have.
- **Two maps of one game** are joined. The same place with the same meaning makes both surer. If they disagree, both are kept and neither ticks, until your save tells them apart.
- **Sharing.** **Share what's been worked out** gives you a file with names and places, and nothing from your save. Then you add it to a page on GitHub yourself. Nothing is ever shared by itself, and everybody who worked on a map stays named in it.

A guide carries its own copy of what it uses, so it works anywhere and never changes by itself. If the map gets better, the guide says so once, and you choose. The matches are always checked against your own save first.

A map says which store and version it was made with. For another version it says so, and you can still try it and check.

## The file

Plain data, checked as strictly as the map in a guide. No code, and it can only read.

```json
{"format": "save-map", "v": 1, "game": "Paper Comets", "platform": "PC (Steam)", "store": "Steam", "build": "1.2",
 "by": ["Ann"], "cites": ["https://…"],
 "sources": [{"in": "documents", "file": "Paper Comets/save.dat", "format": "bytes",
   "read": {"mission": {"after": "MISN", "at": 8, "step": 8, "size": 1, "values": [1, 1]}}}],
 "facts": {
   "story/the-slaver": {"name": "The Slaver", "safe": "Story mission 6", "kind": "story", "places": [[0, "mission", 28]]},
   "side/rescues/the-fallen": {"name": "Rescue: The Fallen", "kind": "side"}}}
```

- `sources` are the files, exactly as in [a guide's own map](../guide-builder/save-map.md), without `items`.
- `places`: which of the `sources`, which entry of `read`, and which one. Leave it out when nobody knows it yet.
- `safe` is a name without spoilers. Give one only where the name gives something away.
- `kind` is `story`, `side`, `challenge`, `collect`, `build`, `online`, or `number` for something that's counted. A number stays a number: one guide asks for five, another for ten.
- An ID is small letters, digits and hyphens, `kind/name`, with up to two groups between. Never change one, and never use it for something else.
- `also` keeps other names for the same thing.

## For whoever looks after them

Shared maps come in as issues with the label `maps-pending`. Download the file, then:

```
python tools/maps.py add the-file.txt        # joined with the one that's there
python tools/maps.py checked paper-comets    # after reading it, and trying it on a save
```

Read it first: which files does it open, and does every name say what it is? Dashboards read `maps/list.json` from the `main` branch, so a map is on offer as soon as that's pushed.
