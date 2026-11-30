# Tonuino-Manager

Ein hübsches Tool zum Verwalten von Tonuino SD-Karten und RFID-Karten für Windows, Linux und macOS.

![Tonuino-Manager](docs/screenshot.png)

## Features

- **SD-Karten-Verwaltung**: Tonuino-Ordnerstruktur wird automatisch erkannt; Ordner anlegen (nächste freie Nummer) und löschen
- **Tracks**: hinzufügen, löschen, umsortieren (Mehrfachauswahl wie in Apple Mail) – dabei lückenlos neu nummeriert (001.mp3, 002.mp3, …); auch `001_Titel.mp3` wird erkannt. Maximal 255 Tracks pro Ordner
- **Player**: Tracks direkt anhören, inkl. Playbar mit Cover, Titel/Interpret/Album, Lautstärke und Stumm-Schalter
- **Audio-Konvertierung**: MP3, WAV, FLAC, OGG, AAC, WMA, M4A, OPUS werden automatisch nach MP3 konvertiert (FFmpeg enthalten), Tags/Cover bleiben erhalten
- **Lautstärke angleichen**: misst die Lautheit je Track (LUFS) und gleicht sie per fester Verstärkung + Spitzenpegel-Begrenzung an – der TonUINO ignoriert ReplayGain-Tags, daher nötig
- **Metadaten-Editor**: ID3-Tags und Cover bearbeiten oder per leerem Feld entfernen
- **Ordnername & Cover**: aus Album-Tag und Cover des ersten Tracks, direkt in der Ordneransicht änderbar
- **SD-Karte bereinigen**: entfernt alles außerhalb der Tonuino-Struktur und nummeriert lückenlos neu; Ordnernummern bleiben erhalten, damit RFID-Karten gültig bleiben (mit Vorschau und Sicherheitsabfrage)
- **RFID-Programmierung**: Ordner- und Admin-Karten per ACR122U oder direkt über den TonUINO (siehe [RFID-Karten](#rfid-karten))
- **Updates**: Prüfung beim Start (abschaltbar) oder manuell, Download gegen GitHubs SHA-256-Prüfsumme verifiziert
- **Design**: Hell/Dunkel umschaltbar (Menü „Einstellungen“, wirkt nach Neustart)

## Installation

Fertige Builds auf der [Releases-Seite](https://github.com/donschoof/tonuino-manager/releases/latest) – keine Python-Installation nötig, FFmpeg ist enthalten.

| System | Datei | Hinweise |
| --- | --- | --- |
| Windows | `Tonuino-Manager-<Version>-Setup.exe` | Installer, deinstallierbar über *Apps & Features* |
| macOS (Apple Silicon) | `Tonuino-Manager-<Version>-arm64.dmg` | App nach `/Applications` ziehen, beim ersten Start [Quarantäne entfernen](#hinweis-zur-signatur-macos) |
| macOS (Intel) | `Tonuino-Manager-<Version>-intel.dmg` | wie oben |
| Linux (Debian/Ubuntu) | `tonuino-manager_<Version>_amd64.deb` | `sudo apt install ./tonuino-manager_<Version>_amd64.deb` |

Portable Programmdateien gibt's über den [lokalen Build](#eigene-builds).

### Hinweis zur Signatur (macOS)

Die App ist nur ad-hoc signiert (kein Apple Developer Account). Gatekeeper meldet deshalb „beschädigt“ – die Datei ist in Ordnung:

```bash
xattr -cr /Applications/Tonuino-Manager.app
```

## SD-Karten-Format

```
SD-Karte/
├── 01/ … 99/   → Tonuino-Ordner mit 001.mp3, 002.mp3, …
├── mp3/        → Systemordner (Ansagen), wird nicht umsortiert
└── advert/     → Systemordner (Advert), wird nicht umsortiert
```

Anzeigename und Cover eines Ordners kommen aus den ID3-Tags des ersten Tracks, sonst „Ordner NN“ bzw. einer `cover.jpg`/`cover.png`/`folder.jpg`/`folder.png`/`front.jpg` im Ordner.

**SD-Karte bereinigen** löscht unwiderruflich alles außer `01`–`99`, `mp3`, `advert` und deren MP3-Inhalten (inkl. macOS-Metadaten wie `.DS_Store`), entfernt leere Ordner und nummeriert lückenlos neu – Ordnernummern bleiben stabil. Vorher gibt's eine Vorschau und eine Warnung, falls das Laufwerk nicht wie eine typische SD-Karte aussieht (kein Wechseldatenträger oder über 32 GB).

## RFID-Karten

Unterstützt werden MIFARE Mini, Classic 1K/4K sowie Ultralight/NTAG21x – der Kartentyp wird automatisch erkannt.

- **Ordnerkarten**: Ordner plus einer der Wiedergabemodi der TonUINO-Firmware (Hörspiel, Album, Party, Einzel, Hörbuch, die „von-bis“-Varianten, Hörbuch einzel, Wiederhole, Quiz, Memory, Bluetooth an/aus, Teekesselchen)
- **Admin-Karten**: öffnen das Admin-Menü am TonUINO

Programmierweg wählbar im Menü **Einstellungen → RFID-Leser**:

- **ACR122U** (Standard): USB-Reader, alle Funktionen inkl. Löschen einzelner Karten
- **TonUINO (seriell)**: schreibt über den per USB verbundenen TonUINO und dessen eigenen Leser, kein extra Reader nötig. Voraussetzung: [TonUINO-TNG](https://github.com/tonuino/TonUINO-TNG) mit `#define SerialInputAsCommand`, TonUINO im Leerlauf/pausiert. Löschen nicht möglich.

Zusätzlich aktivierbar: **Standalone (Ordner manuell eingeben)** – fragt die Ordnernummer per Dialog ab, statt den ausgewählten Ordner der geladenen SD-Karte zu übernehmen. Funktioniert mit beiden Programmierwegen.

## Entwicklung

Python 3.10+ und ein venv (auf aktuellem Debian/Ubuntu ohnehin Pflicht, siehe [PEP 668](https://peps.python.org/pep-0668/)):

```bash
git clone https://github.com/donschoof/tonuino-manager.git
cd tonuino-manager
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt   # nur zum Starten reicht requirements.txt
python main.py
```

`pyscard` wird je nach System beim Installieren gebaut:

- **Windows**: nichts weiter nötig
- **Linux** (Debian/Ubuntu-Namen):
  ```bash
  sudo apt install pcscd libpcsclite1 libpcsclite-dev swig \
    libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 \
    libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 \
    libxcb-xinerama0 libegl1 libpulse0 libva2 libva-drm2
  ```
- **macOS**: Xcode Command Line Tools und `swig` (sonst bricht `pip install` bei `pyscard` ab):
  ```bash
  xcode-select --install
  brew install swig
  ```

### Eigene Builds

Im aktivierten venv (mit `requirements-dev.txt`):

```bash
python build_package.py
```

Erkennt das Betriebssystem und legt das Ergebnis in `dist/` ab – muss auf jeder Zielplattform separat laufen. Version aus [src/core/\_\_init\_\_.py](src/core/__init__.py).

- **Windows**: `Tonuino-Manager.exe` (portabel) + Setup via [Inno Setup](https://jrsoftware.org/isdl.php) (oder `Build_Package.bat`)
- **Linux**: `Tonuino-Manager` (portabel) + `.deb` (benötigt `dpkg-deb`)
- **macOS**: `Tonuino-Manager.app` + `.dmg` (`arm64`/`intel`, je nach Build-Rechner)

Tests und Lint lokal:

```bash
python -m pytest -q
python -m pyflakes src main.py tests
```

CI baut jeden Push/PR auf Windows, Linux und macOS (arm64 + Intel), lintet, testet und startet die App headless als Smoketest ([build.yml](.github/workflows/build.yml)).

## Lizenz

GNU General Public License v3.0 (GPLv3), siehe [LICENSE](LICENSE).

Grund: PyQt6 (GPLv3) und mutagen (GPLv2-or-later) werden direkt im Code genutzt und beim Build fest in die Programmdatei eingebunden – eine permissive Lizenz für den eigenen Code ließe sich damit nicht halten, da verteilte Binaries dieser Art unter der GPL als kombiniertes Werk gelten.

Die Releases enthalten außerdem FFmpeg (über [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)) als separat aufgerufenes Programm. Der unter Windows gebündelte Build (FFmpeg 7.1 „essentials“ von [gyan.dev](https://www.gyan.dev/ffmpeg/builds/)) ist mit `--enable-gpl --enable-version3` gebaut, also ebenfalls GPLv3; Quellcode/Lizenztext bei [ffmpeg.org](https://ffmpeg.org/download.html). Linux-/macOS-Builds stammen ebenfalls aus imageio-ffmpeg, wurden hier aber nicht auf ihre Lizenz geprüft.

Enthält [Material Symbols](https://github.com/google/material-design-icons) (Apache License 2.0, siehe `src/resources/fonts/MaterialIcons-LICENSE.txt`).
