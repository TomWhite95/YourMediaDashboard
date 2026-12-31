# A guide that ticks itself from a game's save

A guide can carry a small **map**: which file keeps the progress, how it's written, and where each thing is. The dashboard reads the file and tells the open guide what's done. A new game needs a new map, and **no dashboard update**, as long as the file is one of the kinds below.

There are two ways to do it:

1. **An injected game that lists its unlocks.** If the list uses the guide's own achievement IDs, the map is the same few lines for every game. Start here.
2. **The game's own save.** Works without an injector and can tick single events, levels or items, but each game needs its own map.

One guide can use both.

## 1. A list of unlocks

This is what the PGR2 injector writes, in `play/achievements.toml`:

```toml
[unlocked]
pgr2-a-kws-first = "2026-12-27 22:42"
pgr2-a-gw-play = "2026-12-27 22:42"
```

The whole map for it:

```html
<script type="application/json" id="play-sync" data-guide>
{"version": 2, "game": "Project Gotham Racing 2", "exe": "play/PGR2.exe",
 "sources": [{"file": "play/achievements.toml", "format": "text",
              "read": {"unlocks": {"at": ["unlocked"], "date": []}},
              "items": "same"}]}
</script>
```

`"items": "same"` means the IDs in the file are the guide's IDs. If they only differ at the start, `"cut": "ach_"` takes that off and `"add": "pgr2-a-"` puts that on. **For a new injector, writing this kind of file with the guide's IDs is the easiest thing to follow.**

The same list in other files:

| The file | `format` and `read` |
|---|---|
| `{"ach-1": {"earned": true, "earned_time": 1798411354}}` | `json`, `{"at": [], "field": ["earned"], "values": [1, 1], "date": ["earned_time"]}` |
| `{"unlocked": ["ach-1", "ach-2"]}` | `json`, `{"at": ["unlocked"], "by": "has"}` |
| `[{"id": "ach-1", "done": true}]` | `json`, `{"at": [], "by": "id", "id": "id", "field": ["done"], "values": [1, 1]}` |
| One ID on each line | `lines`, `{"match": "line"}` |

## 2. The game's own save

```json
{"version": 2, "game": "My Game", "exe": "MyGame.exe",
 "sources": [{"in": "game", "file": "saves/slot*.json", "format": "json",
              "read": {"level": {"at": ["levels"], "field": ["stars"], "values": [1, 3]}},
              "items": {"mygame-level-01": ["level", "forest"], "mygame-level-02": ["level", "cave"]}}]}
```

