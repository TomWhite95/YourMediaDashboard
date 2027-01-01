# Automatic guides

An automatic guide ticks itself while you play, by reading your game's save. It needs version 5.0 or newer of the dashboard, and some guides need a later one. Each guide's page says which. **This is experimental, so download a backup first.** [How it works, and how to turn it on](GUIDES.md#guides-that-tick-themselves-experimental).

**[See all the automatic guides](https://github.com/TomWhite95/YourMediaDashboard/issues?q=is%3Aissue+label%3Aguide-automatic)**

## Before you get one

Each guide's page has a table that says what's been tested so far. Check two things first:

1. **Exact version.** A save can be written differently in another store's version, or after an update. If yours isn't the one that was tested, check every match before you turn it on.
2. **Still by hand.** Some things aren't in the save, so you tick those yourself.

## How much has been tested

This isn't a mark for how well a guide works. **Hardly** only means that nobody has tried all of it yet. It may well work from start to finish.

| | What it means |
|---|---|
| 🟢 **Fully finished** | Somebody played to 100% with it, and everything it should tick was ticked |
| 🟡 **Mostly** | The main story was played to the end with it, but not everything else |
| 🟠 **Partly** | It read a real save correctly, partway through the game |
| 🔴 **Hardly** | It's new, so it's only been tried at the start of the game, or with made-up saves |

## For whoever adds one

### Labels

Every guide has `guide`, which puts it in the dashboard's list, and `guide-verified` once I've checked it. These say where its achievements come from and how they're ticked, and a guide can have more than one:

| Label | What it means |
|---|---|
| None of these | All custom, and ticked off by hand |
| `guide-automatic` | It reads the game's save. Experimental |
| `guide-steam` | It has the game's Steam achievements. They tick themselves when Steam is connected |
| `guide-retro` | It has a RetroAchievements set. It ticks itself when RetroAchievements is connected |
| `guide-blended` | It has custom achievements as well as the official ones. It goes with `guide-steam` or `guide-retro` |

A Steam or RetroAchievements guide only gets `guide-automatic` if it reads the save too. From version 5.0.2, the dashboard's guide search shows these labels and can filter by them.

### Its page

Before a guide goes in, check two things in its file. They apply to every guide, automatic or not:

- **Add to my dashboard** opens `http://127.0.0.1:8790`. A guide made with a dashboard on another port has that port written in it, and the button would do nothing for anybody else. `python tests/test_look.py` finds these.
- The guide builder's note that begins "Hero reference for Stage 1" is gone. With it, **Add a finished guide** takes the guide for the example page.

If a guide reads its save in a way that a changed copy would get wrong, put `<meta name="guide-change" content="No">` with its other tags. **Change it** and **Make my own version** then say it can only be used as it is.

Every guide's page starts the same way, automatic or not. Keep it on one line, or the dashboard shows the wrong words as the guide's description:

```
**[Get the guide](LINK)**. On that page, press the **Download raw file** button above the code.<br><br>**Or install it straight from Your Media Dashboard.** Open **Guides**, pick the game, press **Automatic**, and then **Use it as it is**.
```

Then, for an automatic guide:

1. Paste this into the guide's page, after the list that ends with the artwork, and fill it in. Every guide's page has the first table, automatic or not. In one you only tick by hand, **Achievements** says "Custom, ticked off by hand". In one with official achievements too, it says how many of each, like "Blended: 48 from Steam and 27 custom. 63 of 75 tick themselves, the rest by hand". **Achievement icons** says "Yes, one for each achievement" when the guide has drawings of its own for them (an `achievement-icons` block in its file), and "No" when it hasn't.
2. Add the label `guide-automatic`. A guide can have more than one label, and an automatic one has all three:
   - `guide` puts it in the dashboard's list.
   - `guide-verified` means I've checked it. Without it, the dashboard won't let it read a save.
   - `guide-automatic` puts it in the list of automatic guides.
3. Add a line for it to the table on the [main guides page](https://github.com/TomWhite95/YourMediaDashboard/issues/1). The guide that ticks the most by itself goes first. **Ticks itself** says in bold what it covers, and then how much, such as "**The main game, but not the expansion.** 66% (65 of 99)". The percentage counts extras and expansions too, so on its own it can make a guide look worse than it is. **Still by hand** says what's left, without counting it. **Achievements** says Custom, Steam, RetroAchievements or Blended, the same as its labels. **Achievement icons** says Yes or No.

```
| Online or offline | Achievements | Controller support | Achievement icons |
|---|---|---|---|
| Offline only | Custom. 150 of 194 tick themselves: the whole main story. The rest by hand | Yes, built in | No |

## Automatic achievements

**Experimental.** This guide ticks itself from your game's save. Download a backup before you turn it on.

| | |
|---|---|
| **Tested** | 🟠 Partly |
| **What was tested** | The main story, up to chapter 8 |
| **Not tested yet** | The DLC, and playing to 100% |
| **Exact version** | Steam, Game of the Year Edition, version 1.2.3. That's the current build as of 29/12/2026 |
| **Other versions** | Not tested: GOG, Epic |
| **Program it needs** | Game.exe |
| **Ticks itself** | 150 of 194 achievements: the whole main story, but not the DLC |
| **Still by hand** | All the collectibles, and "Photo Finish" |
| **When it ticks** | After the game saves, at each checkpoint |
| **Saves you already have** | Work. What you've done is ticked when you turn it on |
| **More than one save** | It uses the newest |
| **Needs mods or a port** | No |
| **Known problems** | None so far |
| **Dashboard version** | 5.0 or newer |
| **Last checked** | 29 December 2026, by TomWhite95 |
```

From version 5.0.2, the dashboard shows this table in its guide search, and people can filter by **Tested**. So keep the names on the left as they are, and write the level as it's in the table above. **Fully finished** needs both words: the dashboard shows it as **Fully**, but looks for "finished".

For **Ticks itself**, put the numbers first and then what they cover. Say it in the first paragraph of the page too, in one short sentence, because that's what the dashboard shows as the guide's description. It cuts that off after 300 characters.

For **Still by hand**, say what's left in a few words. Don't count the ticks or the achievements: **Ticks itself** already gives the numbers.

For the exact version, give the store, the edition and the version number. The number is usually on the game's title screen. If it isn't, right-click the game's `.exe` and look under **Properties → Details**.

If the game gets an update, change **Tested** to 🔴 **Hardly** until somebody has tried it again.
