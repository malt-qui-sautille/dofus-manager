"""
Panneau de gestion complet - ouvert depuis le compact overlay
Permet de configurer team, zones, synchronisation, raccourcis et disposition
"""

from typing import Optional, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QWidget, QComboBox, QSpinBox, QCheckBox,
    QSlider, QFormLayout, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal

if TYPE_CHECKING:
    from ..core.window_manager import WindowManager
    from ..core.click_replicator import ClickReplicator
    from ..core.zone_manager import ZoneManager
    from ..core.input_listener import InputListener
    from ..core.map_detector import MapDetector
    from ..core.combat_leader_manager import CombatLeaderManager
    from ..core.hotkey_manager import HotkeyManager
    from ..core.layout_manager import LayoutManager

from ..models.profile import ProfileManager, Profile, TeamMember, DOFUS_CLASSES
from ..models.window_info import WindowGroup


STYLE = """
QDialog {
    background-color: #1a1a24;
    color: #ffffff;
    font-family: 'Segoe UI', sans-serif;
}
QTabWidget::pane {
    border: 1px solid #3d3d4d;
    border-radius: 6px;
    background: #121218;
}
QTabBar::tab {
    background: #2d2d3d;
    color: #aaa;
    padding: 8px 16px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #7c3aed;
    color: white;
    font-weight: bold;
}
QTabBar::tab:hover:!selected {
    background: #3d3d4d;
}
QGroupBox {
    font-weight: bold;
    border: 1px solid #3d3d4d;
    border-radius: 6px;
    margin-top: 14px;
    padding-top: 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #7c3aed;
}
QComboBox, QSpinBox, QLineEdit {
    background: #2d2d3d;
    border: 1px solid #3d3d4d;
    border-radius: 4px;
    padding: 4px 8px;
    color: white;
    min-height: 22px;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background: #2d2d3d;
    color: white;
    selection-background-color: #7c3aed;
}
QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 18px; height: 18px;
    border-radius: 4px;
    border: 2px solid #3d3d4d;
    background: #2d2d3d;
}
QCheckBox::indicator:checked {
    background: #7c3aed;
    border-color: #7c3aed;
}
QSlider::groove:horizontal {
    height: 6px; background: #2d2d3d; border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -5px 0;
    background: #7c3aed; border-radius: 8px;
}
QSlider::sub-page:horizontal {
    background: #7c3aed; border-radius: 3px;
}
QPushButton {
    background: #7c3aed;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: bold;
    color: white;
}
QPushButton:hover { background: #8b5cf6; }
QPushButton:pressed { background: #6d28d9; }
QPushButton[flat="true"] {
    background: #2d2d3d;
    border: 1px solid #3d3d4d;
}
QPushButton[flat="true"]:hover { background: #3d3d4d; }
QTableWidget {
    background: #121218;
    border: 1px solid #2d2d3d;
    border-radius: 4px;
    gridline-color: #2d2d3d;
    color: white;
}
QTableWidget::item { padding: 4px; }
QTableWidget::item:selected { background: rgba(124, 58, 237, 0.3); }
QHeaderView::section {
    background: #2d2d3d;
    color: #aaa;
    border: none;
    padding: 6px;
    font-weight: bold;
    font-size: 11px;
}
"""

GROUP_LABELS = {
    "NONE": "Aucun",
    "GROUP_A": "Groupe A",
    "GROUP_B": "Groupe B",
    "GROUP_C": "Groupe C",
}
GROUP_KEYS = list(GROUP_LABELS.keys())


