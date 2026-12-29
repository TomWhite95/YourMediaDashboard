# Automatic guides

An automatic guide ticks itself while you play, by reading your game's save. It needs version 5.0 or newer of the dashboard. **This is experimental, so download a backup first.** [How it works, and how to turn it on](GUIDES.md#guides-that-tick-themselves-experimental).

**[See all the automatic guides](https://github.com/TomWhite95/YourMediaDashboard/issues?q=is%3Aissue+label%3Aguide-automatic)**

## Before you get one

Each guide's page has a table that says what's been tested so far. Check two things first:

1. **Exact version.** A save can be written differently in another store's version, or after an update. If yours isn't the one that was tested, check every match before you turn it on.
2. **Still by hand.** Some things aren't in the save, so you tick those yourself.

## How much has been tested

This isn't a mark for how well a guide works. **Hardly** only means that nobody has tried all of it yet. It may well work from start to finish.

| | What it means |
|---|---|
| 🟢 **Finished** | Somebody played to 100% with it, and everything it should tick was ticked |
| 🟡 **Mostly** | The main story was played to the end with it, but not everything else |
| 🟠 **Partly** | It read a real save correctly, partway through the game |
| 🔴 **Hardly** | It's new, so it's only been tried at the start of the game, or with made-up saves |

## For whoever adds one

1. Paste this at the end of the guide's page, and fill it in.
2. Add the label `guide-automatic`. A guide can have more than one label, and an automatic one has all three:
   - `guide` puts it in the dashboard's list.
   - `guide-verified` means the project's owner has checked it. Without it, the dashboard won't let it read a save.
   - `guide-automatic` puts it in the list of automatic guides.
3. Add a line for it to the table on the [main guides page](https://github.com/TomWhite95/YourMediaDashboard/issues/1).

```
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
| **Ticks itself** | 150 of 194 achievements |
| **Still by hand** | 12 ticks: all the collectibles, and "Photo Finish". They unlock the last 44 achievements |
| **When it ticks** | After the game saves, at each checkpoint |
| **Saves you already have** | Work. What you've done is ticked when you turn it on |
| **More than one save** | It uses the newest |
| **Needs mods or a port** | No |
| **Known problems** | None so far |
| **Dashboard version** | 5.0 or newer |
| **Last checked** | 29 December 2026, by TomWhite95 |
```

From version 5.0.2, the dashboard shows this table in its guide search, and people can filter by **Tested**. So keep the names on the left as they are.

For **Still by hand**, count the ticks, not the achievements. One tick can unlock several achievements, or it can take several to unlock one.

For the exact version, give the store, the edition and the version number. The number is usually on the game's title screen. If it isn't, right-click the game's `.exe` and look under **Properties → Details**.

If the game gets an update, change **Tested** to 🔴 **Hardly** until somebody has tried it again.
