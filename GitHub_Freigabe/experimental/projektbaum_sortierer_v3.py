#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-Projektbaum V3: vorsichtige Inventur und Projektkopien für Termux.

Keine Dateien werden gestartet, verschoben, überschrieben oder gelöscht.
Unklare Dateien und wahrscheinliche Bibliotheken werden nur dokumentiert.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import unicodedata
from collections import Counter, defaultdict

HOME = Path.home()
SHARED = HOME / "storage" / "shared"
TARGET = (SHARED if SHARED.is_dir() else HOME) / "Zero_Projektbaum_V3"

# Nie alte Baum-Ergebnisse, App-Systemverzeichnisse oder versteckte/private
# Ordner wieder einsammeln. Kein Zugriff auf .Topsecret oder .local.
SKIP_DIRS = {
    ".git", ".github", ".svn", ".hg", ".venv", "venv", "env", "__pycache__",
    "site-packages", "dist-packages", "node_modules", "build", "dist", ".gradle",
    ".idea", ".cache", "cache", "tmp", "temp", "android", "python3.13",
    "python3.12", "python3.11", "python3.10", "zero_projektbaum",
    "zero_projektbaum_v3", "zero_projektbaum_v2", "zero_projektbaum_v1",
    "lost.dir", "$recycle.bin", "system volume information",
}
GENERIC_DIRS = {
    "01_blender", "02_pydroid", "10_projektkern", "99_pruefen", "00_inventur",
    "android_speicher", "termux_home", "zero_projekte", "blender", "pydroid",
    "downloads", "download", "documents", "scripts", "script", "src", "lib",
    "code", "module", "modules", "app", "apps", "python", "qpython", "project3",
    "projects3", "os", "szbpackz", "originals", "archive", "releases", "backup",
}

