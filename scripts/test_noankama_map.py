#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test de détection de carte Dofus Retro.

Dofus Retro est une app Electron (multi-process). NoAnkama hook maintenant
tous les processus "Dofus Retro" (le réseau peut tourner dans un child process).

Usage:
    1. Exécute: python scripts/test_noankama_map.py
    2. Lance Dofus Retro (le script attend 2 min max)
    3. Déconnecte-toi puis reconnecte-toi pour forcer une nouvelle connexion
    4. Coords via GDM (MITM) ou OCR si MITM échoue

Prérequis: .NET Framework 4.7.2, MSBuild, Tesseract OCR
Note: NoAnkama cible les processus 64-bit (Dofus Retro).
"""

import ctypes
import ctypes.wintypes
import os
from collections import Counter
from typing import Optional
import sys
import time
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

NOANKAMA_DIR = ROOT / "vendor" / "NoAnkama"
NOANKAMA_EXE = NOANKAMA_DIR / "bin" / "Release" / "NoAnkama.exe"
if not NOANKAMA_EXE.exists():
    NOANKAMA_EXE = NOANKAMA_DIR / "bin" / "Debug" / "NoAnkama.exe"

DOFUS_WINDOW_TITLE = "Dofus Retro"
DOFUS_PROCESS_NAMES = ("Dofus Retro.exe", "DofusRetro.exe", "Dofus.exe")
LAUNCHER_PROCESS_NAMES = ("Ankama Launcher.exe", "zaap.exe")


def _get_running_process_names() -> list[str]:
    """Retourne la liste de tous les noms de processus en cours."""
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10
        )
        if out.returncode != 0:
            return []
        names = []
        for line in out.stdout.splitlines():
            line = line.strip()
            if line.startswith('"'):
                end = line.find('"', 1)
                if end > 1:
                    names.append(line[1:end])
        return names
    except Exception:
        return []


def _is_dofus_running() -> bool:
    """Vérifie si un processus Dofus Retro est en cours d'exécution."""
    names = _get_running_process_names()
    for pname in DOFUS_PROCESS_NAMES:
        if pname in names:
            return True
    return False


def _get_processes_to_hook() -> list[str]:
    """Liste les processus à hooker (Dofus + launcher si présent)."""
    names = _get_running_process_names()
    # Debug: afficher les noms trouvés contenant "dofus" ou "ankama"
    relevant = [n for n in names if "dofus" in n.lower() or "ankama" in n.lower()]
    print(f"  [DEBUG] Processus pertinents trouvés: {relevant}", flush=True)
    procs = []
    for pname in DOFUS_PROCESS_NAMES:
        if pname in names:
            clean = pname.replace(".exe", "")
            procs.append(clean)
            break
    for pname in LAUNCHER_PROCESS_NAMES:
        if pname in names:
            clean = pname.replace(".exe", "")
            if clean not in procs:
                procs.append(clean)
            break
    return procs


def _wait_for_dofus(timeout_sec: int = 120, interval: float = 2.0) -> bool:
    """Attend que Dofus Retro démarre. Retourne True si trouvé."""
    elapsed = 0
    while elapsed < timeout_sec:
        if _is_dofus_running():
            return True
        time.sleep(interval)
        elapsed += interval
    return False


def _find_dofus_hwnd() -> Optional[int]:
    """Trouve le hwnd de la première fenêtre Dofus Retro visible."""
    found = [None]

    def enum_cb(hwnd, _):
        if not ctypes.windll.user32.IsWindowVisible(hwnd):
            return True
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
        if DOFUS_WINDOW_TITLE in buf.value and "Manager" not in buf.value:
            found[0] = hwnd
            return False
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    return found[0]


def build_noankama() -> bool:
    """Build NoAnkama avec MSBuild."""
    csproj = NOANKAMA_DIR / "NoAnkama.csproj"
    if not csproj.exists():
        print("NoAnkama non trouvé dans vendor/NoAnkama")
        return False

    for msbuild in [
        r"C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\MSBuild.exe",
        r"C:\Program Files\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\MSBuild.exe",
        r"C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\MSBuild\Current\Bin\MSBuild.exe",
        "msbuild",
    ]:
        try:
            result = subprocess.run(
                [msbuild, str(csproj), "/p:Configuration=Release", "/v:minimal"],
                capture_output=True,
                text=True,
                cwd=str(NOANKAMA_DIR),
                timeout=60,
            )
            if result.returncode == 0 and NOANKAMA_EXE.exists():
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    print("MSBuild non trouvé. Installe Visual Studio Build Tools.")
    return False


