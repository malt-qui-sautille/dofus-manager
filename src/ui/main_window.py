"""
Fenêtre principale de l'application Dofus Manager
"""

from typing import Optional
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFrame, QSplitter, QComboBox,
    QMessageBox, QStatusBar, QMenuBar, QMenu, QToolBar
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QIcon

from .styles import StyleManager
from .window_list import WindowListWidget
from .monitoring import MonitoringWidget
from .settings import SettingsDialog
from .zone_editor import ZoneEditorDialog

from ..core.window_manager import WindowManager
from ..core.click_replicator import ClickReplicator
from ..core.input_listener import InputListener
from ..core.layout_manager import LayoutManager, LayoutType
from ..core.hotkey_manager import HotkeyManager
from ..core.zone_manager import ZoneManager
from ..core.map_detector import MapDetector
from ..core.combat_leader_manager import CombatLeaderManager
from ..models.profile import ProfileManager, TeamMember, DOFUS_CLASSES
from ..utils.config import ConfigManager


class MainWindow(QMainWindow):
    """
    Fenêtre principale de l'application
    
    Intègre tous les composants et gère l'état global
    """
    
    def __init__(self):
        super().__init__()
        
        # Initialise la configuration
        self._config = ConfigManager()
        self._config.initialize()
        
        # Initialise les managers
        self._init_managers()
        
        # Configure l'UI
        self._setup_ui()
        self._setup_connections()
        self._setup_hotkeys()
        
        # Charge le dernier profil
        self._load_last_profile()
        
        # Timer pour la mise à jour du monitoring
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(self._update_monitoring)
        self._update_timer.start(500)
    
    def _init_managers(self) -> None:
        """Initialise tous les managers"""
        # Profile manager
        self._profile_manager = ProfileManager(self._config.profiles_path)
        self._profile_manager.initialize()
        
        # Core managers
        self._window_manager = WindowManager(self)
        self._zone_manager = ZoneManager(self)
        self._click_replicator = ClickReplicator(
            self._window_manager, self._zone_manager, self
        )
        self._input_listener = InputListener(self._window_manager, self)
        self._layout_manager = LayoutManager(self._window_manager, self)
        self._hotkey_manager = HotkeyManager(self)
        self._map_detector = MapDetector(self._window_manager, self)
        
        # Combat leader manager (rotation auto pendant combats)
        self._combat_leader_manager = CombatLeaderManager(
            self._window_manager, self._map_detector, self
        )
        
        # Connecte le map_detector et combat_leader_manager au click_replicator
        self._click_replicator.set_map_detector(self._map_detector)
        self._click_replicator.set_combat_leader_manager(self._combat_leader_manager)
    
    def _setup_ui(self) -> None:
        """Configure l'interface utilisateur"""
        self.setWindowTitle("Dofus Retro Manager")
        self.setMinimumSize(900, 700)
        
        # Restaure la taille/position
        config = self._config.config
        if config.window_x >= 0 and config.window_y >= 0:
            self.move(config.window_x, config.window_y)
        self.resize(config.window_width, config.window_height)
        
        # Widget central
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(16)
        
        # === Header ===
        header = self._create_header()
        main_layout.addWidget(header)
        
        # === Contenu principal (splitter) ===
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Panel gauche - Liste des fenêtres
        left_panel = self._create_left_panel()
        splitter.addWidget(left_panel)
        
        # Panel droit - Monitoring et contrôles
        right_panel = self._create_right_panel()
        splitter.addWidget(right_panel)
        
        # Proportions du splitter
        splitter.setSizes([400, 500])
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        
        main_layout.addWidget(splitter, 1)
        
        # === Footer / Contrôles principaux ===
        footer = self._create_footer()
        main_layout.addWidget(footer)
        
        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Prêt")
        
        # Menu bar
        self._setup_menu()
    
    def _create_header(self) -> QWidget:
        """Crée le header avec titre et sélecteur de profil"""
        header = QFrame()
        header.setObjectName("header")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Titre
        title = QLabel("Dofus Retro Manager")
        title.setProperty("class", "title")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)
        
        layout.addStretch()
        
        # Sélecteur de profil
        profile_label = QLabel("Profil:")
        layout.addWidget(profile_label)
        
        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(150)
        self._update_profile_list()
        self._profile_combo.currentTextChanged.connect(self._on_profile_changed)
        layout.addWidget(self._profile_combo)
        
        # Bouton paramètres
        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(36, 36)
        settings_btn.setToolTip("Paramètres")
        settings_btn.clicked.connect(self._show_settings)
        layout.addWidget(settings_btn)
        
        return header
    
    def _create_left_panel(self) -> QWidget:
        """Crée le panneau gauche avec la liste des fenêtres"""
        panel = QFrame()
        panel.setObjectName("leftPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        
        # Header du panel
        header = QHBoxLayout()
        
        title = QLabel("Fenêtres Dofus")
        title.setStyleSheet("font-size: 16px; font-weight: 600;")
        header.addWidget(title)
        
        header.addStretch()
        
        # Bouton scan
        self._scan_btn = QPushButton("🔍 Scanner")
        self._scan_btn.setProperty("class", "primary")
        self._scan_btn.clicked.connect(self._scan_windows)
        header.addWidget(self._scan_btn)
        
        # Bouton détection carte (OCR)
        self._map_btn = QPushButton("🗺 Carte: OFF")
        self._map_btn.setCheckable(True)
        self._map_btn.setToolTip("Détecte les coordonnées de carte via OCR\n(nécessite Tesseract)")
        self._map_btn.clicked.connect(self._toggle_map_detection)
        header.addWidget(self._map_btn)
        
        # Bouton sauvegarder la team
        self._save_team_btn = QPushButton("💾 Team")
        self._save_team_btn.setToolTip("Sauvegarde la composition de la team\n(noms + initiatives) dans le profil actuel")
        self._save_team_btn.clicked.connect(self._save_team_to_profile)
        header.addWidget(self._save_team_btn)
        
        layout.addLayout(header)
        
        # Liste des fenêtres (drag & drop)
        self._window_list = WindowListWidget(self._window_manager)
        layout.addWidget(self._window_list, 1)
        
        # Boutons de layout
        layout_frame = QFrame()
        layout_layout = QHBoxLayout(layout_frame)
        layout_layout.setContentsMargins(0, 8, 0, 0)
        layout_layout.setSpacing(8)
        
        layout_label = QLabel("Disposition:")
        layout_layout.addWidget(layout_label)
        
        layouts = [
            ("▦", LayoutType.GRID, "Grille"),
            ("═", LayoutType.HORIZONTAL, "Horizontal"),
            ("║", LayoutType.VERTICAL, "Vertical"),
            ("◫", LayoutType.CASCADE, "Cascade"),
            ("◎", LayoutType.CENTER, "Centrer"),
        ]
        
        for icon, layout_type, tooltip in layouts:
            btn = QPushButton(icon)
            btn.setFixedSize(36, 36)
            btn.setToolTip(tooltip)
            btn.clicked.connect(lambda _, lt=layout_type: self._apply_layout(lt))
            layout_layout.addWidget(btn)
        
        layout_layout.addStretch()
        layout.addWidget(layout_frame)
        
        return panel
    
    def _create_right_panel(self) -> QWidget:
        """Crée le panneau droit avec monitoring et contrôles"""
        panel = QFrame()
        panel.setObjectName("rightPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        
        # Monitoring en temps réel
        self._monitoring = MonitoringWidget()
        layout.addWidget(self._monitoring, 1)
        
        # Bouton édition des zones
        zones_btn = QPushButton("📐 Éditer les zones")
        zones_btn.clicked.connect(self._show_zone_editor)
        layout.addWidget(zones_btn)
        
        return panel
    
    def _create_footer(self) -> QWidget:
        """Crée le footer avec les contrôles principaux"""
        footer = QFrame()
        footer.setObjectName("footer")
        footer.setStyleSheet("""
            QFrame#footer {
                background-color: #2d2d3d;
                border-radius: 12px;
                padding: 16px;
            }
        """)
        
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(16)
        
        # Bouton de synchronisation principal
        self._sync_btn = QPushButton("▶ Démarrer la synchronisation")
        self._sync_btn.setProperty("class", "primary")
        self._sync_btn.setMinimumHeight(48)
        self._sync_btn.setStyleSheet("""
            QPushButton {
                font-size: 15px;
                font-weight: 600;
                padding: 12px 24px;
            }
        """)
        self._sync_btn.clicked.connect(self._toggle_sync)
        layout.addWidget(self._sync_btn, 2)
        
        # Séparateur
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("background-color: #3d3d4d;")
        layout.addWidget(sep)
        
        # Options de synchronisation
        options_layout = QVBoxLayout()
        options_layout.setSpacing(4)
        
        # Mode combat
        self._combat_mode_btn = QPushButton("⚔ Mode Combat: OFF")
        self._combat_mode_btn.setCheckable(True)
        self._combat_mode_btn.clicked.connect(self._toggle_combat_mode)
        options_layout.addWidget(self._combat_mode_btn)
        
        # Délai aléatoire
        self._delay_btn = QPushButton("⏱ Délai aléatoire: ON")
        self._delay_btn.setCheckable(True)
        self._delay_btn.setChecked(True)
        self._delay_btn.clicked.connect(self._toggle_delay)
        options_layout.addWidget(self._delay_btn)
        
        # Rotation auto leader en combat
        self._auto_rotation_btn = QPushButton("🔄 Rotation Leader: OFF")
        self._auto_rotation_btn.setCheckable(True)
        self._auto_rotation_btn.setToolTip(
            "Quand le leader entre en combat, passe automatiquement\n"
            "à l'instance suivante jusqu'à ce que toutes soient en combat"
        )
        self._auto_rotation_btn.clicked.connect(self._toggle_auto_rotation)
        options_layout.addWidget(self._auto_rotation_btn)
        
        layout.addLayout(options_layout)
        
        # Bouton PANIC
        self._panic_btn = QPushButton("🛑 STOP")
        self._panic_btn.setProperty("class", "danger")
        self._panic_btn.setMinimumHeight(48)
        self._panic_btn.setMinimumWidth(100)
        self._panic_btn.clicked.connect(self._emergency_stop)
        layout.addWidget(self._panic_btn)
        
        return footer
    
    def _setup_menu(self) -> None:
        """Configure la barre de menu"""
        menubar = self.menuBar()
        
        # Menu Fichier
        file_menu = menubar.addMenu("Fichier")
        
        save_profile = QAction("Sauvegarder le profil", self)
        save_profile.triggered.connect(self._save_current_profile)
        file_menu.addAction(save_profile)
        
        file_menu.addSeparator()
        
        quit_action = QAction("Quitter", self)
        quit_action.setShortcut("Alt+F4")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)
        
        # Menu Fenêtres
        windows_menu = menubar.addMenu("Fenêtres")
        
        scan_action = QAction("Scanner les fenêtres", self)
        scan_action.setShortcut("F5")
        scan_action.triggered.connect(self._scan_windows)
        windows_menu.addAction(scan_action)
        
        windows_menu.addSeparator()
        
        for name, layout_type in [
            ("Grille", LayoutType.GRID),
            ("Horizontal", LayoutType.HORIZONTAL),
            ("Vertical", LayoutType.VERTICAL),
            ("Cascade", LayoutType.CASCADE),
        ]:
            action = QAction(f"Disposition {name}", self)
            action.triggered.connect(lambda _, lt=layout_type: self._apply_layout(lt))
            windows_menu.addAction(action)
        
        # Menu Aide
        help_menu = menubar.addMenu("Aide")
        
        about_action = QAction("À propos", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_connections(self) -> None:
        """Configure les connexions de signaux"""
        # Window manager
        self._window_manager.windows_changed.connect(self._on_windows_changed)
        self._window_manager.leader_changed.connect(self._on_leader_changed)
        self._window_manager.scan_completed.connect(self._on_scan_completed)
        
        # Click replicator
        self._click_replicator.sync_started.connect(self._on_sync_started)
        self._click_replicator.sync_stopped.connect(self._on_sync_stopped)
        self._click_replicator.stats_updated.connect(self._on_stats_updated)
        
        # Input listener -> Click replicator
        self._input_listener.click_detected.connect(self._click_replicator.on_click)
        
        # Hotkey manager
        self._hotkey_manager.hotkey_triggered.connect(self._on_hotkey)
        
        # Map detector
        self._map_detector.map_updated.connect(self._on_map_updated)
        self._map_detector.status_updated.connect(self._on_status_updated)
        
        # Combat leader manager (switch auto)
        self._combat_leader_manager.leader_switched.connect(self._on_leader_switched)
        self._combat_leader_manager.all_in_combat.connect(self._on_all_in_combat)
        self._combat_leader_manager.turn_changed.connect(self._on_turn_changed)
        self._combat_leader_manager.combat_active_started.connect(self._on_combat_active_started)
    
    def _setup_hotkeys(self) -> None:
        """Configure les raccourcis clavier"""
        # Charge la config des raccourcis
        if self._profile_manager.current_profile:
            hotkeys = self._profile_manager.current_profile.hotkeys
            self._hotkey_manager.load_config({
                'toggle_sync': hotkeys.toggle_sync,
                'next_window': hotkeys.next_window,
                'change_leader': hotkeys.change_leader,
                'panic_stop': hotkeys.panic_stop
            })
        
        # Enregistre les callbacks
        self._hotkey_manager.register_callback(
            HotkeyManager.ACTION_TOGGLE_SYNC, self._toggle_sync
        )
        self._hotkey_manager.register_callback(
            HotkeyManager.ACTION_NEXT_WINDOW, self._cycle_window
        )
        self._hotkey_manager.register_callback(
            HotkeyManager.ACTION_CHANGE_LEADER, self._next_leader
        )
        self._hotkey_manager.register_callback(
            HotkeyManager.ACTION_PANIC_STOP, self._emergency_stop
        )
        
        # Démarre l'écoute
        self._hotkey_manager.start()
    
    def _update_profile_list(self) -> None:
        """Met à jour la liste des profils"""
        self._profile_combo.clear()
        for name in self._profile_manager.get_profile_names():
            self._profile_combo.addItem(name)
        
        if self._profile_manager.current_profile:
            idx = self._profile_combo.findText(
                self._profile_manager.current_profile.name
            )
            if idx >= 0:
                self._profile_combo.setCurrentIndex(idx)
    
    def _load_last_profile(self) -> None:
        """Charge le dernier profil utilisé"""
        last = self._config.config.last_profile
        if last and self._profile_manager.set_current(last):
            self._apply_profile()
    
    def _apply_profile(self) -> None:
        """Applique le profil courant"""
        profile = self._profile_manager.current_profile
        if not profile:
            return
        
        # Applique les zones
        self._zone_manager.set_zones(profile.zones)
        self._zone_manager.combat_mode = profile.sync_config.combat_mode
        self._zone_manager.whitelist_mode = profile.sync_config.whitelist_mode
        
        # Applique la config de synchro
        self._click_replicator.sync_left_click = profile.sync_config.sync_left_click
        self._click_replicator.sync_right_click = profile.sync_config.sync_right_click
        self._click_replicator.use_random_delay = profile.sync_config.use_random_delay
        self._click_replicator.set_delay(
            profile.sync_config.delay_min,
            profile.sync_config.delay_max
        )
        
        # Met à jour l'UI
        self._combat_mode_btn.setChecked(profile.sync_config.combat_mode)
        self._update_combat_mode_button()
        
        self._delay_btn.setChecked(profile.sync_config.use_random_delay)
        self._update_delay_button()
    
    # ==================== Event Handlers ====================
    
    def _scan_windows(self) -> None:
        """Lance le scan des fenêtres"""
        self._status_bar.showMessage("Scan en cours...")
        self._window_manager.scan_windows()
    
    def _on_scan_completed(self, count: int) -> None:
        """Callback quand le scan est terminé"""
        self._status_bar.showMessage(f"{count} fenêtre(s) détectée(s)")
        
        if count < 2:
            self._sync_btn.setEnabled(False)
        else:
            self._sync_btn.setEnabled(True)
        
        self._apply_team_from_profile()
    
    def _on_windows_changed(self) -> None:
        """Callback quand la liste des fenêtres change"""
        self._window_list.refresh()
        
        # Auto-stop si plus assez de fenêtres
        if self._window_manager.window_count < 2:
            if self._click_replicator.is_enabled:
                self._click_replicator.stop()
                self._status_bar.showMessage("Synchronisation arrêtée: moins de 2 fenêtres")
    
    def _on_leader_changed(self, leader) -> None:
        """Callback quand le leader change"""
        if leader:
            self._monitoring.set_leader(leader.display_name)
        else:
            self._monitoring.set_leader("Aucun")
    
    def _toggle_sync(self) -> None:
        """Bascule la synchronisation"""
        if self._click_replicator.is_enabled:
            self._click_replicator.stop()
            self._input_listener.stop()
        else:
            print(f"[MainWindow] Démarrage sync: {self._window_manager.window_count} fenêtre(s), leader={self._window_manager.leader}")
            listener_ok = self._input_listener.start()
            print(f"[MainWindow] InputListener.start() = {listener_ok}")
            if listener_ok:
                replicator_ok = self._click_replicator.start()
                print(f"[MainWindow] ClickReplicator.start() = {replicator_ok}")
                if not replicator_ok:
                    self._input_listener.stop()
                    QMessageBox.warning(
                        self, "Erreur",
                        "Impossible de démarrer la synchronisation.\n"
                        "Vérifiez qu'il y a au moins 2 fenêtres et un leader."
                    )
    
    def _on_sync_started(self) -> None:
        """Callback quand la synchro démarre"""
        self._sync_btn.setText("⏸ Arrêter la synchronisation")
        self._sync_btn.setProperty("class", "danger")
        self._sync_btn.style().unpolish(self._sync_btn)
        self._sync_btn.style().polish(self._sync_btn)
        self._status_bar.showMessage("Synchronisation active")
        self._monitoring.set_sync_status(True)
    
    def _on_sync_stopped(self) -> None:
        """Callback quand la synchro s'arrête"""
        self._sync_btn.setText("▶ Démarrer la synchronisation")
        self._sync_btn.setProperty("class", "primary")
        self._sync_btn.style().unpolish(self._sync_btn)
        self._sync_btn.style().polish(self._sync_btn)
        self._status_bar.showMessage("Synchronisation arrêtée")
        self._monitoring.set_sync_status(False)
    
    def _on_stats_updated(self, total_clicks: int) -> None:
        """Callback quand les stats sont mises à jour"""
        self._monitoring.set_click_count(total_clicks)
    
    def _emergency_stop(self) -> None:
        """Arrêt d'urgence"""
        self._click_replicator.emergency_stop()
        self._input_listener.stop()
        self._status_bar.showMessage("⚠ ARRÊT D'URGENCE")
    
    def _toggle_combat_mode(self) -> None:
        """Bascule le mode combat"""
        enabled = self._combat_mode_btn.isChecked()
        self._zone_manager.combat_mode = enabled
        self._update_combat_mode_button()
    
    def _update_combat_mode_button(self) -> None:
        """Met à jour l'apparence du bouton mode combat"""
        if self._combat_mode_btn.isChecked():
            self._combat_mode_btn.setText("⚔ Mode Combat: ON")
        else:
            self._combat_mode_btn.setText("⚔ Mode Combat: OFF")
    
    def _toggle_delay(self) -> None:
        """Bascule le délai aléatoire"""
        enabled = self._delay_btn.isChecked()
        self._click_replicator.use_random_delay = enabled
        self._update_delay_button()
    
    def _update_delay_button(self) -> None:
        """Met à jour l'apparence du bouton délai"""
        if self._delay_btn.isChecked():
            self._delay_btn.setText("⏱ Délai aléatoire: ON")
        else:
            self._delay_btn.setText("⏱ Délai aléatoire: OFF")
    
    def _toggle_auto_rotation(self) -> None:
        """Active/désactive la rotation automatique du leader en combat"""
        if self._auto_rotation_btn.isChecked():
            # Vérifie que la détection de carte est active
            if not self._map_detector.is_running:
                self._auto_rotation_btn.setChecked(False)
                QMessageBox.warning(
                    self, "Détection requise",
                    "La rotation automatique nécessite que la détection de carte soit active.\n\n"
                    "Activez d'abord la détection avec le bouton '🗺 Carte'."
                )
                return
            
            self._combat_leader_manager.enable()
            self._auto_rotation_btn.setText("🔄 Rotation Leader: ON")
            self._status_bar.showMessage("Rotation automatique du leader activée")
            self._monitoring.add_log("Rotation auto leader: ON", "info")
        else:
            self._combat_leader_manager.disable()
            self._auto_rotation_btn.setText("🔄 Rotation Leader: OFF")
            self._status_bar.showMessage("Rotation automatique du leader désactivée")
            self._monitoring.add_log("Rotation auto leader: OFF", "info")
    
    def _on_leader_switched(self, old_hwnd: int, new_hwnd: int) -> None:
        """Callback quand le leader est switché (une seule fois par combat)"""
        old_window = self._window_manager.get_window(old_hwnd)
        new_window = self._window_manager.get_window(new_hwnd)
        
        old_name = old_window.display_name if old_window else f"hwnd:{old_hwnd}"
        new_name = new_window.display_name if new_window else f"hwnd:{new_hwnd}"
        
        self._monitoring.add_log(f"⚔ Switch: {old_name} → {new_name}", "warning")
        self._status_bar.showMessage(f"Switch: {old_name} en combat → {new_name}")
    
    def _on_all_in_combat(self) -> None:
        """Callback quand toutes les instances sont en combat"""
        self._monitoring.add_log("⚔ Toutes les instances en combat!", "info")
        self._status_bar.showMessage("Toutes les instances sont en combat")
    
    def _on_turn_changed(self, hwnd: int, initiative: int) -> None:
        """Callback quand le tour passe à une nouvelle initiative"""
        window = self._window_manager.get_window(hwnd)
        if window:
            self._monitoring.add_log(
                f"🎯 Tour: {window.display_name} (Initiative {initiative})", "info"
            )
            self._status_bar.showMessage(f"Tour de {window.display_name} (Init. {initiative})")
    
    def _on_combat_active_started(self, hwnd: int) -> None:
        """Callback quand le combat actif commence pour une fenêtre"""
        window = self._window_manager.get_window(hwnd)
        if window:
            self._monitoring.add_log(
                f"⚔️ Combat lancé: {window.display_name}", "warning"
            )
    
    def _apply_layout(self, layout_type: LayoutType) -> None:
        """Applique une disposition"""
        if self._layout_manager.apply_layout(layout_type):
            self._status_bar.showMessage(f"Disposition {layout_type.name} appliquée")
            # Rescanner pour mettre à jour les positions
            self._window_manager.scan_windows()
    
    def _cycle_window(self) -> None:
        """Cycle entre les fenêtres"""
        print("_cycle_window appelé")
        window = self._window_manager.cycle_focus()
        if window:
            self._status_bar.showMessage(f"Focus: {window.display_name}")
            self._monitoring.add_log(f"Focus → {window.display_name}", "info")
        else:
            print("Aucune fenêtre retournée par cycle_focus")
    
    def _next_leader(self) -> None:
        """Passe au leader suivant"""
        leader = self._window_manager.next_leader()
        if leader:
            self._status_bar.showMessage(f"Nouveau leader: {leader.display_name}")
    
    def _on_hotkey(self, action: str) -> None:
        """Callback quand un raccourci est activé"""
        # Le callback est déjà géré, mais on peut ajouter des logs
        pass
    
    def _toggle_map_detection(self) -> None:
        """Active/désactive la détection de carte"""
        if self._map_btn.isChecked():
            if not self._map_detector.is_available:
                self._map_btn.setChecked(False)
                QMessageBox.warning(
                    self, "OCR non disponible",
                    "Les bibliothèques OCR ne sont pas installées.\n\n"
                    "Installez-les avec:\n"
                    "pip install pytesseract opencv-python mss numpy\n\n"
                    "Et installez Tesseract OCR:\n"
                    "https://github.com/tesseract-ocr/tesseract"
                )
                return
            
            if self._map_detector.start(interval_ms=1000):
                self._map_btn.setText("🗺 Carte: ON")
                self._status_bar.showMessage("Détection carte activée")
            else:
                self._map_btn.setChecked(False)
                QMessageBox.warning(
                    self, "Erreur",
                    "Impossible de démarrer la détection.\n"
                    "Vérifiez que Tesseract est installé."
                )
        else:
            self._map_detector.stop()
            self._map_btn.setText("🗺 Carte: OFF")
            self._status_bar.showMessage("Détection carte désactivée")
    
    def _on_map_updated(self, hwnd: int, coords_str: str) -> None:
        """Callback quand les coordonnées de carte sont mises à jour"""
        # Met à jour le WindowInfo
        window = self._window_manager.get_window(hwnd)
        if window and coords_str != "?":
            # Parse les coordonnées
            import re
            match = re.search(r'\[(-?\d+),\s*(-?\d+)\]', coords_str)
            if match:
                window.map_coords = (int(match.group(1)), int(match.group(2)))
        
        # Met à jour l'affichage
        self._window_list.update_map_coords(hwnd, coords_str)
    
    def _on_status_updated(self, hwnd: int, status_str: str) -> None:
        """Callback quand le statut de combat est mis à jour"""
        from ..models.window_info import GameStatus
        
        # Met à jour le WindowInfo
        window = self._window_manager.get_window(hwnd)
        if window:
            if "Tour actif" in status_str:
                window.game_status = GameStatus.IN_COMBAT_ACTIVE
            elif "Préparation" in status_str:
                window.game_status = GameStatus.IN_COMBAT_PREPARATION
            elif "Combat" in status_str:
                window.game_status = GameStatus.IN_COMBAT
            elif "Déplacement" in status_str:
                window.game_status = GameStatus.MOVING
            else:
                window.game_status = GameStatus.UNKNOWN
        
        # Met à jour l'affichage
        self._window_list.update_game_status(hwnd, status_str)
    
    def _on_profile_changed(self, name: str) -> None:
        """Callback quand le profil change"""
        if self._profile_manager.set_current(name):
            self._apply_profile()
            self._config.config.last_profile = name
            self._config.save()
    
    def _apply_team_from_profile(self) -> None:
        """Applique la config de la team (initiative, etc.) aux fenêtres détectées"""
        profile = self._profile_manager.current_profile
        if not profile or not profile.team_members:
            return
        
        applied = 0
        for window in self._window_manager.windows:
            member = profile.get_team_member(window.display_name)
            if member:
                if member.initiative > 0 and window.initiative != member.initiative:
                    self._window_manager.set_window_initiative(window, member.initiative)
                    applied += 1
        
        if applied:
            self._window_list.refresh()
            print(f"[MainWindow] Team appliquée: {applied} perso(s) avec initiative depuis le profil")
    
    def _save_team_to_profile(self) -> None:
        """Sauvegarde la team actuelle (noms + initiatives) dans le profil"""
        profile = self._profile_manager.current_profile
        if not profile:
            QMessageBox.warning(self, "Pas de profil", "Sélectionnez un profil d'abord.")
            return
        
        team: list[TeamMember] = []
        for window in self._window_manager.windows:
            existing = profile.get_team_member(window.display_name)
            team.append(TeamMember(
                name=window.display_name,
                initiative=window.initiative,
                class_name=existing.class_name if existing else "",
            ))
        
        profile.team_members = team
        profile.zones = self._zone_manager.zones
        self._profile_manager.save_profile(profile)
        
        names = [f"{m.name} (init={m.initiative})" for m in team]
        self._status_bar.showMessage(f"Team sauvegardée: {', '.join(names)}")
        print(f"[MainWindow] Team sauvegardée dans le profil '{profile.name}': {names}")
    
    def _save_current_profile(self) -> None:
        """Sauvegarde le profil actuel"""
        profile = self._profile_manager.current_profile
        if profile:
            profile.zones = self._zone_manager.zones
            profile.sync_config.combat_mode = self._zone_manager.combat_mode
            profile.sync_config.use_random_delay = self._click_replicator.use_random_delay
            
            # Sauvegarde aussi la team
            team: list[TeamMember] = []
            for window in self._window_manager.windows:
                existing = profile.get_team_member(window.display_name)
                team.append(TeamMember(
                    name=window.display_name,
                    initiative=window.initiative,
                    class_name=existing.class_name if existing else "",
                ))
            profile.team_members = team
            
            profile.window_positions = self._layout_manager.save_positions()
            
            self._profile_manager.save_profile(profile)
            self._status_bar.showMessage(f"Profil '{profile.name}' sauvegardé")
    
    def _show_settings(self) -> None:
        """Affiche la fenêtre de paramètres"""
        dialog = SettingsDialog(
            self._config, self._hotkey_manager, 
            self._click_replicator, self
        )
        if dialog.exec():
            self._config.save()
    
    def _show_zone_editor(self) -> None:
        """Affiche l'éditeur de zones"""
        dialog = ZoneEditorDialog(self._zone_manager, self, self._window_manager)
        dialog.exec()
    
    def _show_about(self) -> None:
        """Affiche la boîte À propos"""
        QMessageBox.about(
            self, "À propos",
            "<h2>Dofus Retro Manager</h2>"
            "<p>Version 1.0.0</p>"
            "<p>Gestionnaire de fenêtres multi-comptes pour Dofus Retro.</p>"
            "<p>Synchronisation des clics, gestion des layouts, "
            "et bien plus encore.</p>"
        )
    
    def _update_monitoring(self) -> None:
        """Met à jour le monitoring périodiquement"""
        self._monitoring.set_window_count(self._window_manager.window_count)
        
        leader = self._window_manager.leader
        if leader:
            self._monitoring.set_leader(leader.display_name)
    
    def closeEvent(self, event) -> None:
        """Gère la fermeture de l'application"""
        # Arrête tout
        self._click_replicator.emergency_stop()
        self._input_listener.stop()
        self._hotkey_manager.stop()
        self._window_manager.stop_auto_scan()
        self._map_detector.stop()
        self._combat_leader_manager.disable()
        
        # Sauvegarde la position
        self._config.config.window_x = self.x()
        self._config.config.window_y = self.y()
        self._config.config.window_width = self.width()
        self._config.config.window_height = self.height()
        self._config.save()
        
        event.accept()

