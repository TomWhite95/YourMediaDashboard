# Building the installer

You need Python 3.10+, Node 22.13+ and Go 1.22+. Any operating system works; the result is for 64-bit Windows.

```
python tools/build.py
```

The installer appears in `build/`, next to its SHA-256 fingerprint.

| Option | What it does |
|---|---|
| `--bundle-python` | Puts Python inside, so installing works offline. Without it, setup downloads Python from python.org and checks its fingerprint. |
| `--no-overlay` | Leaves the overlay out, for a much smaller file |
| `--electron FOLDER` | Uses an unzipped Electron for Windows you already have |

## Releasing with GitHub

Change `VERSION` and push. When the tests are green, either draft a new release on GitHub with a matching tag (`v` and the version) and publish it, or push the tag yourself:

```
git tag v1.10.0
git push origin v1.10.0
```

[The release workflow](../.github/workflows/release.yml) runs the tests, and builds the installer on Windows, which takes a few minutes. It attaches the installer to the release you published, or to a new **draft** if there isn't one yet. Try a draft, then publish it.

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