def main() -> int:
    if not build_noankama():
        return 1

    from src.experimental.mitm_map_proxy import (
        MitmMapProxy, get_map_coordinates as get_mitm_coords,
        get_map_coordinates_source, clear_map_coordinates, set_direct_upstream
    )

    try:
        from src.core.map_detector import get_map_coordinates as get_ocr_coords
        OCR_AVAILABLE = True
    except ImportError:
        OCR_AVAILABLE = False

    port = 5555
    set_direct_upstream("dofusretro-co-production.ankama-games.com", 443)
    clear_map_coordinates()
    proxy = MitmMapProxy(host="127.0.0.1", port=port)
    if not proxy.start():
        print("Impossible de démarrer le proxy (port peut-être utilisé).")
        return 1

    print(f"Proxy démarré sur 127.0.0.1:{port}")
    print("En attente de connexions Dofus...", flush=True)

    if not _is_dofus_running():
        print("Dofus Retro non détecté. En attente (2 min max)...")
        if not _wait_for_dofus():
            print("Timeout: Dofus Retro introuvable. Lance-le puis relance ce script.")
            proxy.stop()
            return 1
        print("Dofus Retro détecté !")

    processes_to_hook = _get_processes_to_hook()
    print(f"Hook NoAnkama sur: {', '.join(processes_to_hook)} (tous les processus)")
    if not OCR_AVAILABLE:
        print("⚠️ OCR non disponible (pytesseract, opencv).")
    else:
        print("Détection carte: MITM TLS (GDM) ou OCR si besoin")
    print()

    log_path = ROOT / "debug-2b5ce7.log"
    env = os.environ.copy()
    env["DEBUG_LOG_PATH"] = str(log_path.resolve())

    noankama_procs: list[subprocess.Popen] = []
    for proc_name in processes_to_hook:
        p = subprocess.Popen(
            [str(NOANKAMA_EXE), "--process", proc_name, "--port", str(port), "--all"],
            cwd=str(NOANKAMA_DIR),
            stdin=subprocess.PIPE,
            stdout=sys.stdout,
            stderr=sys.stderr,
            env=env,
        )
        noankama_procs.append(p)
        threading.Thread(target=p.wait, daemon=True).start()

    def any_noankama_running():
        return any(p.poll() is None for p in noankama_procs)

    try:
        last_coords = None
        recent_ocr: list = []
        WINDOW_SIZE = 5  # Vote majoritaire sur les N dernières lectures (réduit erreurs OCR)

        while any_noankama_running():
            coords = get_mitm_coords()
            src = get_map_coordinates_source()
            from_mitm = src == "mitm"
            if coords is None and OCR_AVAILABLE:
                hwnd = _find_dofus_hwnd()
                if hwnd:
                    coords = get_ocr_coords(hwnd)
                from_mitm = False
            if coords is not None:
                if from_mitm:
                    if coords != last_coords:
                        last_coords = coords
                        print(f"  [GDM] Carte: [{coords[0]}, {coords[1]}]")
                else:
                    recent_ocr.append(coords)
                    if len(recent_ocr) > WINDOW_SIZE:
                        recent_ocr.pop(0)
                    if len(recent_ocr) >= 3:
                        [(stable_coords, _)] = Counter(recent_ocr).most_common(1)
                        if stable_coords != last_coords:
                            last_coords = stable_coords
                            print(f"  [OCR] Carte: [{stable_coords[0]}, {stable_coords[1]}]")
            else:
                recent_ocr.clear()
            time.sleep(0.25)
    except KeyboardInterrupt:
        print("\nArrêt...")
    finally:
        proxy.stop()
        for p in noankama_procs:
            if p.poll() is None:
                p.terminate()
        print("Terminé.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
