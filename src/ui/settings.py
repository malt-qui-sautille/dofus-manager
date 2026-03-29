"""
Dialogue de configuration de l'application
"""

from typing import TYPE_CHECKING
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QPushButton, QSpinBox, QCheckBox, QGroupBox,
    QFormLayout, QComboBox, QLineEdit, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt

from .styles import StyleManager

if TYPE_CHECKING:
    from ..utils.config import ConfigManager
    from ..core.hotkey_manager import HotkeyManager
    from ..core.click_replicator import ClickReplicator


class HotkeyButton(QPushButton):
    """Bouton pour enregistrer un raccourci clavier"""
    
    def __init__(self, action: str, current_key: str, 
                 hotkey_manager: 'HotkeyManager', parent=None):
        super().__init__(current_key, parent)
        self._action = action
        self._hotkey_manager = hotkey_manager
        self._recording = False
        
        self.setMinimumWidth(100)
        self.clicked.connect(self._start_recording)
        
        # Connecte le signal d'enregistrement
        self._hotkey_manager.recording_key.connect(self._on_key_recorded)
    
    def _start_recording(self) -> None:
        """Démarre l'enregistrement d'une touche"""
        if self._recording:
            return
        
        self._recording = True
        self.setText("Appuyez...")
        self.setStyleSheet(f"background-color: {StyleManager.COLORS['accent_primary']};")
        self._hotkey_manager.start_recording(self._action)
    
    def _on_key_recorded(self, key: str) -> None:
        """Callback quand une touche est enregistrée"""
        if self._recording:
            self._recording = False
            # Vérifie si c'est notre action
            current = self._hotkey_manager.get_key_for_action(self._action)
            if current:
                self.setText(current)
            self.setStyleSheet("")


