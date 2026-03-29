#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de test du proxy Frida pour la détection de carte Dofus Retro.

Usage:
    python scripts/test_fritm_map.py [--port 5555] [--mode attach|spawn] [--dofus "C:\\...\\Dofus.exe"]

- Mode attach: Lance Dofus manuellement, puis exécute ce script. Le hook s'attache au processus.
- Mode spawn: Le script lance Dofus avec le hook actif (indique --dofus).

Nécessite: pip install fritm frida
"""

import sys
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.experimental.fritm_map_proxy import FritmMapProxy, get_map_coordinates, FRITM_AVAILABLE


def main() -> int:
    if not FRITM_AVAILABLE:
        print("fritm non installé. Exécute: pip install fritm frida")
        return 1

    parser = argparse.ArgumentParser(description="Test du proxy Frida Dofus Retro")
    parser.add_argument("--port", type=int, default=5555, help="Port du proxy")
    parser.add_argument("--mode", choices=["attach", "spawn"], default="attach",
                        help="attach: hook un Dofus déjà lancé | spawn: lancer Dofus")
    parser.add_argument("--dofus", type=str, default="", help="Chemin Dofus.exe (pour mode spawn)")
    parser.add_argument("--process", type=str, default="",
                        help="Nom du processus ou PID (ex: DofusRetro.exe ou 1234). Sinon essaie DofusRetro.exe, Dofus.exe.")
    args = parser.parse_args()

    if args.mode == "spawn" and not args.dofus:
        print("Mode spawn requiert --dofus \"C:\\chemin\\vers\\Dofus.exe\"")
        return 1

    proxy = FritmMapProxy(
        port=args.port,
        dofus_path=args.dofus or None,
        mode=args.mode,
        process_name=args.process or None,
    )
    if not proxy.start():
        print("Impossible de démarrer le proxy Frida.")
        return 1

    proc_info = f", process={args.process}" if args.process else ""
    print(f"Proxy Frida démarré (port {args.port}, mode {args.mode}{proc_info})")
    print("En attente de connexion Dofus... (entre en jeu ou change de carte)")
    print("Note: Désactive le proxy système (127.0.0.1:5555) pour éviter la confusion.")
    print("Ctrl+C pour arrêter.\n")

    try:
        last_coords = None
        while True:
            coords = get_map_coordinates()
            if coords != last_coords:
                last_coords = coords
                if coords:
                    print(f"  [OK] Carte détectée: [{coords[0]}, {coords[1]}]")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nArrêt...")
    finally:
        proxy.stop()
        print("Proxy arrêté.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
