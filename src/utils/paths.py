"""
Resolution des chemins compatible dev et PyInstaller (frozen).

- get_data_dir()  : dossier read-only contenant images, json, etc.
                    En dev   -> racine du projet
                    En frozen -> sys._MEIPASS (fichiers bundles)

- get_app_dir()   : dossier writable pour config, profils, debug.
                    En dev   -> racine du projet
                    En frozen -> dossier contenant l'exe
"""

import sys
from pathlib import Path

_frozen = getattr(sys, "frozen", False)


def get_data_dir() -> Path:
    if _frozen:
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent.parent


def get_app_dir() -> Path:
    if _frozen:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def is_frozen() -> bool:
    return _frozen
