# Monterra Cleaner

> **English:** [README.md](README.md)

Entfernt, was Programme unter Linux Mint / Cinnamon zurücklassen – vor allem entfernte Programme, Widgets und Erweiterungen der **Monterra**-Reihe. Leichtgewichtig (Python und GTK 3, nichts läuft im Hintergrund) und im Look der übrigen Monterra-Apps.

![Monterra Cleaner](previews/monterra-cleaner.jpg)

| Monterra-Rückstände | Flatpak |
|---|---|
| ![Monterra-Rückstände](previews/leftovers.jpg) | ![Flatpak](previews/flatpak.jpg) |

![Bereinigt, dunkles Thema](previews/cleaned-dark.jpg)

## Was er findet

- **Monterra-Rückstände:** Einstellungen, Zwischenspeicher, Menüeinträge, Übersetzungen sowie Einträge in Desktop-Einstellungen, Dock und Standardprogrammen von Monterra Files, Disc Player (auch unter dem früheren Namen), den Widgets der Extension Suite, Dock, Menüleiste, Fenster-Erweiterungen und Thema. Nur, wenn das Programm **nicht** mehr installiert ist.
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

```bash
bash install.sh
```

Ohne Passwort, alles landet in deinem Benutzerordner. Im Terminal: `bash install.sh --text`. Rückstandslos entfernen: `bash install.sh --remove`. Danach steht er im Menü unter **Systemverwaltung**. Benötigt `python3-gi python3-gi-cairo gir1.2-gtk-3.0 librsvg2-common`, bei Linux Mint schon dabei. `monterra-cleaner --list` zeigt alles im Terminal und ändert nichts.

## Grenzen

Monterras Anpassungen in Firefox- und Thunderbird-Profilen, ein aktiver Anmelde- oder Startbildschirm und Hintergründe im Bilder-Ordner werden nicht angefasst; die ersten beiden macht das Monterra-Setup („Monterra vollständig entfernen“) rückgängig.

Programme, die nur aus dem entpackten Ordner gestartet werden, gelten als nicht installiert: Einstellungen von Monterra Files oder Disc Player erscheinen dann als Rückstand, solange sie nicht laufen.

## Tests

`dbus-run-session -- python3 tests/test_clean.py` (arbeitet in einem künstlichen Benutzerordner, nicht als root).

## Lizenz

GPL-3.0-or-later. Symbole der Oberfläche: [Phosphor](https://phosphoricons.com) (MIT). Entwickelt mit Unterstützung von KI.
