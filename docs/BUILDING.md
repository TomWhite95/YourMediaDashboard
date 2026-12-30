# Building the installer

You need Python 3.10+, Node 22.13+ and Go 1.27+. Any operating system works; the result is for 64-bit Windows.

```
python tools/build.py
```

The installer appears in `build/`, next to its SHA-256 fingerprint.

| Option | What it does |
|---|---|
| `--bundle-python` | Puts Python inside, so installing works offline. Without it, setup downloads Python from python.org and checks its fingerprint. |
| `--no-overlay` | Leaves the overlay out, for a much smaller file |
| `--electron FOLDER` | Uses an unzipped Electron for Windows you already have |
| `--no-phone` | Leaves out the phone link |
| `--phone FILE` | Uses a phone link you have already built |
| `--out FOLDER` | Puts the installer somewhere else than `build/` |

## Releasing with GitHub

Change `VERSION` and push. When the tests are green, either draft a new release on GitHub with a matching tag (`v` and the version) and publish it, or push the tag yourself:

```
git tag v6.2.0
git push origin v6.2.0
```

[The release workflow](../.github/workflows/release.yml) runs the tests, and builds the installer on Windows, which takes a few minutes. It attaches the installer to the release you published, or to a new **draft** if there isn't one yet. Try a draft, then publish it.

## The borderless helper

`overlay/src/helper` holds four small Windows files. They're kept in the project so that nobody needs a C compiler to build the installer. Three are made from [`overlay/helper/helper.c`](../overlay/helper/helper.c). To make those yourself, with MinGW-w64 13:

```
overlay/helper/build.sh
```

The same compiler gives the same files, byte for byte.