class SettingsDialog(QDialog):
    """
    Dialogue de configuration
    
    Onglets:
    - Général: Mode portable, langue
    - Synchronisation: Délais, options
    - Raccourcis: Configuration des hotkeys
    """
    
    def __init__(self, config_manager: 'ConfigManager',
                 hotkey_manager: 'HotkeyManager',
                 click_replicator: 'ClickReplicator',
                 parent=None):
        super().__init__(parent)
        
        self._config = config_manager
        self._hotkey_manager = hotkey_manager
        self._click_replicator = click_replicator
        
        self._setup_ui()
        self._load_settings()
    
    def _setup_ui(self) -> None:
        """Configure l'UI"""
        self.setWindowTitle("Paramètres")
        self.setMinimumSize(500, 400)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # Onglets
        tabs = QTabWidget()
        tabs.addTab(self._create_general_tab(), "Général")
        tabs.addTab(self._create_sync_tab(), "Synchronisation")
        tabs.addTab(self._create_hotkeys_tab(), "Raccourcis")
        layout.addWidget(tabs)
        
        # Boutons
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        cancel_btn = QPushButton("Annuler")
        cancel_btn.clicked.connect(self.reject)
        buttons_layout.addWidget(cancel_btn)
        
        save_btn = QPushButton("Enregistrer")
        save_btn.setProperty("class", "primary")
        save_btn.clicked.connect(self._save_and_close)
        buttons_layout.addWidget(save_btn)
        
        layout.addLayout(buttons_layout)
    
    def _create_general_tab(self) -> QWidget:
        """Crée l'onglet Général"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)
        
        # Mode portable
        storage_group = QGroupBox("Stockage")
        storage_layout = QVBoxLayout(storage_group)
        
        self._portable_check = QCheckBox(
            "Mode portable (configuration à côté de l'exécutable)"
        )
        storage_layout.addWidget(self._portable_check)
        
        storage_info = QLabel(
            "En mode standard, les fichiers sont stockés dans %APPDATA%\\DofusManager"
        )
        storage_info.setStyleSheet(f"color: {StyleManager.COLORS['text_muted']}; font-size: 11px;")
        storage_layout.addWidget(storage_info)
        
        layout.addWidget(storage_group)
        
        # Interface
        ui_group = QGroupBox("Interface")
        ui_layout = QFormLayout(ui_group)
        
        self._tray_check = QCheckBox("Réduire dans la zone de notification")
        ui_layout.addRow(self._tray_check)
        
        self._autoscan_check = QCheckBox("Scanner automatiquement au démarrage")
        ui_layout.addRow(self._autoscan_check)
        
        layout.addWidget(ui_group)
        
        layout.addStretch()
        return tab
    
    def _create_sync_tab(self) -> QWidget:
        """Crée l'onglet Synchronisation"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)
        
        # Délais
        delay_group = QGroupBox("Délai aléatoire entre injections")
        delay_layout = QFormLayout(delay_group)
        
        self._delay_check = QCheckBox("Activer le délai aléatoire")
        delay_layout.addRow(self._delay_check)
        
        delay_range_layout = QHBoxLayout()
        
        self._delay_min = QSpinBox()
        self._delay_min.setRange(0, 1000)
        self._delay_min.setSuffix(" ms")
        delay_range_layout.addWidget(self._delay_min)
        
        delay_range_layout.addWidget(QLabel("à"))
        
        self._delay_max = QSpinBox()
        self._delay_max.setRange(0, 1000)
        self._delay_max.setSuffix(" ms")
        delay_range_layout.addWidget(self._delay_max)
        
        delay_range_layout.addStretch()
        
        delay_layout.addRow("Plage:", delay_range_layout)
        
        layout.addWidget(delay_group)
        
        # Options de clic
        click_group = QGroupBox("Options de clic")
        click_layout = QVBoxLayout(click_group)
        
        self._sync_left_check = QCheckBox("Synchroniser les clics gauche")
        click_layout.addWidget(self._sync_left_check)
        
        self._sync_right_check = QCheckBox("Synchroniser les clics droit")
        click_layout.addWidget(self._sync_right_check)
        
        layout.addWidget(click_group)
        
        # Sécurité
        security_group = QGroupBox("Sécurité")
        security_layout = QVBoxLayout(security_group)
        
        self._autostop_check = QCheckBox(
            "Arrêter automatiquement si moins de 2 fenêtres"
        )
        security_layout.addWidget(self._autostop_check)
        
        self._focus_check = QCheckBox(
            "Arrêter si focus hors Dofus"
        )
        security_layout.addWidget(self._focus_check)
        
        layout.addWidget(security_group)
        
        layout.addStretch()
        return tab
    
    def _create_hotkeys_tab(self) -> QWidget:
        """Crée l'onglet Raccourcis"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(16)
        
        # Info
        info = QLabel(
            "Cliquez sur un bouton puis appuyez sur la touche souhaitée."
        )
        info.setStyleSheet(f"color: {StyleManager.COLORS['text_secondary']};")
        layout.addWidget(info)
        
        # Raccourcis
        hotkeys_group = QGroupBox("Raccourcis globaux")
        hotkeys_layout = QFormLayout(hotkeys_group)
        
        actions = [
            ('toggle_sync', "Activer/Désactiver synchronisation"),
            ('next_window', "Passer à la fenêtre suivante"),
            ('change_leader', "Changer de leader"),
            ('panic_stop', "Arrêt d'urgence (Panic Stop)"),
        ]
        
        self._hotkey_buttons = {}
        
        for action_id, label in actions:
            current_key = self._hotkey_manager.get_key_for_action(action_id) or "?"
            btn = HotkeyButton(action_id, current_key, self._hotkey_manager)
            self._hotkey_buttons[action_id] = btn
            hotkeys_layout.addRow(f"{label}:", btn)
        
        layout.addWidget(hotkeys_group)
        
        # Bouton reset
        reset_btn = QPushButton("Réinitialiser les raccourcis par défaut")
        reset_btn.clicked.connect(self._reset_hotkeys)
        layout.addWidget(reset_btn)
        
        layout.addStretch()
        return tab
    
    def _load_settings(self) -> None:
        """Charge les paramètres actuels"""
        config = self._config.config
        
        # Général
        self._portable_check.setChecked(config.portable_mode)
        self._tray_check.setChecked(config.minimize_to_tray)
        self._autoscan_check.setChecked(config.auto_scan)
        
        # Synchronisation
        self._delay_check.setChecked(self._click_replicator.use_random_delay)
        self._delay_min.setValue(config.sync_delay_min)
        self._delay_max.setValue(config.sync_delay_max)
        self._sync_left_check.setChecked(self._click_replicator.sync_left_click)
        self._sync_right_check.setChecked(self._click_replicator.sync_right_click)
        self._autostop_check.setChecked(True)  # Toujours actif pour sécurité
        self._focus_check.setChecked(False)
    
    def _save_and_close(self) -> None:
        """Sauvegarde les paramètres et ferme"""
        config = self._config.config
        
        # Général
        config.portable_mode = self._portable_check.isChecked()
        config.minimize_to_tray = self._tray_check.isChecked()
        config.auto_scan = self._autoscan_check.isChecked()
        
        # Synchronisation
        config.sync_delay_min = self._delay_min.value()
        config.sync_delay_max = self._delay_max.value()
        
        self._click_replicator.use_random_delay = self._delay_check.isChecked()
        self._click_replicator.sync_left_click = self._sync_left_check.isChecked()
        self._click_replicator.sync_right_click = self._sync_right_check.isChecked()
        self._click_replicator.set_delay(config.sync_delay_min, config.sync_delay_max)
        
        # Sauvegarde les raccourcis
        config.hotkeys = self._hotkey_manager.save_config()
        
        self._config.save()
        self.accept()
    
    def _reset_hotkeys(self) -> None:
        """Réinitialise les raccourcis par défaut"""
        defaults = {
            'toggle_sync': 'F9',
            'next_window': 'F10',
            'change_leader': 'F11',
            'panic_stop': 'F12'
        }
        
        self._hotkey_manager.load_config(defaults)
        
        # Met à jour les boutons
        for action_id, key in defaults.items():
            if action_id in self._hotkey_buttons:
                self._hotkey_buttons[action_id].setText(key)
        
        QMessageBox.information(
            self, "Raccourcis",
            "Les raccourcis ont été réinitialisés."
        )

