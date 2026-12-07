"""
Build-Skript fuer Tonuino-Manager
Erstellt mit PyInstaller eine standalone Programmdatei und packt sie
plattformspezifisch (Windows-Installer, .deb-Paket + AppImage, .dmg-Abbild).
"""

import subprocess
import sys
import os
import platform
import re
import shutil
import time
import urllib.request
from pathlib import Path


def get_version() -> str:
    """Liest die Versionsnummer aus src/core/__init__.py (einzige Quelle im
    Projekt). Liest den Text nur per Regex statt zu importieren, damit das
    Build-Skript nicht von den Laufzeit-Abhaengigkeiten (PyQt6 etc.) abhaengt."""
    init_file = Path("src/core/__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', init_file)
    if not match:
        raise RuntimeError("Konnte __version__ nicht in src/core/__init__.py finden")
    return match.group(1)


def clean_build():
    """Raeumt alte Build-Ordner auf"""
    build_dir = Path("build")
    dist_dir = Path("dist")
    
    if build_dir.exists():
        shutil.rmtree(build_dir)
        print("Build-Ordner geloescht")
    
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
        print("Dist-Ordner geloescht")


def binary_name() -> str:
    """Name der von PyInstaller erzeugten Programmdatei (mit .exe unter
    Windows, ohne Endung unter Linux/macOS)"""
    return "Tonuino-Manager.exe" if sys.platform == "win32" else "Tonuino-Manager"


def create_binary():
    """Erstellt die Programmdatei mit PyInstaller (muss auf jeder Zielplattform
    separat ausgefuehrt werden - PyInstaller kompiliert nicht plattformuebergreifend)"""

    # Spec-Datei verwenden
    spec_file = "Tonuino-Manager.spec"

    args = [
        sys.executable, "-m", "PyInstaller",
        spec_file,
        "--clean",
        "--noconfirm",
    ]

    print("Erstelle Programmdatei...")
    print(f"Kommando: {' '.join(args)}")

    result = subprocess.run(args, capture_output=False)

    if result.returncode == 0:
        print("\n" + "="*50)
        print("ERFOLG! Programmdatei erstellt.")
        print("="*50)
        if sys.platform == "darwin":
            # macOS baut im onedir-Modus (PyInstaller-Vorgabe fuer .app-Bundles,
            # siehe Tonuino-Manager.spec) - dist/Tonuino-Manager ist hier ein
            # Ordner, die eigentliche App entsteht als dist/Tonuino-Manager.app.
            print("\nDer Programmordner befindet sich in: dist/Tonuino-Manager/")
            print("Die App-Bundle wird daraus erstellt in: dist/Tonuino-Manager.app")
        else:
            print(f"\nDie Datei befindet sich in: dist/{binary_name()}")
    else:
        print("\nFEHLER beim Erstellen der Programmdatei!")
        sys.exit(1)


def find_inno_setup_compiler() -> str:
    """Sucht den Inno Setup Kommandozeilen-Compiler (ISCC.exe)"""
    candidates = [
        shutil.which("ISCC"),
        shutil.which("ISCC.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def create_windows_installer():
    """Erstellt den Windows-Installer mit Inno Setup (registriert sich
    automatisch korrekt fuer 'Apps & Features' in den Windows-Einstellungen)"""
    iscc = find_inno_setup_compiler()
    if not iscc:
        print("\nHINWEIS: Inno Setup (ISCC.exe) wurde nicht gefunden - "
              "Installer wird uebersprungen.")
        print("Installierbar unter: https://jrsoftware.org/isdl.php")
        return

    version = get_version()
    print(f"Erstelle Installer mit Inno Setup (Version {version})...")
    result = subprocess.run(
        [iscc, f"/DMyAppVersion={version}", "installer.iss"],
        capture_output=False
    )

    if result.returncode == 0:
        print("\n" + "="*50)
        print("ERFOLG! Installer erstellt.")
        print("="*50)
        print(f"\nDer Installer befindet sich in: dist/Tonuino-Manager-{version}-Setup.exe")
    else:
        print("\nFEHLER beim Erstellen des Installers!")
        sys.exit(1)


def create_linux_package():
    """Erstellt ein .deb-Paket (Menueintrag, Icon-Integration, sauberes
    Deinstallieren via 'apt remove'/'dpkg -r') - analog zum Windows-Installer.

    dpkg-deb ist auf Debian/Ubuntu (und damit dem ubuntu-latest CI-Runner)
    bereits Teil des Basissystems, genauso wie Inno Setup bereits auf
    windows-latest vorinstalliert ist - kein zusaetzliches Tool noetig.
    Einschraenkung: laeuft nativ nur auf Debian/Ubuntu-basierten Distros. Fuer
    andere Distros (Fedora, Arch, ...) siehe create_linux_appimage()."""
    dist_dir = Path("dist")
    binary_file_name = binary_name()
    version = get_version()
    package_name = "tonuino-manager"
    arch = "amd64"

    pkg_root = dist_dir / "deb-build"
    if pkg_root.exists():
        shutil.rmtree(pkg_root)

    bin_dir = pkg_root / "usr" / "bin"
    icons_root = pkg_root / "usr" / "share" / "icons" / "hicolor"
    icon_dir = icons_root / "1024x1024" / "apps"
    desktop_dir = pkg_root / "usr" / "share" / "applications"
    debian_dir = pkg_root / "DEBIAN"
    for directory in (bin_dir, icon_dir, desktop_dir, debian_dir):
        directory.mkdir(parents=True, exist_ok=True)

    shutil.copy2(dist_dir / binary_file_name, bin_dir / package_name)
    os.chmod(bin_dir / package_name, 0o755)

    icon_src = Path("src/resources/icon.png")
    if icon_src.exists():
        shutil.copy2(icon_src, icon_dir / f"{package_name}.png")
    # Kleinere Groessen (von tools/make_icons.py vorskaliert), damit Menues und
    # Taskleisten eine passend scharfe Variante waehlen koennen
    for small_icon in sorted(Path("packaging/linux-icons").glob("icon-*.png")):
        size = small_icon.stem.split("-")[1]
        target_dir = icons_root / f"{size}x{size}" / "apps"
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(small_icon, target_dir / f"{package_name}.png")

    desktop_content = f"""[Desktop Entry]
Type=Application
Name=Tonuino-Manager
Comment=Tonuino SD-Karten und RFID-Karten verwalten
Exec={package_name}
Icon={package_name}
Terminal=false
Categories=AudioVideo;Audio;
"""
    (desktop_dir / f"{package_name}.desktop").write_text(desktop_content, encoding="utf-8")

    # Depends: pcscd/libpcsclite1 werden zur Laufzeit fuer den RFID-Zugriff
    # (PC/SC-Stack) benoetigt, libpulse0 fuer den Audio-Player (QtMultimedia) -
    # nicht nur zum Bauen, apt installiert sie beim Installieren des Pakets
    # automatisch mit.
    control_content = f"""Package: {package_name}
Version: {version}
Section: sound
Priority: optional
Architecture: {arch}
Depends: pcscd, libpcsclite1, libpulse0
Maintainer: Tonuino-Manager <tonuino-manager@localhost>
Homepage: https://github.com/donschoof/tonuino-manager
Description: Tonuino SD-Karten und RFID-Karten verwalten
 Tonuino-Manager verwaltet SD-Karten (Ordner/Dateien für den DIY-Audio-
 Player Tonuino) und die zugehörigen RFID-Karten.
"""
    (debian_dir / "control").write_text(control_content, encoding="utf-8")

    archive_name = f"{package_name}_{version}_{arch}.deb"
    archive_path = dist_dir / archive_name
    # --root-owner-group: setzt root:root-Eigentuemerschaft im Paket, ohne
    # dass der Build selbst als root laufen muss (wichtig fuer CI ohne sudo).
    result = subprocess.run(
        ["dpkg-deb", "--build", "--root-owner-group", str(pkg_root), str(archive_path)],
        capture_output=False,
    )
    shutil.rmtree(pkg_root)

    if result.returncode != 0:
        print("\nFEHLER beim Erstellen des .deb-Pakets!")
        sys.exit(1)

    print("\n" + "="*50)
    print("ERFOLG! Linux-Installer (.deb) erstellt.")
    print("="*50)
    print(f"\nPaket: dist/{archive_name}")
    print(f"Installation: sudo apt install ./{archive_name}")
    print(f"Deinstallation: sudo apt remove {package_name}")


def find_appimagetool() -> str:
    """Sucht appimagetool, laedt es bei Bedarf nach dist/ herunter. Anders als
    dpkg-deb ist es kein Teil des Basissystems - auch nicht auf dem
    ubuntu-latest CI-Runner."""
    local_copy = Path("dist/appimagetool-x86_64.AppImage")
    for candidate in (shutil.which("appimagetool"), local_copy):
        if candidate and Path(candidate).exists():
            return str(candidate)

    print("Lade appimagetool herunter...")
    url = (
        "https://github.com/AppImage/AppImageKit/releases/download/"
        "continuous/appimagetool-x86_64.AppImage"
    )
    local_copy.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, local_copy)
    os.chmod(local_copy, 0o755)
    return str(local_copy)


def create_linux_appimage():
    """Erstellt ein AppImage (einzelne portable Datei, kein root/apt zum
    Ausfuehren noetig) - Alternative zum .deb-Paket fuer Distros ohne APT
    (Fedora, Arch, ...). Baut auf demselben PyInstaller-Onefile-Binary wie
    das .deb-Paket auf (siehe create_linux_package), appimagetool muss das
    Binary also nur noch in die von ihm erwartete AppDir-Ordnerstruktur
    einsortieren.

    appimagetool liegt selbst als AppImage vor und wuerde sich normalerweise
    per FUSE einhaengen - auf GitHub-Actions-Runnern ist das nicht verfuegbar.
    APPIMAGE_EXTRACT_AND_RUN=1 umgeht das: appimagetool entpackt sich dann
    selbst in einen temporaeren Ordner statt sich einzuhaengen."""
    dist_dir = Path("dist")
    binary_file_name = binary_name()
    version = get_version()
    app_name = "tonuino-manager"

    appdir = dist_dir / "AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)

    bin_dir = appdir / "usr" / "bin"
    icons_root = appdir / "usr" / "share" / "icons" / "hicolor"
    desktop_dir = appdir / "usr" / "share" / "applications"
    for directory in (bin_dir, desktop_dir):
        directory.mkdir(parents=True, exist_ok=True)

    shutil.copy2(dist_dir / binary_file_name, bin_dir / app_name)
    os.chmod(bin_dir / app_name, 0o755)

    icon_src = Path("src/resources/icon.png")
    if icon_src.exists():
        # appimagetool verlangt Icon UND .desktop-Datei zusaetzlich auf
        # oberster AppDir-Ebene, nicht nur im FHS-Pfad darunter
        shutil.copy2(icon_src, appdir / f"{app_name}.png")
    for small_icon in sorted(Path("packaging/linux-icons").glob("icon-*.png")):
        size = small_icon.stem.split("-")[1]
        target_dir = icons_root / f"{size}x{size}" / "apps"
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(small_icon, target_dir / f"{app_name}.png")

    desktop_content = f"""[Desktop Entry]
Type=Application
Name=Tonuino-Manager
Comment=Tonuino SD-Karten und RFID-Karten verwalten
Exec={app_name}
Icon={app_name}
Terminal=false
Categories=AudioVideo;Audio;
"""
    desktop_file_name = f"{app_name}.desktop"
    (desktop_dir / desktop_file_name).write_text(desktop_content, encoding="utf-8")
    shutil.copy2(desktop_dir / desktop_file_name, appdir / desktop_file_name)

    # AppRun ist der Einstiegspunkt, den das fertige AppImage beim Start ausfuehrt
    (appdir / "AppRun").symlink_to(Path("usr") / "bin" / app_name)

    appimagetool = find_appimagetool()
    archive_name = f"Tonuino-Manager-{version}-x86_64.AppImage"
    archive_path = dist_dir / archive_name
    if archive_path.exists():
        archive_path.unlink()

    env = os.environ.copy()
    env["ARCH"] = "x86_64"
    env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
    print(f"Erstelle AppImage (Version {version})...")
    result = subprocess.run(
        [appimagetool, str(appdir), str(archive_path)],
        capture_output=False,
        env=env,
    )
    shutil.rmtree(appdir)

    if result.returncode != 0:
        print("\nFEHLER beim Erstellen des AppImage!")
        sys.exit(1)

    print("\n" + "="*50)
    print("ERFOLG! Linux-AppImage erstellt.")
    print("="*50)
    print(f"\nAbbild: dist/{archive_name}")
    print(f"Ausfuehren: chmod +x {archive_name} && ./{archive_name}")


def macos_arch_label() -> str:
    """Lesbares Architektur-Suffix fuer den DMG-Dateinamen. platform.machine()
    liefert auf Apple Silicon 'arm64', auf Intel-Macs 'x86_64' - beide CI-Legs
    (macos-latest/arm64 und macos-15-intel) erzeugen sonst identisch benannte
    dmg-Dateien, was beim gemeinsamen Veroeffentlichen in einem GitHub-Release
    zum Namenskonflikt fuehrt."""
    return "arm64" if platform.machine() == "arm64" else "intel"


def create_macos_package():
    """Erstellt ein .dmg-Abbild mit der App-Bundle und einem Alias auf
    /Applications (Standard-Verteilungsformat auf macOS: Nutzer oeffnen das
    .dmg und ziehen die App per Drag & Drop nach /Applications) - analog zum
    Windows-Installer bzw. .deb-Paket.

    hdiutil ist Teil jedes macOS-Systems (auch des macos-latest CI-Runners),
    kein Zusatz-Tool noetig. Die App wird vor dem Verpacken ad-hoc signiert
    (kostenlos, kein Apple Developer Account noetig) - das ist NICHT dasselbe
    wie eine echte Codesignatur: Gatekeeper zeigt beim ersten Start trotzdem
    die "nicht verifizierter Entwickler"-Warnung, die sich nur per Rechtsklick
    > "Oeffnen" umgehen laesst. Fuer eine echte Freigabe ohne diese Warnung
    waeren ein kostenpflichtiger Apple Developer Account (99 $/Jahr) und
    Notarization noetig. Der Nutzen der Ad-hoc-Signatur liegt anderswo: Auf
    Apple Silicon (arm64) verlangt macOS ueberhaupt eine Signatur, um Code
    auszufuehren, und eine explizite Signatur vermeidet "App ist beschaedigt"-
    Fehler, die bei unsignierten, kopierten/verschobenen Bundles auftreten
    koennen."""
    dist_dir = Path("dist")
    version = get_version()
    app_name = "Tonuino-Manager.app"
    app_path = dist_dir / app_name

    if not app_path.exists():
        print(f"\nFEHLER: {app_path} nicht gefunden - App-Bundle wurde nicht erstellt.")
        sys.exit(1)

    # qt.conf nach Contents/Resources kopieren - OHNE das crasht die gefrorene
    # App beim Start zuverlaessig (EXC_BAD_ACCESS in einem Qt6-internen
    # Static-Initializer, der beim Laden von QtCore.abi3.so ueber
    # CFBundleCopyBundleURL versucht die Bundle-Pfade aufzuloesen - auf einem
    # echten Intel-Mac empirisch reproduziert und durch dieses qt.conf
    # behoben: Qt findet dann seine Pfade darueber, statt ueber die
    # fehlerhafte CFBundle-Erkennung). Muss VOR dem Signieren passieren, sonst
    # ist die Codesignatur (die alle Bundle-Dateien versiegelt) hinterher
    # ungueltig. Contents/MacOS/qt.conf allein reicht nicht - Qt sucht bei
    # App-Bundles zusaetzlich/stattdessen in Contents/Resources.
    resources_dir = app_path / "Contents" / "Resources"
    qt_conf_src = Path("src/resources/qt.conf")
    if qt_conf_src.exists():
        shutil.copy2(qt_conf_src, resources_dir / "qt.conf")

    print("Signiere App-Bundle (ad-hoc, kein Apple Developer Account noetig)...")
    result = subprocess.run(
        ["codesign", "--force", "--deep", "--sign", "-", str(app_path)],
        capture_output=False,
    )
    if result.returncode != 0:
        print("\nFEHLER beim Signieren des App-Bundles!")
        sys.exit(1)

    dmg_root = dist_dir / "dmg-build"
    if dmg_root.exists():
        shutil.rmtree(dmg_root)
    dmg_root.mkdir(parents=True)

    shutil.copytree(app_path, dmg_root / app_name)
    os.symlink("/Applications", dmg_root / "Applications")

    archive_name = f"Tonuino-Manager-{version}-{macos_arch_label()}.dmg"
    archive_path = dist_dir / archive_name
    if archive_path.exists():
        archive_path.unlink()

    print(f"Erstelle DMG-Abbild (Version {version})...")
    # hdiutil create schlaegt auf den macOS-CI-Runnern gelegentlich mit
    # "Resource busy" fehl, weil Spotlight (mds/mdworker) den gerade erst
    # per copytree/codesign geschriebenen dmg_root-Ordner kurzzeitig sperrt.
    # Kein echter Fehler im Build - ein paar Sekunden warten und erneut
    # versuchen behebt es zuverlaessig.
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        result = subprocess.run(
            [
                "hdiutil", "create",
                "-volname", "Tonuino-Manager",
                "-srcfolder", str(dmg_root),
                "-ov", "-format", "UDZO",
                str(archive_path),
            ],
            capture_output=False,
        )
        if result.returncode == 0:
            break
        if attempt < max_attempts:
            print(f"hdiutil create fehlgeschlagen (Versuch {attempt}/{max_attempts}), erneuter Versuch in 5s...")
            time.sleep(5)

    shutil.rmtree(dmg_root)

    if result.returncode != 0:
        print("\nFEHLER beim Erstellen des .dmg-Abbilds!")
        sys.exit(1)

    print("\n" + "="*50)
    print("ERFOLG! macOS-Installer (.dmg) erstellt.")
    print("="*50)
    print(f"\nAbbild: dist/{archive_name}")
    print(f"Installation: .dmg oeffnen und {app_name} nach /Applications ziehen")


if __name__ == "__main__":
    print("="*50)
    print(f"  Tonuino-Manager {get_version()} - Build")
    print("="*50)
    print()
    
    # Alten Build saeubern
    clean_build()

    # Programmdatei erstellen
    create_binary()

    # Plattformspezifische Paketierung
    if sys.platform == "win32":
        create_windows_installer()
    elif sys.platform.startswith("linux"):
        create_linux_package()
        create_linux_appimage()
    elif sys.platform == "darwin":
        create_macos_package()
    else:
        print(f"\nHINWEIS: Keine Paketierung fuer Plattform '{sys.platform}' "
              "eingerichtet - nur die Programmdatei wurde erstellt.")

    print("\n" + "="*50)
    print("Build abgeschlossen!")
    print("="*50)
    print(f"\nSchau im 'dist'-Ordner nach den erzeugten Dateien ({binary_name()} und ggf. Installer/Paket).")
