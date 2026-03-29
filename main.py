#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dofus Retro Window Manager
========================

Application de gestion multi-fenêtres pour Dofus Retro.
Permet la synchronisation des clics, la gestion des layouts,
et bien plus encore.

Usage:
    python main.py

Compilation:
    pyinstaller --onefile --windowed --name "DofusManager" main.py
"""

import sys
import ctypes
from pathlib import Path

# Ajoute le dossier src au path
sys.path.insert(0, str(Path(__file__).parent))


def check_admin() -> bool:
    """Vérifie si l'application est exécutée en tant qu'administrateur"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def set_dpi_awareness() -> None:
    """Configure la gestion DPI pour Windows"""
    try:
        # Windows 10 1703+
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            # Fallback pour versions antérieures
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main() -> int:
    """Point d'entrée principal de l'application"""
    
    # Configure le DPI
    set_dpi_awareness()
    
    # Import PyQt6 (après configuration DPI)
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import Qt
    except ImportError:
        print("Erreur: PyQt6 n'est pas installé.")
        print("Installez-le avec: pip install PyQt6")
        return 1
    
    # Vérifie les autres dépendances
    try:
        import win32gui
        import win32api
    except ImportError:
        print("Erreur: pywin32 n'est pas installé.")
        print("Installez-le avec: pip install pywin32")
        return 1
    
    try:
        from pynput import mouse, keyboard
    except ImportError:
        print("Attention: pynput n'est pas installé.")
        print("Les raccourcis globaux et la synchronisation ne fonctionneront pas.")
        print("Installez-le avec: pip install pynput")
    
    # Crée l'application Qt
    app = QApplication(sys.argv)
    app.setApplicationName("Dofus Retro Manager")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("DofusManager")
    
    # Applique le thème sombre
    from src.ui.styles import StyleManager
    StyleManager.apply(app)
    
    # Crée et affiche la fenêtre principale
    from src.ui.main_window import MainWindow
    
    window = MainWindow()
    window.show()
    
    # Si auto-scan est activé, lance un scan initial
    from src.utils.config import ConfigManager
    config = ConfigManager()
    if config.config.auto_scan:
        # Petit délai pour laisser l'UI s'initialiser
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(500, window._scan_windows)
    
    # Boucle principale
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