class ManagerPanel(QDialog):
    """
    Panneau de gestion complet avec onglets.
    Partage les memes instances de managers que le CompactOverlay.
    """

    profile_changed = pyqtSignal()

    def __init__(
        self,
        window_manager: 'WindowManager',
        click_replicator: 'ClickReplicator',
        zone_manager: 'ZoneManager',
        input_listener: 'InputListener',
        map_detector: 'MapDetector',
        combat_leader_manager: 'CombatLeaderManager',
        hotkey_manager: 'HotkeyManager',
        profile_manager: ProfileManager,
        layout_manager: Optional['LayoutManager'] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._wm = window_manager
        self._cr = click_replicator
        self._zm = zone_manager
        self._il = input_listener
        self._md = map_detector
        self._clm = combat_leader_manager
        self._hm = hotkey_manager
        self._pm = profile_manager
        self._lm = layout_manager

        self.setWindowTitle("Dofus Manager - Gestion")
        self.setMinimumSize(620, 520)
        self.resize(680, 580)
        self.setStyleSheet(STYLE)

        self._build_ui()
        self._load_state()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Profile selector
        prof_row = QHBoxLayout()
        prof_row.addWidget(QLabel("Profil :"))
        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(180)
        self._profile_combo.currentTextChanged.connect(self._on_profile_selected)
        prof_row.addWidget(self._profile_combo, 1)

        self._save_btn = QPushButton("Sauvegarder")
        self._save_btn.clicked.connect(self._save_profile)
        prof_row.addWidget(self._save_btn)
        root.addLayout(prof_row)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_team_tab(), "Team")
        self._tabs.addTab(self._build_zones_tab(), "Zones")
        self._tabs.addTab(self._build_sync_tab(), "Synchronisation")
        self._tabs.addTab(self._build_hotkeys_tab(), "Raccourcis")
        if self._lm is not None:
            self._tabs.addTab(self._build_layout_tab(), "Disposition")
        root.addWidget(self._tabs, 1)

        # Close button
        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        root.addLayout(close_row)

    # ---- Team tab ----

    def _build_team_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        info = QLabel("Configurez classe, initiative et groupe pour chaque personnage. "
                       "Ces valeurs sont auto-appliquees au scan.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #8e8e9e; font-size: 11px; margin-bottom: 6px;")
        layout.addWidget(info)

        self._team_table = QTableWidget(0, 4)
        self._team_table.setHorizontalHeaderLabels(["Personnage", "Classe", "Initiative", "Groupe"])
        self._team_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._team_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self._team_table.horizontalHeader().resizeSection(1, 130)
        self._team_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self._team_table.horizontalHeader().resizeSection(2, 80)
        self._team_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self._team_table.horizontalHeader().resizeSection(3, 120)
        self._team_table.verticalHeader().setVisible(False)
        self._team_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._team_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self._team_table, 1)

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("Rafraichir")
        refresh_btn.setProperty("flat", True)
        refresh_btn.clicked.connect(self._populate_team_table)
        btn_row.addWidget(refresh_btn)
        btn_row.addStretch()
        save_team_btn = QPushButton("Sauvegarder la team")
        save_team_btn.clicked.connect(self._save_team)
        btn_row.addWidget(save_team_btn)
        layout.addLayout(btn_row)

        return w

    # ---- Zones tab ----

    def _build_zones_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        info = QLabel("Ouvrez l'editeur de zones pour definir les zones d'exclusion / autorisation de clics.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #8e8e9e; font-size: 11px; margin-bottom: 6px;")
        layout.addWidget(info)

        open_editor_btn = QPushButton("Ouvrir l'editeur de zones")
        open_editor_btn.clicked.connect(self._open_zone_editor)
        layout.addWidget(open_editor_btn)

        layout.addStretch()
        return w

    # ---- Sync tab ----

    def _build_sync_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        # Click sync group
        click_grp = QGroupBox("Clics")
        cl = QVBoxLayout(click_grp)
        self._sync_left_cb = QCheckBox("Synchroniser clic gauche")
        self._sync_right_cb = QCheckBox("Synchroniser clic droit")
        cl.addWidget(self._sync_left_cb)
        cl.addWidget(self._sync_right_cb)
        layout.addWidget(click_grp)

        # Delay group
        delay_grp = QGroupBox("Delais")
        dl = QFormLayout(delay_grp)
        self._random_delay_cb = QCheckBox("Delai aleatoire")
        dl.addRow(self._random_delay_cb)

        min_row = QHBoxLayout()
        self._delay_min_slider = QSlider(Qt.Orientation.Horizontal)
        self._delay_min_slider.setRange(0, 500)
        self._delay_min_label = QLabel("0 ms")
        self._delay_min_label.setFixedWidth(50)
        self._delay_min_slider.valueChanged.connect(lambda v: self._delay_min_label.setText(f"{v} ms"))
        min_row.addWidget(self._delay_min_slider)
        min_row.addWidget(self._delay_min_label)
        dl.addRow("Min:", min_row)

        max_row = QHBoxLayout()
        self._delay_max_slider = QSlider(Qt.Orientation.Horizontal)
        self._delay_max_slider.setRange(0, 1000)
        self._delay_max_label = QLabel("0 ms")
        self._delay_max_label.setFixedWidth(50)
        self._delay_max_slider.valueChanged.connect(lambda v: self._delay_max_label.setText(f"{v} ms"))
        max_row.addWidget(self._delay_max_slider)
        max_row.addWidget(self._delay_max_label)
        dl.addRow("Max:", max_row)
        layout.addWidget(delay_grp)

        # Combat group
        combat_grp = QGroupBox("Combat")
        cbl = QVBoxLayout(combat_grp)
        self._auto_rotation_cb = QCheckBox("Rotation auto du leader")
        self._auto_join_cb = QCheckBox("Entree auto en combat")
        cbl.addWidget(self._auto_rotation_cb)
        cbl.addWidget(self._auto_join_cb)
        layout.addWidget(combat_grp)

        overlay_grp = QGroupBox("Overlay compact")
        ovl = QVBoxLayout(overlay_grp)
        self._show_thumbnails_cb = QCheckBox(
            "Afficher les apercus fenetre (miniatures entre nom et statut)"
        )
        self._show_thumbnails_cb.setToolTip(
            "Desactiver pour gagner de la place CPU et masquer la colonne des captures."
        )
        ovl.addWidget(self._show_thumbnails_cb)
        layout.addWidget(overlay_grp)

        layout.addStretch()
        return w

    # ---- Hotkeys tab ----

    def _build_hotkeys_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        info = QLabel("Cliquez sur un champ puis appuyez sur la touche souhaitee.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #8e8e9e; font-size: 11px; margin-bottom: 6px;")
        layout.addWidget(info)

        grp = QGroupBox("Raccourcis clavier")
        fl = QFormLayout(grp)

        action_labels = {
            'toggle_sync': 'Toggle sync',
            'next_window': 'Fenetre suivante',
            'change_leader': 'Changer leader',
            'panic_stop': 'Arret urgence',
        }
        self._hotkey_buttons: dict[str, QPushButton] = {}
        for action, label in action_labels.items():
            btn = QPushButton("...")
            btn.setFixedWidth(100)
            btn.setProperty("flat", True)
            btn.clicked.connect(lambda checked, a=action: self._record_hotkey(a))
            self._hotkey_buttons[action] = btn
            fl.addRow(f"{label} :", btn)

        layout.addWidget(grp)
        layout.addStretch()
        return w

    # ---- Layout tab ----

    def _build_layout_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        info = QLabel("Disposez automatiquement les fenetres Dofus sur l'ecran.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #8e8e9e; font-size: 11px; margin-bottom: 6px;")
        layout.addWidget(info)

        from ..core.layout_manager import LayoutType
        buttons = [
            ("Empiler (superposer)", LayoutType.STACK),
            ("Grille", LayoutType.GRID),
            ("Cascade", LayoutType.CASCADE),
            ("Horizontal", LayoutType.HORIZONTAL),
            ("Vertical", LayoutType.VERTICAL),
            ("Centrer", LayoutType.CENTER),
        ]
        for label, lt in buttons:
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked, t=lt: self._apply_layout(t))
            layout.addWidget(btn)

        layout.addStretch()
        return w

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def _load_state(self):
        """Load current state from managers into UI widgets."""
        # Profile combo
        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        for name in self._pm.get_profile_names():
            self._profile_combo.addItem(name)
        if self._pm.current_profile:
            idx = self._profile_combo.findText(self._pm.current_profile.name)
            if idx >= 0:
                self._profile_combo.setCurrentIndex(idx)
        self._profile_combo.blockSignals(False)

        self._populate_team_table()
        self._load_sync_state()
        self._load_hotkeys_state()

    def _populate_team_table(self):
        """Fill team table from detected windows + profile data."""
        windows = self._wm.windows
        profile = self._pm.current_profile
        self._team_table.setRowCount(len(windows))

        for row, win in enumerate(windows):
            member: Optional[TeamMember] = None
            if profile:
                member = profile.get_team_member(win.display_name)

            # Name (read-only label)
            name_item = QTableWidgetItem(win.display_name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            name_item.setData(Qt.ItemDataRole.UserRole, win.hwnd)
            self._team_table.setItem(row, 0, name_item)

            # Class combo
            class_combo = QComboBox()
            class_combo.addItem("")
            class_combo.addItems(DOFUS_CLASSES)
            if member and member.class_name:
                idx = class_combo.findText(member.class_name)
                if idx >= 0:
                    class_combo.setCurrentIndex(idx)
            self._team_table.setCellWidget(row, 1, class_combo)

            # Initiative spin
            init_spin = QSpinBox()
            init_spin.setRange(0, 8)
            init_spin.setValue(member.initiative if member else win.initiative)
            self._team_table.setCellWidget(row, 2, init_spin)

            # Group combo
            group_combo = QComboBox()
            for key, label in GROUP_LABELS.items():
                group_combo.addItem(label, key)
            current_group = member.group if member else win.group.name
            gidx = GROUP_KEYS.index(current_group) if current_group in GROUP_KEYS else 0
            group_combo.setCurrentIndex(gidx)
            self._team_table.setCellWidget(row, 3, group_combo)

    def _load_sync_state(self):
        self._sync_left_cb.setChecked(self._cr.sync_left_click)
        self._sync_right_cb.setChecked(self._cr.sync_right_click)
        self._random_delay_cb.setChecked(self._cr.use_random_delay)
        self._delay_min_slider.setValue(self._cr._delay_min)
        self._delay_max_slider.setValue(self._cr._delay_max)
        self._auto_rotation_cb.setChecked(self._clm.is_enabled)
        self._auto_join_cb.setChecked(self._clm.auto_join_combat)
        prof = self._pm.current_profile
        self._show_thumbnails_cb.setChecked(
            prof.sync_config.show_window_thumbnails if prof else True
        )

    def _load_hotkeys_state(self):
        for action, btn in self._hotkey_buttons.items():
            key = self._hm.get_key_for_action(action)
            btn.setText(key if key else "---")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _on_profile_selected(self, name: str):
        if self._pm.set_current(name):
            self._apply_profile_to_managers()
            self._populate_team_table()
            self._load_sync_state()
            self._load_hotkeys_state()

    def _apply_profile_to_managers(self):
        """Push current profile settings into the live managers."""
        profile = self._pm.current_profile
        if not profile:
            return
        self._zm.set_zones(profile.zones)
        self._zm.combat_mode = profile.sync_config.combat_mode
        self._cr.sync_left_click = profile.sync_config.sync_left_click
        self._cr.sync_right_click = profile.sync_config.sync_right_click
        self._cr.use_random_delay = profile.sync_config.use_random_delay
        self._cr.set_delay(profile.sync_config.delay_min, profile.sync_config.delay_max)

    def _save_team(self):
        """Save team table data into current profile's team_members."""
        profile = self._pm.current_profile
        if not profile:
            QMessageBox.warning(self, "Erreur", "Aucun profil selectionne.")
            return

        members: list[TeamMember] = []
        for row in range(self._team_table.rowCount()):
            name_item = self._team_table.item(row, 0)
            if not name_item:
                continue
            name = name_item.text()
            hwnd = name_item.data(Qt.ItemDataRole.UserRole)

            class_combo: QComboBox = self._team_table.cellWidget(row, 1)
            init_spin: QSpinBox = self._team_table.cellWidget(row, 2)
            group_combo: QComboBox = self._team_table.cellWidget(row, 3)

            class_name = class_combo.currentText() if class_combo else ""
            initiative = init_spin.value() if init_spin else 0
            group_key = group_combo.currentData() if group_combo else "NONE"

            members.append(TeamMember(
                name=name,
                initiative=initiative,
                class_name=class_name,
                group=group_key,
            ))

            # Also apply to live window
            win = self._wm.get_window(hwnd)
            if win:
                win.initiative = initiative
                try:
                    win.group = WindowGroup[group_key]
                except KeyError:
                    pass

        profile.team_members = members
        profile.zones = list(self._zm.zones)
        self._pm.save_profile(profile)
        print(f"[ManagerPanel] Team sauvegardee ({len(members)} membres) dans profil '{profile.name}'")

    def _save_profile(self):
        """Full profile save: team + sync + hotkeys."""
        self._save_team()

        profile = self._pm.current_profile
        if not profile:
            return

        # Sync settings
        profile.sync_config.sync_left_click = self._sync_left_cb.isChecked()
        profile.sync_config.sync_right_click = self._sync_right_cb.isChecked()
        profile.sync_config.use_random_delay = self._random_delay_cb.isChecked()
        profile.sync_config.delay_min = self._delay_min_slider.value()
        profile.sync_config.delay_max = self._delay_max_slider.value()
        profile.sync_config.show_window_thumbnails = self._show_thumbnails_cb.isChecked()

        # Apply sync to live managers
        self._cr.sync_left_click = profile.sync_config.sync_left_click
        self._cr.sync_right_click = profile.sync_config.sync_right_click
        self._cr.use_random_delay = profile.sync_config.use_random_delay
        self._cr.set_delay(profile.sync_config.delay_min, profile.sync_config.delay_max)

        # Combat
        if self._auto_rotation_cb.isChecked():
            self._clm.enable()
        else:
            self._clm.disable()
        self._clm.auto_join_combat = self._auto_join_cb.isChecked()

        # Hotkeys
        hotkey_config = self._hm.save_config()
        profile.hotkeys.toggle_sync = hotkey_config.get('toggle_sync', 'F9')
        profile.hotkeys.next_window = hotkey_config.get('next_window', 'F10')
        profile.hotkeys.change_leader = hotkey_config.get('change_leader', 'F11')
        profile.hotkeys.panic_stop = hotkey_config.get('panic_stop', 'F12')

        self._pm.save_profile(profile)
        self.profile_changed.emit()
        print(f"[ManagerPanel] Profil '{profile.name}' sauvegarde")

    def _open_zone_editor(self):
        from .zone_editor import ZoneEditorDialog
        dialog = ZoneEditorDialog(self._zm, self, self._wm,
                                  profile_manager=self._pm)
        dialog.exec()

    def _record_hotkey(self, action: str):
        btn = self._hotkey_buttons[action]
        btn.setText("Appuyez...")
        self._hm.start_recording(action)
        self._hm.recording_key.connect(lambda key, a=action: self._on_hotkey_recorded(a, key))

    def _on_hotkey_recorded(self, action: str, key: str):
        btn = self._hotkey_buttons.get(action)
        if btn:
            btn.setText(key)
        try:
            self._hm.recording_key.disconnect()
        except Exception:
            pass

    def _apply_layout(self, layout_type):
        if self._lm:
            self._lm.apply_layout(layout_type)

    # ------------------------------------------------------------------
    # Auto-assign from profile on scan
    # ------------------------------------------------------------------

    def apply_team_from_profile(self):
        """
        Auto-assign initiative, class and group to detected windows
        based on current profile's team_members.
        Call this after a window scan.
        """
        profile = self._pm.current_profile
        if not profile or not profile.team_members:
            return

        for win in self._wm.windows:
            member = profile.get_team_member(win.display_name)
            if not member:
                continue
            if member.initiative and member.initiative != win.initiative:
                win.initiative = member.initiative
            if member.group and member.group != "NONE":
                try:
                    win.group = WindowGroup[member.group]
                except KeyError:
                    pass
        print("[ManagerPanel] Auto-assignation team appliquee depuis le profil")
