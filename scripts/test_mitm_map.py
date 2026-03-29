#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de test du proxy MITM pour la détection de carte Dofus Retro.

Usage:
    python scripts/test_mitm_map.py [--port 5555]

Configure Dofus Retro pour utiliser un proxy HTTP:
    - Proxy: 127.0.0.1
    - Port: 5555 (ou celui spécifié)

Ou via les paramètres système (Proxy Windows) pointant vers 127.0.0.1:5555

Le script affiche les coordonnées extraites dès qu'une carte est détectée.
"""

import sys
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.experimental.mitm_map_proxy import MitmMapProxy, get_map_coordinates


def main() -> int:
    parser = argparse.ArgumentParser(description="Test du proxy MITM Dofus Retro")
    parser.add_argument("--port", type=int, default=5555, help="Port d'écoute du proxy")
    parser.add_argument("--host", default="127.0.0.1", help="Interface d'écoute")
    args = parser.parse_args()

    proxy = MitmMapProxy(host=args.host, port=args.port)
    if not proxy.start():
        print("Impossible de démarrer le proxy (port peut-être déjà utilisé).")
        return 1

    print(f"Proxy MITM démarré sur {args.host}:{args.port}")
    print("⚠️ LIMITATION CONNUE: Dofus Retro n'utilise pas le proxy système.")
    print("   Les connexions reçues seront d'autres apps (Chrome, etc.).")
    print("   Le trafic Dofus est chiffré (TLS) - on ne peut pas lire GDM.")
    print("   LeafMITM utilise Frida pour hooker le jeu avant le chiffrement.")
    print("Appuie sur Ctrl+C pour arrêter.\n")

    print("État du test:")
    print("  - Proxy démarré → OK si tu vois ce message")
    print("  - Connexion reçue → Dofus passe bien par le proxy (affiché par le proxy)")
    print("  - Carte détectée → Les coordonnées [x, y] s'affichent quand tu es en jeu\n")

    try:
        last_coords = None
        first_wait = True
        while True:
            coords = get_map_coordinates()
            if coords != last_coords:
                last_coords = coords
                if coords:
                    print(f"  [OK] Carte détectée: [{coords[0]}, {coords[1]}]")
                elif first_wait:
                    print("  En attente... (connecte Dofus avec le proxy, puis entre en jeu)")
                    first_wait = False
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nArrêt...")
    finally:
        proxy.stop()
        print("Proxy arrêté.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