| Part | What it is |
|---|---|
| `exe` | The game's program, from the game's folder. You choose it when you turn this on. Leave it out if every file is outside the game's folder. |
| `sources` | One entry for each file, 12 at most. The best value wins if two files say something about the same thing. |
| `in` | Where the file is: `game` (the default), `documents`, `saved-games`, `appdata`, `localappdata`, `locallow`, `steam` (Steam Cloud, where `file` is `*/app number/remote/…`) or `registry` (Unity's own settings, where `file` is `Maker/Game` and `format` is `json`). |
| `file` | The place inside that folder, with `/`. One `*` can stand for a folder (`saves/*/profile.sav`) or part of the file's name (`slot*.json`). The one saved last is used. |
| `all` | Optional. `true` reads every file that fits the *, up to 60, and done in one of them is done. For games that write a new file for each save. |
| `unpack` | Only if it's packed: a list with `"gzip"`, `"zlib"`, `"deflate"`, `"base64"`, `"hex"`, `"bz2"`, `"lzma"`, `"lz-string"` (RPG Maker), `"unreal-blocks"` (Unreal’s own packing), `{"skip": 16}` (leave out the first bytes), `{"find": "zlib"}` or `{"find": "gzip"}` (the packed part starts somewhere inside, after bytes that say nothing), `{"xor": 237}` (every byte was mixed with this number) and `{"zip": "name in the zip"}`, in order. |
| `format` | How it's written: `json`, `xml`, `text`, `lines`, `files`, `unreal`, `dotnet`, `database`, `records`, `pairs`, `bytes` or `tables`. |
| `names` | Optional, next to `sources`: `{"mygame-level-01": "Forest"}`. The titles somebody sees when they check the matches before turning it on. |
| `read` | One or more ways of reading a value. Each has a name you choose. |
| `items` | The guide's ID for each thing: `["name from read", which one]`. |

### json, xml, text, unreal, dotnet, database, records and pairs

`text` is INI, CFG, simple TOML and anything else with `name = value` on a line, under `[sections]`. Also `seta name "value"`, the way games built on Quake’s engines write it.

- `at`: the way to the right part, such as `["player", "levels"]`. Numbers count from 0.
- `by`: how "which one" is looked up. `path` (the default) carries on from `at`. `id` finds the entry in a list whose `id` is that. `has` checks that a list contains it.
- `field`: the way from there to the value, if it isn't the thing itself.
- What counts as done, one of these:
  - `values`: lowest and highest number, such as `[1, 1]` or `[1, 5]`. True counts as 1.
  - `is`: words, such as `["done", "complete"]`.
  - `levels`: a number for each word, such as `{"bronze": 1, "silver": 2, "gold": 3}`.
  - none of them: anything that isn't empty, 0 or false counts, such as a date.
- `date`: the way to when it happened. `[]` means the value is the date itself.
- A third part of an item is one **bit** of a number: `["flags", 23, 5]`.

`unreal` is the save Unreal Engine writes by itself, which starts with `GVAS`. It reads like JSON: names inside names, with lists and on or off. Palworld’s kind needs `"unpack": [{"skip": 12}, "zlib"]`, or `"zlib"` twice. Parts a game writes in a way of its own are left out.

`dotnet` is what many Unity games write with .NET's BinaryFormatter. It reads like JSON too, with the game's own names. `database` is an SQLite file: the name of a table, then its rows as a list, and in each row the names of its columns.

`records` is for binary saves with pieces such as `\\str\\TRAINING_OBJ2\\state\\4` in them, like Call of Duty’s. It reads as names with values inside: `["TRAINING_OBJ2"]` with `"field": ["state"]`.

`pairs` is for binary saves with a long row of names that each have a number right behind them, like Xpand Rally’s. It reads as one flat list, so `"at": []` and `["rN1_1_POS"]`. With more than one number behind each name, `"field": ["1"]` is the first of them.

Something that goes to 0 or to false when it’s done is `"values": [0, 0]`. A name that isn’t in the save doesn’t count.

In XML an attribute is `@name` and the words inside a tag are `#`.

### bytes

A value at a fixed place. Good for old consoles' saves.

```json
"read": {
  "world": {"at": 32, "size": 1, "values": [1, 9]},
  "level": {"at": 96, "step": 4, "size": 4, "big": true, "values": [1, 1]},
  "star":  {"at": 12, "bits": 1},
  "flag":  {"named": true, "at": 1, "size": 1, "values": [1, 1]}
},
"items": {"g-world": ["world", 0], "g-level-3": ["level", 2], "g-star-17": ["star", 17], "g-door": ["flag", "bDoorOpen"]}
```

- `at`: where the first one is, in bytes. "Which one" counts from 0, and each is `step` bytes further on.
- `size` (1, 2, 4 or 8 bytes) or `bits` (1 to 63). `step` is in bits when you use `bits`.
- `big`: true for the N64, GameCube, Wii, PS3 and Xbox 360, which write the biggest part first.
- `after`: count from the end of this piece of text in the save. `named`: every item has a text of its own to count from. `end`: true to count back from the end of the file, so `at` is below 0. `float`: true for a number with a point in it, with `size` 4 or 8. What’s behind the point is left off.
- `bytes`: count from the end of these bytes instead, written like `"3f49d9df"`, for a block that slides along as the save grows. They have to be in the save exactly once. `sum`: how many numbers in a row are added up, for a total that the game only works out to show it.
- For a counter such as “run over 100”, use `"values": [100, 4000000000]`.

### lines

An item is done when its text is in the file: `["line", "Achievement unlocked: First Blood"]`. Good for logs, and for a binary file with text in it. With `"match": "line"` it has to be the whole line. With a list, `["line", ["C02-1", "C03-1"]]`, any one of them will do.

### files

Looks only at the names of the files that fit the * in `file`, for games that name a save after its level: `["line", "m1l2"]`. Capitals don’t count here.

### tables

Tables one after another, each with its number of rows first and a key at the start of every row, like PGR2's. Older maps with `"version": 1` still work.

```json
"tables": {"start": 4652, "order": [["cars", 28], [null, 16], ["events", 28]], "max_count": 1000},
"read": {"events": {"at": 4, "size": 4, "values": [1, 5]}},
"items": {"pgr2-kws-compact-01": ["events", 2001]}
```

## Finding out where things are

These work in your dashboard's folder and change nothing:

```
python playsync.py look save-file
python playsync.py compare before after
python playsync.py try my-tracker.html save-file
```

1. Copy the save. Do **one** thing in the game, save, and copy it again.
2. `compare` shows exactly what changed, in the form a map needs.
3. Write the map and `try` it. It lists every item with what it found, or says what's wrong with the map.

## A map that belongs to the game

With `"version": 3`, the places belong to **facts** about the game, and the guide says which of its achievements means which fact. Two different guides can then use one [save map](../docs/SAVE-MAPS.md).

```json
{"version": 3, "game": "My Game", "links": {
  "mg-ach-0001": "story/the-slaver",
  "mg-ach-0002": {"all": ["side/rescues/the-fallen", "side/rescues/unleashed"]},
  "mg-ach-0003": {"some": ["collect/one", "collect/two", "collect/three"], "least": 2},
  "mg-ach-0004": {"fact": "number/towers", "least": 10}}, "names": {"mg-ach-0001": "Case Closed"}}
```

That's all a guide needs. When it's added, the dashboard puts `facts` and `sources` in from the map it has of that game, with only what the guide uses. In those, `items` are facts instead of achievements. `{"any": […]}` is done when one of them is. An achievement made of several facts gets its date when the last one that counts was done.

## The guide's side

Copy `save-sync.js` into the tracker's main script. It adds and raises, leaves alone what you untick, keeps the first sync free of made-up dates and pop-ups, and does nothing outside a dashboard. The tracker gives it four small things:

```js
SaveSync.start({
  kept: state.saveSync = state.saveSync || {},
  level: id => id in ITEMS ? (state.done[id] ? state.done[id].level || 1 : 0) : undefined,
  set: (id, value, at) => { state.done[id] = {level: value, at}; },
  finish: (ids, quiet) => { save(); recompute(); publish(); draw(); if (!quiet) popUps(); },
});
```

An achievement without a date is published with `earnedAt: null`, so that Your Overlay stays quiet about it too.

If the IDs are achievements rather than things to tick (as in a list of unlocks), `set` marks the achievement as earned.

## What it can't read

- Encrypted saves, and saves packed in a way of the game's own.
- Saves kept only online, or inside an app from the Microsoft Store.
- A game's memory. If something never gets written to a file, it can't be seen.

## The rules

- Off until it's turned on, for each game, on the PC the game is on. If a newer guide wants other files, it asks again.
- It only reads. It never changes, moves or locks anything.
- Never a game with anti-cheat. Playing online with friends in a game without it is fine.
- If any part of a map is wrong, the whole map is ignored. A map from a ready-made guide that isn't verified is ignored too.
- Which folder the game is in stays on that PC. It isn't in a backup, and no guide, friend or phone gets it.
- It ticks while the guide is open, and catches up the next time it's opened.
