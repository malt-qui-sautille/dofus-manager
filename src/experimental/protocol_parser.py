"""
Parser du protocole Dofus 1.29 / Retro pour extraction des coordonnées de carte.
Inspiré de LeafMITM (Azzary/LeafMITM).
"""

import json
import sys
from pathlib import Path
from typing import Optional, Tuple

_MAP_POSITIONS: dict[str, list[int]] = {}

if getattr(sys, "frozen", False):
    _JSON_PATH = Path(sys._MEIPASS) / "src" / "experimental" / "map_positions.json"
else:
    _JSON_PATH = Path(__file__).parent / "map_positions.json"

if _JSON_PATH.exists():
    try:
        _MAP_POSITIONS = json.loads(_JSON_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass


def get_coords_from_map_id(map_id: str) -> Optional[Tuple[int, int]]:
    """
    Convertit un mapId en coordonnées (x, y).

    Args:
        map_id: ID de la carte (ex: "534", "8453")

    Returns:
        (x, y) ou None si map_id inconnu
    """
    pos = _MAP_POSITIONS.get(str(map_id))
    if pos and len(pos) >= 2:
        return (int(pos[0]), int(pos[1]))
    return None


def parse_gdm_packet(packet: str) -> Optional[Tuple[int, int]]:
    """
    Parse un paquet GDM (Game Data Map) du serveur Dofus.

    Format: GDM|mapID|map_date|decryption_key

    Args:
        packet: Chaîne du paquet (sans préfixe nul)

    Returns:
        (x, y) si map_id trouvé dans la table, None sinon
    """
    if not packet or len(packet) < 4:
        return None
    if packet[:3] != "GDM":
        return None
    parts = packet.split("|")
    if len(parts) < 2:
        return None
    map_id = parts[1].strip()
    return get_coords_from_map_id(map_id)


def parse_server_packets(data: bytes) -> Optional[Tuple[int, int]]:
    """
    Parse un buffer de paquets serveur (séparés par \\x00).
    Retourne les dernières coordonnées trouvées dans un paquet GDM.

    Args:
        data: Buffer brut des paquets

    Returns:
        (x, y) ou None
    """
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        return None
    last_coords = None
    for part in text.split("\x00"):
        part = part.strip()
        if not part:
            continue
        coords = parse_gdm_packet(part)
        if coords is not None:
            last_coords = coords
    return last_coords
