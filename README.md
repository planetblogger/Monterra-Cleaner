# Monterra Cleaner

> **Deutsch:** [README.de.md](README.de.md)

Removes what programs leave behind on Linux Mint / Cinnamon – first of all removed programs, widgets and extensions of the **Monterra** family. Light (Python and GTK 3, nothing runs in the background) and in the look of the other Monterra apps.

![Monterra Cleaner](previews/01-title.jpg)

> **Only for Linux Mint 27 Cinnamon (Wayland).** All apps of the Monterra series are developed and optimised exclusively for Linux Mint 27 Cinnamon (Wayland). There is no X11 support any more.

| Monterra leftovers | Flatpak |
|---|---|
| ![Monterra leftovers](previews/02-monterra-leftovers.jpg) | ![Flatpak](previews/03-flatpak.jpg) |
| **System** | **Cleaned up** |
| ![System](previews/04-system.jpg) | ![Cleaned up, dark theme](previews/05-cleaned.jpg) |

## What it finds

- **Monterra leftovers:** settings, caches, menu entries, translations, entries in the desktop settings, the dock and the default programs of Monterra Files, Disc Player and Analog Audio Recorder (both also under their former names), AVision Center (formerly MultiVision), the Extension Suite widgets, the Wallpaper Pack (4-Seasons, formerly Seasons) with its copy for the login screen, dock, menubar, lock screen and the theme, plus the window extensions that Monterra 1.8 dropped. Only if the program is **not** installed any more. Recordings, pictures, videos and music always stay; the playlists, profiles and sign-ins of AVision Center are offered but never ticked, and so are the wallpapers of the pack. A wallpaper still in use on the login screen is never ticked either; removing it brings the former login screen back.
- **Removed programs:** start and menu entries without a program, settings of removed applets/desklets/extensions, settings of about 25 well-known small programs.
- **Flatpak:** folders in `~/.var/app` and permissions of removed programs, caches of installed ones (running programs are left out), menu entries and icons that lead nowhere, runtimes no program needs, interrupted downloads – for your account and, with the password, the whole system.
- **Caches and trash:** browser caches, preview pictures, old session log, caches unused for 90 days, trash.
- **System** (password): downloaded packages, system log older than 14 days, crash reports, settings of removed packages and kernels.

## Why it is safe

- Nothing happens without your confirmation; every entry shows exactly which files it means.
- Ticked from the start is only what belongs to removed Monterra programs or is built again by itself. Lists, notes, own icons and program data are marked **Personal** and never ticked for you.
- Settings go to the **trash**. Changed files and settings are copied first to `~/.local/share/monterra-cleaner-log/copies`.
- Directly before cleaning everything is searched again. What was installed or created in the meantime stays.
- Only certain folders in your home may be touched at all; links are not followed, mounted drives are left out. Browser caches are locked while the browser runs.
- Only fixed commands run with the password, never a file from your home folder. Packages whose removal could delete data (databases, servers …) are left out.

## Installation

For Linux Mint 27 with the **Cinnamon (Wayland)** session, which you choose on the login screen. X11 is not supported.

```bash
bash install.sh
```

No password needed, everything goes into your home folder. In the terminal: `bash install.sh --text`. Remove without a trace: `bash install.sh --remove`. Afterwards it is in the menu under **Administration**. Needs `python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common`, all part of Linux Mint. `monterra-cleaner --list` shows everything in the terminal and changes nothing.

## Limits

Changes Monterra made in Firefox and Thunderbird profiles, an active login or start screen and the theme’s wallpapers in your picture folder are not touched; the Monterra setup (“Remove Monterra completely”) undoes the former two.

Programs started only from their unpacked folder count as not installed: settings of Monterra Files, Disc Player, Analog Audio Recorder or AVision Center then appear as leftovers while they are not running.

## Tests

`dbus-run-session -- python3 tests/test_clean.py` (works in an artificial home folder, not as root).

## The Monterra series

One look for the whole desktop. The other apps of the series:

| App | What it is |
|---|---|
| **[Monterra](https://github.com/planetblogger/Monterra)** | The theme itself: light and dark, dock, menu bar, 13 accent colours, icons and wallpapers |
| **[Monterra Files](https://github.com/planetblogger/Monterra-Files)** | File manager with five views, quick preview, two panes and tags |
| **[Monterra AVision Center](https://github.com/planetblogger/Monterra-AVision-Center)** | Media centre for pictures, videos, music, web radio, IPTV, YouTube and media libraries |
| **[Monterra Disc Player](https://github.com/planetblogger/Monterra-Disc-Player)** | DVD and Blu-ray player with disc menus |
| **[Monterra Analog Audio Recorder](https://github.com/planetblogger/Monterra-Analog-Audio-Recorder)** | Plays and records vinyl, cassettes and tapes, with VU meters |
| **[Monterra Extension Suite](https://github.com/planetblogger/Monterra-Extension-Suite)** | Five desktop widgets: Weather, To-Do, Notes, Clock, Media Reminder |
| **[Monterra Wallpaper Pack (4-Seasons)](https://github.com/planetblogger/Monterra-Wallpaper-Pack-4-Seasons)** | Eight 4K wallpapers with gentle motion, also for lock and login screen |

![The Monterra series](previews/monterra-series.jpg)

## Licence

GPL-3.0-or-later. Interface icons: [Phosphor](https://phosphoricons.com) (MIT). Developed with the help of AI.
