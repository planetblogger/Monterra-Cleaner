# Monterra Cleaner

> **English:** [README.md](README.md)

Entfernt, was Programme unter Linux Mint / Cinnamon zurücklassen – vor allem entfernte Programme, Widgets und Erweiterungen der **Monterra**-Reihe. Leichtgewichtig (Python und GTK 3, nichts läuft im Hintergrund) und im Look der übrigen Monterra-Apps.

![Monterra Cleaner](previews/01-title.jpg)

> **Nur für Linux Mint 27 Cinnamon (Wayland).** Alle Apps der Monterra-Serie sind ausschließlich für Linux Mint 27 Cinnamon (Wayland) entwickelt und optimiert. Es gibt keinen X11-Support mehr.

| Monterra-Rückstände | Flatpak |
|---|---|
| ![Monterra-Rückstände](previews/02-monterra-leftovers.jpg) | ![Flatpak](previews/03-flatpak.jpg) |
| **System** | **Bereinigt** |
| ![System](previews/04-system.jpg) | ![Bereinigt, dunkles Thema](previews/05-cleaned.jpg) |

## Was er findet

- **Monterra-Rückstände:** Einstellungen, Zwischenspeicher, Menüeinträge, Übersetzungen sowie Einträge in Desktop-Einstellungen, Dock und Standardprogrammen von Monterra Files, Disc Player und Analog Audio Recorder (beide auch unter ihren früheren Namen), AVision Center (früher MultiVision), den Widgets der Extension Suite, dem Wallpaper Pack (4-Seasons, früher Seasons) samt Kopie für den Anmeldebildschirm, Dock, Menüleiste, Sperrbildschirm und Thema, dazu die Fenster-Erweiterungen, die mit Monterra 1.8 weggefallen sind. Nur, wenn das Programm **nicht** mehr installiert ist. Aufnahmen, Bilder, Videos und Musik bleiben immer; Playlists, Profile und Anmeldungen von AVision Center sowie die Hintergrundbilder des Wallpaper Packs werden angeboten, sind aber nie vorausgewählt. Auch ein Motiv, das der Anmeldebildschirm noch zeigt, ist nie vorausgewählt; beim Entfernen kommt der frühere Anmeldebildschirm zurück.
- **Entfernte Programme:** Autostart- und Menüeinträge ohne Programm, Einstellungen entfernter Applets/Desklets/Erweiterungen, Einstellungen von rund 25 bekannten kleinen Programmen.
- **Flatpak:** Ordner in `~/.var/app` und Berechtigungen entfernter Programme, Zwischenspeicher installierter Programme (laufende sind ausgenommen), Menüeinträge und Symbole ins Leere, Laufzeitumgebungen, die kein Programm braucht, abgebrochene Downloads – für dein Konto und mit Passwort systemweit.
- **Zwischenspeicher:** Browser-Caches, Vorschaubilder, altes Sitzungsprotokoll, seit 90 Tagen unbenutzte Caches, Papierkorb.
- **System** (Passwort): heruntergeladene Pakete, Systemprotokoll älter als 14 Tage, Absturzberichte, Einstellungen entfernter Pakete und Kernel.

## Warum das gefahrlos ist

- Ohne deine Bestätigung passiert nichts; jeder Eintrag zeigt genau, welche Dateien gemeint sind.
- Vorausgewählt ist nur, was zu entfernten Monterra-Programmen gehört oder von selbst neu entsteht. Listen, Notizen, eigene Symbole und Programmdaten sind als **Persönlich** gekennzeichnet und nie vorausgewählt.
- Einstellungen wandern in den **Papierkorb**. Geänderte Dateien und Einstellungen werden vorher nach `~/.local/share/monterra-cleaner-log/copies` kopiert.
- Direkt vor dem Bereinigen wird noch einmal gesucht. Was inzwischen installiert oder neu angelegt wurde, bleibt.
- Nur bestimmte Ordner in deinem Benutzerordner dürfen überhaupt angefasst werden; Verknüpfungen wird nicht gefolgt, eingehängte Laufwerke bleiben außen vor. Browser-Caches sind gesperrt, solange der Browser läuft.
- Mit Passwort laufen nur feste Befehle, nie eine Datei aus deinem Benutzerordner. Pakete, deren Entfernen Daten löschen könnte (Datenbanken, Server …), sind ausgenommen.

## Installation

Für Linux Mint 27 mit der Sitzung **Cinnamon (Wayland)**, die du auf dem Anmeldebildschirm wählst. X11 wird nicht unterstützt.

```bash
bash install.sh
```

Ohne Passwort, alles landet in deinem Benutzerordner. Im Terminal: `bash install.sh --text`. Rückstandslos entfernen: `bash install.sh --remove`. Danach steht er im Menü unter **Systemverwaltung**. Benötigt `python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common`, bei Linux Mint schon dabei. `monterra-cleaner --list` zeigt alles im Terminal und ändert nichts.

## Grenzen

Monterras Anpassungen in Firefox- und Thunderbird-Profilen, ein aktiver Anmelde- oder Startbildschirm und Hintergründe des Themas im Bilder-Ordner werden nicht angefasst; die ersten beiden macht das Monterra-Setup („Monterra vollständig entfernen“) rückgängig.

Programme, die nur aus dem entpackten Ordner gestartet werden, gelten als nicht installiert: Einstellungen von Monterra Files, Disc Player, Analog Audio Recorder oder AVision Center erscheinen dann als Rückstand, solange sie nicht laufen.

## Tests

`dbus-run-session -- python3 tests/test_clean.py` (arbeitet in einem künstlichen Benutzerordner, nicht als root).

## Die Monterra-Serie

Ein Look für den ganzen Desktop. Die anderen Apps der Serie:

| App | Was es ist |
|---|---|
| **[Monterra](https://github.com/planetblogger/Monterra)** | Das Theme selbst: hell und dunkel, Dock, Menüleiste, 13 Akzentfarben, Symbole und Hintergründe |
| **[Monterra Files](https://github.com/planetblogger/Monterra-Files)** | Dateimanager mit fünf Ansichten, Schnellvorschau, zwei Bereichen und Tags |
| **[Monterra AVision Center](https://github.com/planetblogger/Monterra-AVision-Center)** | Medienzentrale für Bilder, Videos, Musik, Webradio, IPTV, YouTube und Mediatheken |
| **[Monterra Disc Player](https://github.com/planetblogger/Monterra-Disc-Player)** | DVD- und Blu-ray-Player mit Disc-Menüs |
| **[Monterra Analog Audio Recorder](https://github.com/planetblogger/Monterra-Analog-Audio-Recorder)** | Spielt Schallplatten, Kassetten und Tonbänder ab und nimmt sie auf, mit VU-Metern |
| **[Monterra Extension Suite](https://github.com/planetblogger/Monterra-Extension-Suite)** | Fünf Schreibtisch-Widgets: Wetter, To-Do, Notizen, Uhr, Media Reminder |
| **[Monterra Wallpaper Pack (4-Seasons)](https://github.com/planetblogger/Monterra-Wallpaper-Pack-4-Seasons)** | Acht 4K-Hintergründe mit ruhiger Bewegung, auch für Sperr- und Anmeldebildschirm |

![Die Monterra-Serie](previews/monterra-series.jpg)

## Lizenz

GPL-3.0-or-later. Symbole der Oberfläche: [Phosphor](https://phosphoricons.com) (MIT). Entwickelt mit Unterstützung von KI.