# Kategorie, Projektname, eindeutige Stichwörter aus Dateiname oder Verzeichnis.
# Enthält absichtlich keine breiten Begriffe wie "test", "python" oder "ki".
RULES = [
    ("01_Musik_Audio", "Zero_Music_Studio", ("zeromusicstudio", "zero_music_studio", "sequencer", "zeropulse", "serummusic")),
    ("01_Musik_Audio", "Beatz_AI", ("beatzai", "beatz_ai")),
    ("01_Musik_Audio", "Lumye_Radio", ("lumye_radio", "lumyeradio", "build_lumye_playlist", "ki_radio")),
    ("01_Musik_Audio", "Sonifikation", ("sonification", "sonifikation", "soundengine")),
    ("02_Spiele", "PoPPi_Arena", ("poppi", "holocore", "schere_stein_papier")),
    ("03_Astronomie_UAP", "Stellar_Perspective", ("stellar_perspective", "stellarPerspective")),
    ("03_Astronomie_UAP", "Sternatlas", ("sternatlas", "star_charts", "starcharts")),
    ("03_Astronomie_UAP", "UAP_Medien", ("uap_medien", "uap_lumi", "ufo", "uap_analyse")),
    ("03_Astronomie_UAP", "SternChaos", ("sternchaos", "sternwachstum", "galaxyrotation", "galaxyrotstion")),
    ("03_Astronomie_UAP", "Astro_Simulationen", ("space_weather_sim", "planetarium", "orbital_blender", "moonScale")),
    ("04_Physik_Chemie", "MSM_SpinFoam", ("msm_spinfoam", "msmemotional", "meinmsm", "msm", "msmfeld", "msmsfa", "msm_sf", "spinfoam", "spin_foam", "3dspinfoam", "peakwedge", "spin_wedges", "msnde")),
    ("04_Physik_Chemie", "Offenraum_DSL", ("offenraum", "dsls", "raumenergieverzerrung", "zustandsfaser", "innen_aussen_dimensionsmodell")),
    ("04_Physik_Chemie", "Kalium_Membran_Ionen", ("kalium", "ionen", "ionfield", "ion_field", "iontransport", "ionentransport", "couplemembrain", "membran", "zero_ion_field")),
    ("04_Physik_Chemie", "FeldEnergie", ("feldenergie", "spacefieldviewer(sfv)", "energiezustand", "energiedichte", "energiedichte", "energie_zyklus", "enerfiezyklus", "teilchenimfeld", "schwingingenergie")),
    ("04_Physik_Chemie", "Emergenz", ("emergenz", "emergent", "fantasyemergenz", "materietransition", "mattertransition", "living_field", "five_layer", "five_layers")),
    ("04_Physik_Chemie", "Quanten_Bloch", ("bloch", "qubit", "quantenslice", "quanten", "interferenz", "intefferenz", "inefferenz", "duperposition", "tron_grid")),
    ("04_Physik_Chemie", "Gravitation_Raumzeit", ("gravitation", "gravity", "raumzeit", "geodaeten", "hawking", "blackhole", "black_hole", "singularitaet", "fuenf_beobachter", "fuenfbeobachter", "zeitlinie", "zeitmodell")),
    ("04_Physik_Chemie", "CosmoField", ("cosmofield", "cosmoslab", "cosmiclab", "cosmolab", "cfde", "newtonplus", "kuramoto", "brane_dynamo", "bulk_string")),
    ("04_Physik_Chemie", "ZERO_PENTA", ("zero_penta", "penta_research", "penta_v")),
    ("04_Physik_Chemie", "Plasma_Photonen", ("plasma", "photon", "neutron", "laser", "strahlung", "solar_ray", "sun_ray")),
    ("04_Physik_Chemie", "Resonanz_Material", ("resonanz", "wasser_eis_lava", "wasserfall", "phasenriss", "fasenriss", "zustandsenergie", "zustands_energie")),
    ("04_Physik_Chemie", "Energie_Simulation", ("energie_zustand", "zustandsquantenordnungsmodell", "zustandsquanten", "dunkleenergie", "eenergie", "qos_cli")),
    ("05_Bild_Video_Messung", "Blender_3D", ("blender_particle", "blender_hilbert", "blender_cross", "delta_orbital", "blender_ray", "raytrace", "raytracing", "3dspinfoam")),
    ("05_Bild_Video_Messung", "Fotoanalyse_Widgets", ("zerocore_fotos", "fotos_recherche", "foto_android", "foto_reader", "take_picture", "patch_malen", "zerocore_wildlife", "tier_doku")),
    ("05_Bild_Video_Messung", "Bild_Visualisierung", ("image_analyse", "pixelmessung", "video_analyse", "foto_messung")),
    ("06_Android_Windows_Termux", "PNNA_PSX_Emulator", ("pnna", "psx", "mips_core", "disc_check")),
    ("06_Android_Windows_Termux", "MetalBarrel", ("metalbarrel", "metal_barrel", "barrel_drei", "barrel_", "barrelpna")),
    ("06_Android_Windows_Termux", "ZeroCore_Software", ("zerocore_depth", "depth_check", "zerocore_industrie", "zerocore_app", "zerocore_v0", "zero_core")),
    ("06_Android_Windows_Termux", "ZeroGeo", ("zerogeo", "zero_geo", "atlas.py", "zerolink_telemetry")),
    ("06_Android_Windows_Termux", "DOSBox_Termux", ("zero_dosbox", "singularitaet_termux")),
    ("06_Android_Windows_Termux", "Sicherheit_Systemdiagnose", ("metalunderscorebarrel", "watchtower", "lumi_dnslog", "lumi_netlog", "lumi_inwatch")),
    ("07_KI_Sprache", "Lumi_Zero_System", ("lumye", "lumora", "lumi_bridge", "lumi_link_bridge", "lumi-system", "lumi_zero", "lumiundzero", "chatki", "ki_advisor", "ki_dev", "ki_investigation", "toy_ki", "lumye_os")),
    ("07_KI_Sprache", "Mini_Execution_Pattern", ("meps", "mep_runner", "mepstate", "mini_execution_pattern")),
    ("08_Daten_Visualisierung", "SpaceFieldViewer", ("spacefieldviewer_comparative", "spacefield_viewer", "spacefieldviewer", "sfv", "ms_viewer", "visualization_737", "tirxyfieldview")),
    ("08_Daten_Visualisierung", "ZeroCore_Visual_Lab", ("zerocore_visual_lab", "visual-lab", "cosmiclabdashboard", "qos_tricorder")),
    ("08_Daten_Visualisierung", "Diagramme_Analyse", ("vergleich_ms_sfv", "vergleichsmodell", "vergleichsprogram", "welt_system_radar", "stellar_perspective_3d")),
    ("09_Automatisierung_Tools", "Skriptarchiv", ("archivieren", "skriptarchiv", "projektbaum_sortierer")),
    ("09_Automatisierung_Tools", "Automatisierung", ("tasker", "merger_allegra", "merge_allegra", "miniguiweb")),
]

