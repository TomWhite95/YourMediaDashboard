# Project Gotham Racing 2: achievement injector (beta)

> **⚠ Beta, for testing only.** It replaces the game's program file. It hasn't been tested through a full playthrough, and it may not work or may stop the game from starting. Use it at your own risk, and only if you're happy to undo it.

It puts the 183 achievements (1000 G) of the [ready-made guide](https://github.com/TomWhite95/YourMediaDashboard/issues/32) into the game, where they unlock by themselves as you play.

## What you need

- The unofficial PC port of Project Gotham Racing 2, [pgr2-recomp](https://github.com/hk21x/pgr2-recomp), **version 1.6.4 only**, on Windows. It doesn't work on an Xbox, in an emulator or with any other version.
- [Python 3](https://www.python.org/downloads/), to make the modified file from your own copy. The port's program is not included here.
- The Paris and Long Beach Booster Packs, for the achievements that use them.

## Install

1. Close the game.
2. Make a folder called `guide-achievements` in the port's `PGR2` folder, next to `play`, and put the four files from this page in it: `patch.py`, `guide-achievements.json` and the two `.bat` files.
3. Open a command prompt in that folder and run:

   ```
   python patch.py ..\play\PGR2.exe PGR2-guide.exe
   ```

4. Run **1 Install guide achievements.bat**. It checks that you have the right version, and copies your original program and unlocks to a `backup` folder first.
5. Start the game. The first start takes about 30 seconds longer. The list is under **F1 → Achievements**.

**To undo it,** run **2 Undo.bat**.

## Good to know

- The port's own 64 achievements are replaced while this is installed. Undo brings them back, with your unlocks.
- Your save game is not changed. What it has already done unlocks when your profile loads, all with that day's date.
- This doesn't tick the guide in your dashboard. Automatic achievements for the guide are in beta testing, for dev build only (not public). They work without this injector, are working correctly, and haven't been tested to 100% completion. See [#51](https://github.com/TomWhite95/YourMediaDashboard/issues/51).
- An update of the port removes it.
- Antivirus software may object to a modified program.
- The port's author has nothing to do with this. If something goes wrong, undo it first, and tell us [here](https://github.com/TomWhite95/YourMediaDashboard/issues/51), not them.
