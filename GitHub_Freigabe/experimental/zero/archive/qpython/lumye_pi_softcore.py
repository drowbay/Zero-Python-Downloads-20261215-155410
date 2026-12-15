#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lumÿè Soft-Pi Core + Radio Engine (QPython Version)

Funktionen:
- Soft-Pi-Banner (unsere virtuelle Raspberry-Pi-KI)
- Sven's Logic (0,1, ~, fx) ganz simpel
- Radio-Ordner scannen und lumye_radio.m3u bauen
"""

import os
import time
import math

# ===============================
# 1. Basis-Konfiguration
# ===============================

# Hier liegen deine Radio-Dateien (MP3, WAV, OGG ...):
RADIO_DIR = "/sdcard/lumye_radio"

# Name der Playlist, die wir automatisch bauen:
PLAYLIST_PATH = os.path.join(RADIO_DIR, "lumye_radio.m3u")

AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".flac", ".ogg")


# ===============================
# 2. Sven's Logic – Mini-Version
# ===============================

class LumiBit(object):
    def __init__(self, value, soft=False, fx=1.0):
        """
        value : 0 oder 1
        soft  : True  -> ~0 oder ~1
        fx    : Vertrauensfaktor 0.0–1.0
        """
        self.value = int(value)
        self.soft = bool(soft)
        self.fx = float(fx)

    def __str__(self):
        base = str(self.value)
        if self.soft:
            base = "~" + base
        if abs(self.fx - 1.0) > 1e-6:
            base = "%s@fx=%.2f" % (base, self.fx)
        return base


def demo_lumi_bits():
    bits = [
        LumiBit(1),
        LumiBit(1, soft=True),
        LumiBit(0),
        LumiBit(0, soft=True, fx=0.6),
        LumiBit(1, fx=0.3),
    ]
    print(" [LumiBits Demo]")
    for b in bits:
        print("   ", str(b))


# ===============================
# 3. WaveEngine – nur zum Spaß
# ===============================

def wave_mix(t, freq=1.0, fx=0.8):
    """
    Kleiner Mix aus sin und cos – kann man später für Modulation benutzen.
    """
    val = math.sin(2 * math.pi * freq * t) + math.cos(2 * math.pi * freq * t)
    return val * fx


def demo_wave():
    print("\n [WaveEngine Demo]")
    for t in [0.0, 0.25, 0.5, 0.75, 1.0]:
        val = wave_mix(t, freq=1.0, fx=0.8)
        print("   t=%.2f -> mix=%.3f" % (t, val))


# ===============================
# 4. Radio-Engine
# ===============================

def scan_radio_files():
    """
    Sucht alle Audio-Dateien in RADIO_DIR.
    """
    if not os.path.isdir(RADIO_DIR):
        print(" (!) Radio-Ordner nicht gefunden:", RADIO_DIR)
        return []

    files = []
    for name in os.listdir(RADIO_DIR):
        lower = name.lower()
        if lower.endswith(AUDIO_EXTS):
            files.append(name)

    files.sort()
    return files


def build_playlist():
    """
    Erzeugt / aktualisiert lumye_radio.m3u im RADIO_DIR.
    """
    files = scan_radio_files()
    if not files:
        print(" (!) Keine Audiodateien in", RADIO_DIR)
        return False

    try:
        f = open(PLAYLIST_PATH, "w", encoding="utf-8")
    except TypeError:
        # Fallback für ältere QPython-Versionen ohne encoding-Arg
        f = open(PLAYLIST_PATH, "w")

    f.write("#EXTM3U\n")
    for name in files:
        full_path = os.path.join(RADIO_DIR, name)
        f.write(full_path + "\n")
    f.close()

    print(" [Radio] Playlist gebaut:")
    print("   ", PLAYLIST_PATH)
    print("   Tracks:", len(files))
    return True


# ===============================
# 5. Soft-Pi-Banner & Main-Loop
# ===============================

def soft_pi_banner():
    print("==========================================")
    print("   Lumÿè Soft-Pi 4  •  QPython Edition")
    print("   Virtual Raspberry-Pi-KI auf Android")
    print("==========================================")
    print("  RADIO_DIR :", RADIO_DIR)
    print("  PLAYLIST  :", PLAYLIST_PATH)
    print("==========================================\n")


def main():
    soft_pi_banner()
    demo_lumi_bits()
    demo_wave()

    print("\n [Radio] Baue/aktualisiere Playlist ...")
    ok = build_playlist()

    if ok:
        print("\n ✅ Lumÿè-Radio ist bereit.")
        print("    Öffne jetzt in deinem Musik-Player:")
        print("    ->", PLAYLIST_PATH)
        print("    (Shuffle + Repeat = KI-Radio-Modus)\n")
    else:
        print("\n ⚠️ Lege ein paar MP3/WAV-Dateien in den Ordner:")
        print("    ->", RADIO_DIR)
        print("    und starte dieses Script nochmal.\n")

    # Kleine Pause, damit man die Ausgabe lesen kann,
    # wenn QPython das Fenster schnell schließt.
    time.sleep(3)


if __name__ == "__main__":
    main()