The fourth, `ddraw-32.dll`, is [cnc-ddraw](https://github.com/FunkyFr3sh/cnc-ddraw) by FunkyFr3sh, built with `make` from commit `279a057`. One line is added, a name that lets the overlay recognise its own file: `__declspec(dllexport) const char YourOverlayHelper[] = "YourOverlayBorderlessHelper cnc-ddraw";`. `ddraw.ini` is what it writes by itself, set to a borderless window.

## How the installer works

`YourMediaDashboardSetup.exe` is a small Go program with a zip of the suite attached to its end. It installs a copy of itself without the zip as `Your Media Dashboard.exe`, which is the control panel and, with `--run`, the background runner.

| | Location |
|---|---|
| Programs | `%LOCALAPPDATA%\Programs\Your Media Dashboard` |
| Your data | `%LOCALAPPDATA%\Your Media Dashboard` |
| Overlay settings | `%APPDATA%\Your Media Dashboard Overlay` |

It changes only the current user's settings: one entry to start with Windows, one in the list of installed apps, and the shortcuts.

To try the wizard on Linux or macOS, build the program for your system (`go build` in `installer/`), attach the zip the same way as `tools/build.py`, and set `YMD_APP` and `YMD_HOME` to test folders.

## Changing the artwork

`python tools/make_art.py` redraws the icons and the hero picture. It needs `pip install cairosvg pillow`.

## What's where, and the tests

| Folder | What it is |
|---|---|
| `dashboard/` | The main server: Python standard library, plain JavaScript |
| `wishlist/` | The price tracker: TypeScript, Node's built-in SQLite |
| `overlay/` | The game overlay: Electron |
| `guide-builder/` | The AI instructions: `shared/`, then one folder per type, then one per voice |
| `dashboard/samples/` | The sample entries, their guides and covers |
| `guides/` | Ready-made guides. Each has an issue with the label `guide`, which is what the dashboard lists |
| `maps/` | Save maps of games. `python tools/maps.py` checks them and writes `list.json`, which is what the dashboard fetches |
| `voices/` | Voices to choose from. `python tools/voices.py` checks them and writes `list.json`, which is what the dashboard fetches |
| `installer/` | Setup, control panel and background runner: Go standard library |
| `phone/` | The phone link: gives your PC an https address through Tailscale. Go, with Tailscale's own library |

```
python dashboard/app.py            # http://127.0.0.1:8790
python tests/test_dashboard.py     # three linked dashboards, end to end
python tests/test_import.py        # what each kind of spreadsheet is understood as
python tests/test_lookup.py        # Wikipedia and cover searches
python tests/test_guidein.py       # finished guides arriving as files, pasted code, halves and mistakes
python tests/test_bulk.py          # Guides for many Steam games at once
python tests/test_covers.py        # The shape of covers, and searching for the matching ones
python tests/test_own.py           # Experimental: libraries people make themselves
python tests/test_noai.py          # Build without AI: reading lists and walkthroughs, 1000 G, and the finished guide
python tests/test_play.py          # guides that tick themselves: what is read, and what never leaves the PC
python tests/test_saves.py         # finding saves, leaving anti-cheat games alone, undo and pausing
python tests/test_remake.py       # one's own version of a finished guide, tried on every guide in this project
python tests/test_maps.py         # one save map for each game: names from clues, two maps in one, guides that share it
python tests/test_learn.py         # learning how a game saves, over a whole made-up playthrough
python tests/test_packs.py         # Deal me a guide: every deck and pack, the dealing, sealed achievements and the fun meter
python tests/test_ready.py         # ready-made guides, against a stand-in for GitHub
python tests/test_update.py        # finding a newer version, against a stand-in for GitHub
python tests/test_phone.py         # the phone link: strangers, codes, linked phones, with a stand-in for Tailscale
python tests/test_several.py       # adding several titles or seasons at once, against a stand-in for TVmaze
node tests/overlay_turns.mjs        # the pop-ups and the G bar: whose turn it is, and moving over to the new layout
node tests/overlay_places.mjs       # pop-ups and the G bar in a place of their own, for each game
node tests/overlay_colours.mjs      # the overlay in the colours of the dashboard
node tests/overlay_pausing.mjs      # which games may be paused: none until chosen, and never one with anti-cheat
node tests/overlay_borderless.mjs   # old games in full screen: what is touched, and what isn't
(cd installer && go test ./...)     # uninstalling takes the borderless helper out
node tests/overlay_games.mjs        # which walkthrough goes with which program
node tests/overlay_titles.mjs       # emulators and collections: chosen by window title
node tests/guide_popups.mjs         # a guide's own pop-ups, with and without the overlay
python tests/test_episodes.py      # episode guides: the list, ticks that last, and what comes next
python tests/test_sharing.py       # what each friend gets to see, and private entries
python tests/test_shelf.py         # statuses, categories, editing several at once, dates from Steam, JSON and ZIP
python tests/test_rooms.py         # clubs, contests and personal challenges, with three linked dashboards
python tests/test_together.py      # FriendSync: ticking things off with a friend, both ways
python tests/test_services.py      # the LEGO library, and lookups described in a file, against a made-up Rebrickable
python tests/test_voices.py        # voices people add, against a stand-in for GitHub
python tests/test_icons.py         # icons in your own colours, and the shortcuts on a real Windows desktop
node --test tests/moods.test.js     # What next?: how it chooses, and the prompt it writes
node --test tests/back.test.js      # the Back button: closing what's open, and going to the page before
node --test tests/titles.test.js    # finding guides: the same game under another title, and typing mistakes
node --test tests/unlocks.test.js   # how the overlay hears of an unlock
python tests/test_steam.py         # sign-in, import, undo and self-ticking guides, against a stand-in for Steam
python tests/test_steamfiles.py    # unlocks read from Steam's own files, with every kind of guide
python tests/test_again.py         # starting a guide again: by hand, from a save, from Steam and from RetroAchievements
python tests/test_tidy.py          # learning where a game keeps things, and the strip above a guide
python tests/test_look.py          # dark mode, a guide's own colours, and the artwork editor. Needs Node
python tests/test_version3.py      # waiting lists, the calendar, ticks from outside a guide, and championships
python tests/test_overlay.py       # friends' pop-ups in the overlay, for several friends at once. Needs Node
node tests/overlay_setup.mjs       # when the overlay offers its first-time setup
node tests/overlay_windows.mjs     # the real Windows calls that notice a game. Only on Windows, after tools/build.py
python tests/live_tv.py            # these three ask the real TVmaze, Steam and other places, so they may fail when those are busy
python tests/live_steam.py
python tests/live_own.py
```

[The achievement format](../guide-builder/shared/GAMERSCORE-CONTRACT.md)