# Grenzfälle: bekannte Drittanbieter-Module in flach kopierten Python-Paketen.
VENDOR_FILES = {
    "pyplot.py", "pylab.py", "imagefilter.py", "imagedraw.py", "imagefont.py",
    "imageops.py", "imageenhance.py", "pngimageplugin.py", "jpegimageplugin.py",
    "gifimageplugin.py", "backend_agg.py", "backend_qt.py", "backend_svg.py",
    "font_manager.py", "arrayprint.py", "numeric.py", "fromnumeric.py",
    "numpy.py", "axis.py", "axes3d.py", "mathtext.py", "ticker.py",
    "artist.py", "legend.py", "rcsetup.py", "matlib.py", "sphinxext.py",
    "pip.py", "setup.py", "wheel.py", "pkg_resources.py", "matplotlib.py",
}
VENDOR_PATTERNS = (
    re.compile(r"^(?:test_|_)(?!$)", re.I),
    re.compile(r"^(?:backend_|Image\w*Plugin|T_S_I_|C_F_F_|V_A_R_|G_\w+_)", re.I),
)
STD_MODULES = set(getattr(sys, "stdlib_module_names", ()))


def norm(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(text)).casefold() if ch.isalnum() and ord(ch) < 128)


def sanitize(text: str) -> str:
    return re.sub(r"[^\w.()\-]+", "_", text, flags=re.UNICODE).strip("._")[:100] or "unbenannt"


