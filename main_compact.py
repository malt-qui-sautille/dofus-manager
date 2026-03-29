#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dofus Retro Window Manager - Mode Compact
=========================================

Version compacte conçue pour s'intégrer dans la zone du chat Dofus.
Dimensions: ~420x240 pixels

Usage:
    python main_compact.py
"""

import sys
import ctypes
from pathlib import Path

# Ajoute le dossier src au path
sys.path.insert(0, str(Path(__file__).parent))


def set_dpi_awareness() -> None:
    """Configure la gestion DPI pour Windows (ignoré si Qt l'a déjà fait)"""
    pass  # Qt gère automatiquement le DPI awareness


def main() -> int:
    """Point d'entrée principal - Mode Compact"""
    
    set_dpi_awareness()
    
    # Import PyQt6
    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox
        from PyQt6.QtCore import Qt, QTimer
    except ImportError:
        print("Erreur: PyQt6 n'est pas installé.")
        print("Installez-le avec: pip install PyQt6")
        return 1
    
    # Vérifie pywin32
    try:
        import win32gui
        import win32api
    except ImportError:
        print("Erreur: pywin32 n'est pas installé.")
        print("Installez-le avec: pip install pywin32")
        return 1
    
    # Crée l'application Qt
    app = QApplication(sys.argv)
    from src.utils.constants import APP_NAME as _APP_NAME, APP_VERSION as _APP_VERSION
    app.setApplicationName(_APP_NAME)
    app.setApplicationVersion(_APP_VERSION)
    
    # Applique le thème
    from src.ui.styles import StyleManager
    StyleManager.apply(app)
    
    # Import des managers
    from src.core.window_manager import WindowManager
    from src.core.click_replicator import ClickReplicator
    from src.core.input_listener import InputListener
    from src.core.zone_manager import ZoneManager
    from src.core.map_detector import MapDetector
    from src.core.combat_leader_manager import CombatLeaderManager
    from src.core.hotkey_manager import HotkeyManager
    from src.core.layout_manager import LayoutManager
    from src.core.group_inviter import GroupInviter
    from src.utils.config import ConfigManager
    from src.models.profile import ProfileManager
    
    from src.ui.compact_overlay import CompactOverlay
    from src.ui.manager_panel import ManagerPanel
    from src.ui.zone_editor import ZoneEditorDialog
    
    # Initialise la config
    config = ConfigManager()
    config.initialize()
    
    # Initialise les managers
    window_manager = WindowManager(None)
    zone_manager = ZoneManager(None)
    click_replicator = ClickReplicator(window_manager, zone_manager, None)
    input_listener = InputListener(window_manager, None)
    map_detector = MapDetector(window_manager, None)
    combat_leader_manager = CombatLeaderManager(window_manager, map_detector, None)
    hotkey_manager = HotkeyManager(None)
    layout_manager = LayoutManager(window_manager, None)
    group_inviter = GroupInviter(window_manager, None)
    
    # Connecte map_detector et combat_leader au click_replicator
    click_replicator.set_map_detector(map_detector)
    click_replicator.set_combat_leader_manager(combat_leader_manager)
    
    # Charge le profil
    profile_manager = ProfileManager(config.profiles_path)
    profile_manager.initialize()
    
    last_profile = config.config.last_profile
    if last_profile:
        profile_manager.set_current(last_profile)
    
    if profile_manager.current_profile:
        profile = profile_manager.current_profile
        zone_manager.set_zones(profile.zones)
        zone_manager.combat_mode = profile.sync_config.combat_mode
        click_replicator.sync_left_click = profile.sync_config.sync_left_click
        click_replicator.sync_right_click = profile.sync_config.sync_right_click
        click_replicator.use_random_delay = profile.sync_config.use_random_delay
        click_replicator.set_delay(
            profile.sync_config.delay_min,
            profile.sync_config.delay_max
        )
    
    # Crée l'overlay compact
    overlay = CompactOverlay(
        window_manager,
        click_replicator,
        map_detector,
        combat_leader_manager,
        zone_manager=zone_manager,
        input_listener=input_listener,
        hotkey_manager=hotkey_manager,
        profile_manager=profile_manager,
        layout_manager=layout_manager,
        group_inviter=group_inviter,
    )
    
    # Connecte les signaux de l'overlay
    def on_sync_toggled(start: bool):
        if start:
            # Rescan pour rafraichir les handles (au cas ou Dofus a ete relance)
            window_manager.scan_windows()
            # Re-applique les assignations team depuis le profil
            profile = profile_manager.current_profile
            if profile and profile.team_members:
                from src.models.window_info import WindowGroup
                for win in window_manager.windows:
                    member = profile.get_team_member(win.display_name)
                    if not member:
                        continue
                    if member.initiative:
                        win.initiative = member.initiative
                    if member.class_name:
                        win.class_name = member.class_name
                    if member.group and member.group != "NONE":
                        try:
                            win.group = WindowGroup[member.group]
                        except KeyError:
                            pass
            overlay._refresh_list()

            if window_manager.window_count < 2:
                QMessageBox.warning(
                    overlay, "Erreur",
                    f"Seulement {window_manager.window_count} fenetre(s) Dofus detectee(s).\n"
                    "Il faut au moins 2 fenetres (1 leader + 1 follower)."
                )
                return

            if input_listener.start():
                if click_replicator.start():
                    if map_detector.is_available and not map_detector.is_running:
                        map_detector.start(interval_ms=1000)
                    combat_leader_manager.enable()
                    leader = window_manager.leader
                    followers = window_manager.followers
                    print(f"[Sync] === DEMARRAGE ===")
                    print(f"[Sync] Fenetres: {window_manager.window_count}")
                    print(f"[Sync] Leader: {leader.display_name} (hwnd={leader.hwnd})" if leader else "[Sync] Leader: AUCUN")
                    for f in followers:
                        print(f"[Sync] Follower: {f.display_name} (hwnd={f.hwnd}) group={f.group.name}")
                    print(f"[Sync] sync_left={click_replicator.sync_left_click} sync_right={click_replicator.sync_right_click}")
                    print(f"[Sync] Zones: {len(zone_manager.zones)} chargees")
                    # Focus automatique sur le leader
                    if leader:
                        window_manager.bring_to_front(leader)
                else:
                    input_listener.stop()
                    QMessageBox.warning(
                        overlay, "Erreur",
                        "Impossible de demarrer la synchronisation.\n"
                        "Verifiez qu'il y a un leader defini."
                    )
        else:
            click_replicator.stop()
            input_listener.stop()
            map_detector.stop()
            combat_leader_manager.disable()
    
    def on_emergency_stop():
        click_replicator.emergency_stop()
        input_listener.stop()
        map_detector.stop()
        combat_leader_manager.disable()
    
    def on_edit_zones():
        dialog = ZoneEditorDialog(zone_manager, overlay, window_manager,
                                  profile_manager=profile_manager)
        dialog.exec()
    
    def on_open_panel():
        panel = ManagerPanel(
            window_manager,
            click_replicator,
            zone_manager,
            input_listener,
            map_detector,
            combat_leader_manager,
            hotkey_manager,
            profile_manager,
            layout_manager=layout_manager,
            parent=overlay,
        )
        panel.exec()
        overlay._refresh_list()
    
    overlay.sync_toggled.connect(on_sync_toggled)
    overlay.emergency_stop.connect(on_emergency_stop)
    overlay.edit_zones_clicked.connect(on_edit_zones)
    overlay.open_panel_clicked.connect(on_open_panel)
    
    # Connecte l'input listener au click replicator
    input_listener.click_detected.connect(click_replicator.on_click)
    
    # Configure et démarre les hotkeys
    if profile_manager.current_profile:
        hotkeys = profile_manager.current_profile.hotkeys
        hotkey_manager.load_config({
            'toggle_sync': hotkeys.toggle_sync,
            'next_window': hotkeys.next_window,
            'change_leader': hotkeys.change_leader,
            'panic_stop': hotkeys.panic_stop
        })
    
    hotkey_manager.register_callback(
        HotkeyManager.ACTION_TOGGLE_SYNC,
        lambda: on_sync_toggled(not click_replicator.is_enabled)
    )
    hotkey_manager.register_callback(
        HotkeyManager.ACTION_PANIC_STOP,
        on_emergency_stop
    )
    hotkey_manager.register_callback(
        HotkeyManager.ACTION_NEXT_WINDOW,
        window_manager.cycle_focus
    )
    hotkey_manager.register_callback(
        HotkeyManager.ACTION_CHANGE_LEADER,
        window_manager.next_leader
    )
    hotkey_manager.start()
    
    # Scan initial des fenêtres + auto-assignation team
    def initial_scan():
        window_manager.scan_windows()
        # Auto-assign initiative/group/class from profile
        profile = profile_manager.current_profile
        if profile and profile.team_members:
            from src.models.window_info import WindowGroup
            for win in window_manager.windows:
                member = profile.get_team_member(win.display_name)
                if not member:
                    continue
                if member.initiative:
                    win.initiative = member.initiative
                if member.class_name:
                    win.class_name = member.class_name
                if member.group and member.group != "NONE":
                    try:
                        win.group = WindowGroup[member.group]
                    except KeyError:
                        pass
            print(f"[main_compact] Auto-assignation team depuis profil '{profile.name}'")
        overlay._refresh_list()
    
    QTimer.singleShot(300, initial_scan)
    
    # Affiche l'overlay en mode compact
    overlay.show_in_overlay_mode()

    # Mise a jour : verif GitHub Releases (uniquement exe PyInstaller, si repo configure)
    from src.utils.update_runner_qt import maybe_check_updates_on_startup
    QTimer.singleShot(2500, lambda: maybe_check_updates_on_startup(overlay))
    
    # Nettoyage à la fermeture
    def cleanup():
        click_replicator.emergency_stop()
        input_listener.stop()
        hotkey_manager.stop()
        window_manager.stop_auto_scan()
        map_detector.stop()
        combat_leader_manager.disable()
    
    app.aboutToQuit.connect(cleanup)
    
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