def has_key(value: str, key: str) -> bool:
    return norm(key) in norm(value)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for data in iter(lambda: handle.read(256 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def scan_roots():
    roots = []
    if SHARED.is_dir():
        roots.append(("Android_Speicher", SHARED.resolve()))
    roots.append(("Termux_Home", HOME.resolve()))
    return roots


def private_name(name: str) -> bool:
    """Private Ordner bleiben unangetastet (auch bei nicht-versteckten Namen)."""
    return any(flag in name.casefold() for flag in ("private", "secret", "vault", "credential", "password", "apikey", "api_key", "tokenstore"))


def walk_scripts(root: Path, excluded: Path, errors: list[str]):
    def onerror(err):
        if len(errors) < 40:
            errors.append(str(err))

    for folder, dirs, files in os.walk(root, topdown=True, followlinks=False, onerror=onerror):
        base = Path(folder)
        keep = []
        for d in sorted(dirs):
            sub = base / d
            if (d.startswith(".") or d.casefold() in SKIP_DIRS
                    or private_name(d)
                    or d.casefold().startswith("zero_projektbaum")
                    or sub.is_symlink()):
                continue
            try:
                rp = sub.resolve()
            except OSError:
                continue
            if rp == excluded or excluded in rp.parents:
                continue
            keep.append(d)
        dirs[:] = keep
        for name in sorted(files):
            file = base / name
            if not name.lower().endswith(".py") or file.is_symlink() or private_name(name):
                continue
            try:
                if file.is_file():
                    yield file
            except OSError as err:
                if len(errors) < 40:
                    errors.append(f"{file}: {err}")


def classify(path: Path, root: Path):
    rel = path.relative_to(root)
    parent_parts = rel.parts[:-1]
    name = path.name

    # Lange, spezifische Dateinamen priorisieren: "lumye_radio" vor "lumye".
    matches = []
    for theme, project, keys in RULES:
        file_keys = [k for k in keys if has_key(path.stem, k)]
        parent_keys = [k for k in keys if any(has_key(part, k) for part in parent_parts)]
        if file_keys or parent_keys:
            # Knappe Dateisignale nicht stärker gewichten als echte Projektordner.
            best_len = max(len(norm(k)) for k in file_keys + parent_keys)
            score = (100 if file_keys else 70) + min(best_len, 30)
            matches.append((score, theme, project, file_keys, parent_keys))
    if not matches:
        return "99_Noch_Zuordnen", "Unklar", False, "keine_Projektkennung", None
    matches.sort(key=lambda v: v[0], reverse=True)
    _, theme, project, file_keys, parent_keys = matches[0]
    project_anchor = None
    if parent_keys:
        # Nimm den tiefsten spezifischen Projekt-Unterordner, nicht Android_Speicher.
        for i in range(len(parent_parts) - 1, -1, -1):
            part = parent_parts[i]
            if part.casefold() in GENERIC_DIRS:
                continue
            if any(has_key(part, k) for k in parent_keys):
                project_anchor = i
                break
    return theme, project, True, "Projektkennung", project_anchor


def library_reason(path: Path, root: Path, known: bool, anchor):
    rel = path.relative_to(root)
    dirs = [p.casefold() for p in rel.parts[:-1]]
    name = path.name
    lower = name.casefold()
    if any(p in SKIP_DIRS for p in dirs):
        return "Bibliotheksverzeichnis"
    # Wenn der Name nur wegen eines allgemein benannten Bibliotheksmoduls matcht,
    # ist das kein ausreichender Nachweis einer Eigenentwicklung.
    if lower in VENDOR_FILES:
        return "bekannter_Bibliotheksname"
    if re.match(r"^(?:Image\w*Plugin|backend_[a-z0-9_]+|_[a-z0-9_]+)\.py$", name, re.I):
        return "typischer_Bibliotheksmodulname" if anchor is None else None
    if (path.stem in STD_MODULES or lower in ("__init__.py", "__main__.py", "__version__.py")) and anchor is None:
        return "Python_Standardmodul_oder_Paketdatei"
    if anchor is None and (re.match(r"^test_[a-z0-9_]+\.py$", name, re.I)
                           or re.match(r"^[A-Z](?:_[A-Z0-9]+){2,}_?\.py$", name)):
        return "wahrscheinliche_Bibliotheks_Testdatei"
    # Auch wenn ein Paket im Pfad "Blender" heißt: keine pauschale Aufnahme.
    return None


def path_inside_project(path: Path, root: Path, anchor):
    rel = path.relative_to(root)
    if anchor is not None:
        # Unterordner innerhalb des spezifischen Projektes erhalten.
        return Path(*rel.parts[anchor + 1:])
    return Path(path.name)


def save_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=fieldnames, delimiter=";")
        w.writeheader()
        for row in rows:
            w.writerow({key: row.get(key, "") for key in fieldnames})


def run():
    parser = argparse.ArgumentParser(description="Zero-Projektbaum V3: sichere Projektauswahl")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--scan", action="store_true", help="nur inventarisieren (Standard)")
    group.add_argument("--sort", action="store_true", help="erkannte Projektdateien kopieren")
    group.add_argument("--test", action="store_true", help="nur die V3-Regeln mit Beispielen testen")
    args = parser.parse_args()
    if args.test:
        for filename in ("MSMEmotional_v6.py", "SpaceFieldViewer_ComparativeModel_SplitScreen_v5_nebula_analysis.py", "pyplot.py", "lumye_radio_engine.py", "ZeroCore_PNNA_PSX_Complete_v0_2/pnna_psx_bios.py"):
            path = Path("/tmp/Zero_Projekte") / filename
            theme, project, known, why, anchor = classify(path, Path("/tmp"))
            reject = library_reason(path, Path("/tmp"), known, anchor)
            print(filename, "=>", project if not reject else "Bibliothek", f"({theme})")
        return 0

    dest = TARGET.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    discovered = set()
    entries = []
    errors = []
    skipped_vendor = []
    skipped_review = []
    copied = Counter()
    projects = Counter()
    duplicates = Counter()
    content_in_project = {}  # (Thema, Projekt, SHA) -> Kopie
    roots = scan_roots()
    for label, root in roots:
        if not root.is_dir():
            continue
        print("Durchsuche:", root, flush=True)
        for path in walk_scripts(root, dest, errors):
            try:
                absolute = str(path.resolve())
                if absolute in discovered:
                    continue
                discovered.add(absolute)
                theme, project, known, reason, anchor = classify(path, root)
                vendor = library_reason(path, root, known, anchor)
                status = ""
                output = ""
                digest = ""
                if vendor:
                    status = "BIBLIOTHEK_AUSGESPART"  # Nur im Bericht
                    reason = vendor
                    skipped_vendor.append(str(path))
                elif not known:
                    status = "PRUEFEN_KEINE_KOPIE"
                    skipped_review.append(str(path))
                else:
                    projects[(theme, project)] += 1
                    if args.sort:
                        digest = sha256(path)
                        dedup_key = (theme, project, digest)
                        if dedup_key in content_in_project:
                            status = "DUPLIKAT_KEINE_KOPIE"
                            output = str(content_in_project[dedup_key])
                            duplicates[project] += 1
                        else:
                            subrel = path_inside_project(path, root, anchor)
                            target = dest / theme / project / subrel
                            # Gleicher Name mit anderem Inhalt: beide erhalten.
                            if target.exists() and sha256(target) != digest:
                                target = target.with_name(target.stem + "__" + digest[:10] + target.suffix)
                            if target.exists():
                                status = "BEREITS_VORHANDEN" if sha256(target) == digest else "KONFLIKT"
                            else:
                                target.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(path, target)
                                status = "KOPIERT"
                                copied[project] += 1
                            output = str(target)
                            if status != "KONFLIKT":
                                content_in_project[dedup_key] = target
                    else:
                        status = "PROJEKT_ERKANNT_NICHT_KOPIERT"
                entries.append({
                    "Status": status, "Thema": theme, "Projekt": project,
                    "Datei": path.name, "Originalpfad": str(path),
                    "Kopie": output, "SHA256": digest, "Begruendung": reason,
                })
            except (OSError, ValueError, UnicodeError) as err:
                if len(errors) < 80:
                    errors.append(f"{path}: {err}")

    columns = ["Status", "Thema", "Projekt", "Datei", "Originalpfad", "Kopie", "SHA256", "Begruendung"]
    save_csv(dest / "datei_index.csv", columns, entries)
    save_csv(dest / "pruefen.csv", columns, (r for r in entries if r["Status"].startswith("PRUEFEN")))
    save_csv(dest / "bibliotheken_ausgespart.csv", columns, (r for r in entries if r["Status"].startswith("BIBLIOTHEK")))

    lines = [
        "Zero Projektbaum V3 - Uebersicht", "==============================", "",
        f"Modus: {'SORTIEREN' if args.sort else 'INVENTUR / NUR PRUEFEN'}",
        f"Eindeutige Fundstellen: {len(entries)}",
        f"Erkannte Projektdateien: {sum(projects.values())}",
        f"Wahrscheinliche Bibliotheksdateien ausgespart: {len(skipped_vendor)}",
        f"Unklare Dateien (nur Pruefliste): {len(skipped_review)}",
        f"Neue Projektkopien: {sum(copied.values())}",
        f"Inhaltlich gleiche Projektdateien ohne zweite Kopie: {sum(duplicates.values())}",
        "", "Projekte und erkannte Dateien:",
    ]
    for (theme, project), count in sorted(projects.items()):
        lines.append(f"  {theme} / {project}: {count}")
    lines += ["", "Hinweise:",
              "- Originale und Projektbaum V2 bleiben unveraendert.",
              "- Versteckte, private und als secret/vault benannte Ordner wurden ausgelassen.",
              "- Bibliotheken und unklare Dateien werden NICHT kopiert.",
              "- Doppelte Inhalte werden nur INNERHALB desselben Projekts zusammengefasst.",
              "- Ordnerstruktur folgt erkannten Projektunterordnern; Imports ggf. pruefen.",
              "- ZIP-Dateien werden NICHT geoeffnet.",
              f"- Fehler beim Lesen: {len(errors)}"]
    (dest / "projekt_uebersicht.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if args.sort:
        tree = ["Zero Projektbaum V3", "==================", ""]
        for folder, dirs, files in os.walk(dest):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            rel = Path(folder).relative_to(dest)
            # Nur tatsächliche eigene Python-Projekte im Baum zeigen.
            if not any(name.lower().endswith(".py") for name in files) and not dirs:
                continue
            depth = len(rel.parts)
            tree.append("  " * depth + ("Zero_Projektbaum_V3" if depth == 0 else Path(folder).name) + "/")
            for f in sorted(files):
                if f.lower().endswith(".py"):
                    tree.append("  " * (depth + 1) + f)
        (dest / "projektbaum.txt").write_text("\n".join(tree) + "\n", encoding="utf-8")
    if errors:
        (dest / "lesefehler.txt").write_text("\n".join(errors) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines[:10]))
    print("\nUebersicht:", dest / "projekt_uebersicht.txt")
    print("Dateiindex:", dest / "datei_index.csv")
    print("Pruefliste:", dest / "pruefen.csv")
    if args.sort:
        print("Projektbaum:", dest / "projektbaum.txt")
    print("Originale wurden NICHT geloescht, verschoben oder gestartet.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
