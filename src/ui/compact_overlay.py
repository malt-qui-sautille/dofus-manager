"""
Interface compacte pour overlay sur le jeu Dofus
Conçue pour s'intégrer dans la zone du chat (~420x240px)
Redimensionnable et déplaçable
"""

from typing import Optional, TYPE_CHECKING
from pathlib import Path
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QSpinBox, QListWidget, QListWidgetItem,
    QAbstractItemView, QToolButton, QMenu,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QPoint, QSize
from PyQt6.QtGui import QMouseEvent, QCursor, QPixmap, QResizeEvent

if TYPE_CHECKING:
    from ..core.window_manager import WindowManager
    from ..core.click_replicator import ClickReplicator
    from ..core.map_detector import MapDetector
    from ..core.combat_leader_manager import CombatLeaderManager
    from ..core.zone_manager import ZoneManager
    from ..core.input_listener import InputListener
    from ..core.hotkey_manager import HotkeyManager
    from ..core.layout_manager import LayoutManager

from ..models.window_info import WindowInfo, WindowStatus, GameStatus
from ..models.profile import ProfileManager
from ..utils.config import ConfigManager
from ..utils.paths import get_data_dir
from ..utils.constants import (
    MAX_DO_WINDOWS,
    COMPACT_THUMB_REFRESH_MS,
    COMPACT_LIST_ROW_MIN,
    COMPACT_LIST_ROW_MAX,
    COMPACT_COL_ORDER_W,
    COMPACT_COL_CLASS_W,
    COMPACT_COL_NAME_STRETCH,
    COMPACT_COL_STATUS_W,
    COMPACT_COL_SOUL_W,
    COMPACT_COL_INIT_SPIN_W,
    COMPACT_THUMB_FRAC_LIST_WIDTH,
    COMPACT_THUMB_FRAC_ROW_HEIGHT,
    COMPACT_THUMB_SIDE_MIN,
    COMPACT_THUMB_SIDE_ABS_MAX,
)
from ..utils.window_thumb import hwnd_to_thumbnail_pixmap

_ICON_CACHE: dict[str, QPixmap] = {}
_CLASSES_DIR: Path = get_data_dir() / "images" / "classes"


def _get_class_pixmap(class_name: str, size: int = 20) -> QPixmap:
    key = f"{class_name}_{size}"
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    fname = class_name.lower().replace("é", "e").replace("è", "e") + ".png"
    path = _CLASSES_DIR / fname
    if not path.exists():
        path = _CLASSES_DIR / "unknown.png"
    pm = QPixmap(str(path))
    if not pm.isNull():
        pm = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    _ICON_CACHE[key] = pm
    return pm


def _get_soul_pixmap(size: int = 16) -> QPixmap:
    key = f"soul_{size}"
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    path = _CLASSES_DIR / "soul_stone.png"
    pm = QPixmap(str(path))
    if not pm.isNull():
        pm = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    _ICON_CACHE[key] = pm
    return pm


def _compute_compact_thumb_side(
    list_viewport_width: int, row_h: int, show_thumbnails: bool
) -> int:
    """Cote de la miniature (carre) a partir de la largeur liste et de la hauteur de ligne."""
    if not show_thumbnails or list_viewport_width < 32 or row_h < 20:
        return 0
    tw = int(list_viewport_width * COMPACT_THUMB_FRAC_LIST_WIDTH)
    th = int(row_h * COMPACT_THUMB_FRAC_ROW_HEIGHT)
    raw = min(th, tw, row_h - 4)
    return int(max(COMPACT_THUMB_SIDE_MIN, min(raw, COMPACT_THUMB_SIDE_ABS_MAX)))


class CompactWindowItem(QFrame):
    """Item compact pour une fenêtre (une ligne)"""

    initiative_changed = pyqtSignal(int, int)   # hwnd, initiative
    soul_capture_changed = pyqtSignal(int, bool) # hwnd, enabled
    focus_requested = pyqtSignal(int)            # hwnd

    def __init__(self, window: WindowInfo, is_leader: bool = False, parent=None):
        super().__init__(parent)
        self.window = window
        self._is_leader = is_leader
        self._icon_sz = 20
        self._thumb_side = 32
        self._soul_pix_sz = 16
        self._setup_ui()

    def _setup_ui(self):
        self.setFixedHeight(40)
        self.setStyleSheet("""
            QFrame {
                background-color: #1e1e2a;
                border-radius: 4px;
                margin: 1px 0;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)

        order_txt = f"\U0001f451{self.window.order + 1}" if self._is_leader else f"#{self.window.order + 1}"
        self._order_label = QLabel(order_txt)
        self._order_label.setFixedWidth(COMPACT_COL_ORDER_W)
        self._order_label.setStyleSheet(
            f"color: {'#f59e0b' if self._is_leader else '#7c3aed'}; font-size: 11px; font-weight: bold;"
        )
        layout.addWidget(self._order_label)

        self._class_icon = QLabel()
        self._class_icon.setFixedSize(COMPACT_COL_CLASS_W, COMPACT_COL_CLASS_W)
        self._class_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._update_class_icon()
        layout.addWidget(self._class_icon)

        name = self.window.display_name
        if len(name) > 14:
            name = name[:13] + "\u2026"
        self._name = QLabel(name)
        self._name.setStyleSheet(f"color: {self._get_name_color()}; font-size: 12px; font-weight: 500;")
        layout.addWidget(self._name, COMPACT_COL_NAME_STRETCH)

        self._thumb = QLabel()
        self._thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb.setStyleSheet("""
            QLabel {
                background: #0f0f14;
                border: 1px solid #3d3d4d;
                border-radius: 3px;
            }
        """)
        self._thumb.setScaledContents(False)
        self._thumb.setFixedSize(self._thumb_side, self._thumb_side)
        self._thumb.setToolTip("Aper\u00e7u de la fenetre Dofus")
        layout.addWidget(self._thumb)

        self._status_label = QLabel(self._get_status_text())
        self._status_label.setFixedWidth(COMPACT_COL_STATUS_W)
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setStyleSheet(f"color: {self._get_name_color()}; font-size: 9px; font-weight: 600;")
        layout.addWidget(self._status_label)

        self._soul_icon = QLabel()
        self._soul_icon.setFixedSize(COMPACT_COL_SOUL_W, COMPACT_COL_SOUL_W)
        self._soul_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._update_soul_icon()
        layout.addWidget(self._soul_icon)

        self._init_spin = QSpinBox()
        self._init_spin.setRange(0, 8)
        self._init_spin.setValue(self.window.initiative)
        self._init_spin.setFixedSize(COMPACT_COL_INIT_SPIN_W, 24)
        self._init_spin.setStyleSheet("""
            QSpinBox {
                background: #2d2d3d;
                border: 1px solid #3d3d4d;
                border-radius: 3px;
                color: #fff;
                font-size: 11px;
                padding: 0 3px;
            }
            QSpinBox::up-button, QSpinBox::down-button { width: 12px; }
        """)
        self._init_spin.setToolTip("Initiative (ordre de tour)")
        self._init_spin.valueChanged.connect(self._on_initiative_changed)
        layout.addWidget(self._init_spin)

    def _update_class_icon(self):
        cn = self.window.class_name
        sz = self._icon_sz
        pm = _get_class_pixmap(cn, sz) if cn else _get_class_pixmap("unknown", sz)
        if not pm.isNull():
            self._class_icon.setPixmap(pm)
        else:
            self._class_icon.setText("?")
            self._class_icon.setStyleSheet("color:#5e5e6e; font-size:12px;")

    def apply_row_layout(self, row_height: int, thumb_side: int) -> None:
        """Ajuste hauteur de ligne et taille miniature (remplit la liste). thumb_side<=0 masque l'apercu."""
        row_height = max(COMPACT_LIST_ROW_MIN, row_height)
        self.setFixedHeight(row_height)
        lay = self.layout()
        if lay and isinstance(lay, QHBoxLayout):
            ni = lay.indexOf(self._name)
            if ni >= 0:
                lay.setStretch(ni, COMPACT_COL_NAME_STRETCH)
        self._order_label.setFixedWidth(COMPACT_COL_ORDER_W)
        self._status_label.setFixedWidth(COMPACT_COL_STATUS_W)
        if thumb_side <= 0:
            self._thumb_side = 0
            self._thumb.setVisible(False)
            self._thumb.clear()
            self._thumb.setText("")
            self._thumb.setFixedSize(0, 0)
        else:
            self._thumb_side = thumb_side
            self._thumb.setVisible(True)
            self._thumb.setFixedSize(thumb_side, thumb_side)
        cls_side = max(16, min(COMPACT_COL_CLASS_W, row_height - 8))
        self._icon_sz = max(14, min(22, row_height // 2 - 2))
        self._class_icon.setFixedSize(cls_side, cls_side)
        self._update_class_icon()
        spin_h = max(20, min(row_height - 6, 30))
        self._init_spin.setFixedSize(COMPACT_COL_INIT_SPIN_W, spin_h)
        soul_sz = max(12, min(COMPACT_COL_SOUL_W, row_height // 2))
        self._soul_pix_sz = soul_sz
        self._soul_icon.setFixedSize(soul_sz, soul_sz)
        self._update_soul_icon()

    def set_thumbnail(self, pm: Optional[QPixmap]) -> None:
        if pm is not None and not pm.isNull():
            self._thumb.setPixmap(pm)
            self._thumb.setText("")
        else:
            self._thumb.clear()
            self._thumb.setText("")

    def _update_soul_icon(self):
        if self.window.soul_capture:
            sz = getattr(self, "_soul_pix_sz", 16)
            pm = _get_soul_pixmap(sz)
            if not pm.isNull():
                self._soul_icon.setPixmap(pm)
            else:
                self._soul_icon.setText("\u2666")
                self._soul_icon.setStyleSheet("color:#9333ea; font-size:12px;")
            self._soul_icon.setToolTip("Pierre d'\u00e2me activ\u00e9e")
            self._soul_icon.setVisible(True)
        else:
            self._soul_icon.clear()
            self._soul_icon.setToolTip("")
            self._soul_icon.setVisible(False)

    def _get_status_text(self) -> str:
        texts = {
            GameStatus.UNKNOWN: "",
            GameStatus.IN_COMBAT: "\u2694 Combat",
            GameStatus.IN_COMBAT_PREPARATION: "\u2694 Pr\u00e9pa",
            GameStatus.IN_COMBAT_ACTIVE: "\u2694 Tour",
            GameStatus.MOVING: "\u25b6 D\u00e9pl.",
        }
        return texts.get(self.window.game_status, "")

    def _get_name_color(self) -> str:
        colors = {
            GameStatus.UNKNOWN: "#e2e2e2",
            GameStatus.IN_COMBAT: "#ef4444",
            GameStatus.IN_COMBAT_PREPARATION: "#f59e0b",
            GameStatus.IN_COMBAT_ACTIVE: "#fb923c",
            GameStatus.MOVING: "#4ade80",
        }
        return colors.get(self.window.game_status, "#e2e2e2")

    def _on_initiative_changed(self, value: int):
        self.initiative_changed.emit(self.window.hwnd, value)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e1e2e;
                border: 1px solid #3d3d4d;
                border-radius: 4px;
                padding: 4px 0;
                color: #e2e2e2;
                font-size: 12px;
            }
            QMenu::item { padding: 6px 16px; }
            QMenu::item:selected { background: #2d2d40; color: #fff; }
        """)
        soul_action = menu.addAction(
            "\u2666 Pierre d'\u00e2me" if not self.window.soul_capture
            else "\u2716 Retirer pierre d'\u00e2me"
        )
        soul_action.triggered.connect(self._toggle_soul_capture)
        menu.exec(event.globalPos())

    def _toggle_soul_capture(self):
        new_val = not self.window.soul_capture
        self.window.soul_capture = new_val
        self._update_soul_icon()
        self.soul_capture_changed.emit(self.window.hwnd, new_val)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            spin_rect = self._init_spin.geometry()
            if not spin_rect.contains(pos):
                self.focus_requested.emit(self.window.hwnd)
        super().mousePressEvent(event)

    def update_data(self, window: WindowInfo, is_leader: bool):
        self.window = window
        self._is_leader = is_leader

        order_txt = f"\U0001f451{window.order + 1}" if is_leader else f"#{window.order + 1}"
        self._order_label.setText(order_txt)
        self._order_label.setStyleSheet(
            f"color: {'#f59e0b' if is_leader else '#7c3aed'}; font-size: 11px; font-weight: bold;"
        )

        self._update_class_icon()

        name = window.display_name
        if len(name) > 15:
            name = name[:14] + "\u2026"
        self._name.setText(name)
        self._name.setStyleSheet(f"color: {self._get_name_color()}; font-size: 12px; font-weight: 500;")

        self._status_label.setText(self._get_status_text())
        self._status_label.setStyleSheet(f"color: {self._get_name_color()}; font-size: 9px; font-weight: 600;")

        self._update_soul_icon()

        if self._init_spin.value() != window.initiative:
            self._init_spin.blockSignals(True)
            self._init_spin.setValue(window.initiative)
            self._init_spin.blockSignals(False)


class CompactOverlay(QWidget):
    """
    Interface compacte pour overlay dans le chat Dofus
    Dimensions cibles: ~420x240 pixels
    Déplaçable par drag sur le header
    """
    
    # Signaux
    sync_toggled = pyqtSignal(bool)  # True = start, False = stop
    emergency_stop = pyqtSignal()
    edit_zones_clicked = pyqtSignal()
    open_panel_clicked = pyqtSignal()
    
    def __init__(
        self,
        window_manager: 'WindowManager',
        click_replicator: 'ClickReplicator',
        map_detector: 'MapDetector',
        combat_leader_manager: 'CombatLeaderManager',
        zone_manager: 'ZoneManager' = None,
        input_listener: 'InputListener' = None,
        hotkey_manager: 'HotkeyManager' = None,
        profile_manager: 'ProfileManager' = None,
        layout_manager: 'LayoutManager' = None,
        group_inviter: 'GroupInviter' = None,
        parent=None
    ):
        super().__init__(parent)
        
        self._window_manager = window_manager
        self._click_replicator = click_replicator
        self._map_detector = map_detector
        self._combat_leader_manager = combat_leader_manager
        self._zone_manager = zone_manager
        self._input_listener = input_listener
        self._hotkey_manager = hotkey_manager
        self._profile_manager = profile_manager
        self._layout_manager = layout_manager
        self._group_inviter = group_inviter
        
        self._window_items: dict[int, CompactWindowItem] = {}
        
        # Pour le drag de la fenêtre
        self._drag_position: Optional[QPoint] = None
        
        # Pour le redimensionnement
        self._resize_edge: Optional[str] = None  # 'right', 'bottom', 'corner'
        self._resize_start_pos: Optional[QPoint] = None
        self._resize_start_size: Optional[QSize] = None
        self._edge_margin = 8  # Marge pour détecter les bords
        
        self._mitm_proxy = None
        self._mitm_timer: Optional[QTimer] = None
        
        self._thumb_timer = QTimer(self)
        self._thumb_timer.setInterval(COMPACT_THUMB_REFRESH_MS)
        self._thumb_timer.timeout.connect(self._refresh_thumbnails)
        self._show_thumbnails = True
        
        self._setup_ui()
        self._setup_connections()
        
        # Active la détection de carte et rotation leader par défaut
        QTimer.singleShot(500, self._auto_start_features)
    
    def _auto_start_features(self):
        """Au lancement : pas de scan carte/combat (demarre avec la synchro). MITM seulement si configure."""
        self._apply_mitm_settings()
    
    def _apply_mitm_settings(self):
        """Applique les paramètres Frida (démarre ou arrête le proxy)"""
        config = ConfigManager()
        config.initialize()
        if config.config.use_fritm_map:
            self._start_fritm_proxy(
                port=config.config.fritm_port,
                dofus_path=config.config.dofus_path or None,
                mode=config.config.fritm_mode
            )
        else:
            self._stop_mitm_proxy()

    def _start_fritm_proxy(self, port: int, dofus_path: Optional[str] = None, mode: str = "attach"):
        """Démarre le proxy Frida pour la détection de carte"""
        try:
            from ..experimental.fritm_map_proxy import FritmMapProxy, get_map_coordinates, FRITM_AVAILABLE
            self._stop_mitm_proxy()
            if not FRITM_AVAILABLE:
                print("[Fritm] fritm non installé. pip install fritm frida")
                return
            self._mitm_proxy = FritmMapProxy(port=port, dofus_path=dofus_path, mode=mode)
            if self._mitm_proxy.start():
                self._mitm_timer = QTimer(self)
                self._mitm_timer.timeout.connect(self._on_mitm_tick)
                self._mitm_timer.start(500)
            else:
                self._mitm_proxy = None
        except Exception as e:
            print(f"[Fritm] Erreur: {e}")

    def _stop_mitm_proxy(self):
        """Arrête le proxy Frida"""
        if self._mitm_timer:
            self._mitm_timer.stop()
            self._mitm_timer.deleteLater()
            self._mitm_timer = None
        if self._mitm_proxy:
            try:
                self._mitm_proxy.stop()
            except Exception:
                pass
            self._mitm_proxy = None

    def _on_mitm_tick(self):
        """Callback périodique pour mettre à jour les coords MITM sur le leader"""
        if not self._mitm_proxy:
            return
        try:
            from ..experimental.fritm_map_proxy import get_map_coordinates
            coords = get_map_coordinates()
            if coords and self._window_manager.leader:
                leader = self._window_manager.leader
                leader.map_coords = (coords[0], coords[1])
        except Exception:
            pass
    
    def _setup_ui(self):
        self.setMinimumSize(380, 400)
        self.resize(460, 500)
        self.setWindowTitle("Dofus Sync")
        self.setMouseTracking(True)

        self.setStyleSheet("""
            QWidget {
                background-color: rgba(22, 22, 32, 240);
                color: #ffffff;
                font-family: 'Segoe UI', sans-serif;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 6, 8, 6)
        main_layout.setSpacing(5)

        # ── Header : titre + START + menu hamburger + fermer ──
        header = QHBoxLayout()
        header.setSpacing(6)

        title = QLabel("⚡ Dofus Sync")
        title.setStyleSheet("font-size: 13px; font-weight: bold; color: #7c3aed;")
        header.addWidget(title)

        header.addStretch()

        self._sync_btn = QPushButton("▶  START")
        self._sync_btn.setFixedSize(100, 30)
        self._sync_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._sync_btn.setStyleSheet("""
            QPushButton {
                background: #7c3aed;
                border: none;
                border-radius: 6px;
                color: white;
                font-size: 12px;
                font-weight: bold;
                letter-spacing: 0.5px;
            }
            QPushButton:hover { background: #8b5cf6; }
            QPushButton:pressed { background: #6d28d9; }
        """)
        self._sync_btn.clicked.connect(self._on_sync_clicked)
        header.addWidget(self._sync_btn)

        # Menu hamburger
        self._menu_btn = QToolButton()
        self._menu_btn.setText("☰")
        self._menu_btn.setFixedSize(32, 30)
        self._menu_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._menu_btn.setStyleSheet("""
            QToolButton {
                background: #2a2a3a;
                border: 1px solid #3d3d4d;
                border-radius: 6px;
                font-size: 15px;
                color: #c4b5fd;
            }
            QToolButton:hover { background: #3a3a4d; }
            QToolButton::menu-indicator { image: none; }
        """)

        menu = QMenu(self._menu_btn)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e1e2e;
                border: 1px solid #3d3d4d;
                border-radius: 6px;
                padding: 4px 0;
                color: #e2e2e2;
                font-size: 12px;
            }
            QMenu::item {
                padding: 8px 20px 8px 14px;
            }
            QMenu::item:selected {
                background: #2d2d40;
                color: #fff;
            }
            QMenu::separator {
                height: 1px;
                background: #3d3d4d;
                margin: 4px 8px;
            }
            QMenu::indicator {
                width: 16px;
                height: 16px;
                margin-left: 6px;
            }
            QMenu::indicator:checked {
                background: #7c3aed;
                border-radius: 3px;
            }
            QMenu::indicator:unchecked {
                background: #2d2d3d;
                border: 1px solid #3d3d4d;
                border-radius: 3px;
            }
        """)

        self._auto_join_action = menu.addAction("⚔️  Auto-join combat")
        self._auto_join_action.setCheckable(True)
        self._auto_join_action.setChecked(False)
        self._auto_join_action.triggered.connect(self._on_auto_join_toggled)

        self._invite_action = menu.addAction("📨  Inviter le groupe")
        self._invite_action.triggered.connect(self._on_invite_clicked)

        menu.addSeparator()

        menu.addAction("📐  Éditer les zones").triggered.connect(self.edit_zones_clicked.emit)
        menu.addAction("🗂️  Panneau de gestion").triggered.connect(self.open_panel_clicked.emit)
        self._menu_btn.setMenu(menu)
        header.addWidget(self._menu_btn)

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._close_btn.setStyleSheet("""
            QPushButton {
                background: #2a2a3a;
                border: 1px solid #3d3d4d;
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
                color: #6e6e7e;
            }
            QPushButton:hover { background: #ef4444; color: white; }
        """)
        self._close_btn.clicked.connect(self.close)
        header.addWidget(self._close_btn)

        main_layout.addLayout(header)

        # ── En-tête colonnes (largeurs alignees sur les lignes via _sync_column_header) ──
        col_header = QHBoxLayout()
        col_header.setContentsMargins(14, 0, 6, 0)
        col_header.setSpacing(6)

        self._hdr_order = QLabel("")
        self._hdr_order.setFixedWidth(COMPACT_COL_ORDER_W)
        col_header.addWidget(self._hdr_order)

        self._hdr_cls = QLabel("")
        self._hdr_cls.setFixedWidth(COMPACT_COL_CLASS_W)
        col_header.addWidget(self._hdr_cls)

        self._hdr_name = QLabel("Personnage")
        self._hdr_name.setStyleSheet("color: #5e5e6e; font-size: 10px; font-weight: 600;")
        col_header.addWidget(self._hdr_name, COMPACT_COL_NAME_STRETCH)

        self._lbl_thumb_header = QLabel("Aper\u00e7u")
        self._lbl_thumb_header.setFixedWidth(0)
        self._lbl_thumb_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_thumb_header.setStyleSheet("color: #5e5e6e; font-size: 9px; font-weight: 600;")
        col_header.addWidget(self._lbl_thumb_header)

        self._hdr_status = QLabel("Statut")
        self._hdr_status.setFixedWidth(COMPACT_COL_STATUS_W)
        self._hdr_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hdr_status.setStyleSheet("color: #5e5e6e; font-size: 10px; font-weight: 600;")
        col_header.addWidget(self._hdr_status)

        self._hdr_soul = QLabel("")
        self._hdr_soul.setFixedWidth(COMPACT_COL_SOUL_W)
        col_header.addWidget(self._hdr_soul)

        self._hdr_init = QLabel("Init")
        self._hdr_init.setFixedWidth(COMPACT_COL_INIT_SPIN_W)
        self._hdr_init.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hdr_init.setStyleSheet("color: #5e5e6e; font-size: 10px; font-weight: 600;")
        col_header.addWidget(self._hdr_init)

        main_layout.addLayout(col_header)

        # ── Liste des fenêtres ──
        self._list = QListWidget()
        self._list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setSpacing(1)
        self._list.setUniformItemSizes(False)
        self._list.setStyleSheet("""
            QListWidget {
                border: 1px solid #2a2a38;
                border-radius: 6px;
                background: #121218;
            }
            QListWidget::item {
                background-color: transparent;
                border: none;
                padding: 1px;
            }
            QListWidget::item:selected {
                background-color: rgba(124, 58, 237, 0.25);
            }
            QListWidget::item:hover {
                background-color: rgba(124, 58, 237, 0.12);
            }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #3d3d4d;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        self._list.model().rowsMoved.connect(self._on_rows_moved)
        main_layout.addWidget(self._list, 1)

        # ── Footer : STOP + compteur ──
        footer = QHBoxLayout()
        footer.setSpacing(6)

        self._stop_btn = QPushButton("🛑  STOP")
        self._stop_btn.setFixedSize(80, 28)
        self._stop_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._stop_btn.setStyleSheet("""
            QPushButton {
                background: #3b1111;
                border: 1px solid #ef4444;
                border-radius: 5px;
                color: #ef4444;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover { background: #ef4444; color: white; }
        """)
        self._stop_btn.clicked.connect(self.emergency_stop.emit)
        footer.addWidget(self._stop_btn)

        footer.addStretch()

        self._count_label = QLabel("0 fenêtres")
        self._count_label.setStyleSheet("color: #5e5e6e; font-size: 10px;")
        footer.addWidget(self._count_label)

        main_layout.addLayout(footer)

        self._empty_label = QLabel("Aucune fenêtre Dofus détectée\nLancez Dofus puis redémarrez")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet("color: #6e6e7e; font-size: 11px;")
        self._empty_label.setVisible(False)

        self._size_grip = QLabel("⋱")
        self._size_grip.setFixedSize(16, 16)
        self._size_grip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._size_grip.setStyleSheet("color: #4e4e5e; font-size: 12px;")
        self._size_grip.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))

        grip_layout = QHBoxLayout()
        grip_layout.addStretch()
        grip_layout.addWidget(self._size_grip)
        grip_layout.setContentsMargins(0, 0, 2, 2)
        main_layout.addLayout(grip_layout)
    
    def _setup_connections(self):
        """Configure les connexions de signaux"""
        # Window manager
        self._window_manager.windows_changed.connect(self._refresh_list)
        self._window_manager.leader_changed.connect(self._refresh_list)
        
        # Map detector
        self._map_detector.map_updated.connect(self._on_map_updated)
        self._map_detector.status_updated.connect(self._on_status_updated)
        
        # Click replicator
        self._click_replicator.sync_started.connect(self._on_sync_started)
        self._click_replicator.sync_stopped.connect(self._on_sync_stopped)
        
        # Group inviter
        if self._group_inviter:
            self._group_inviter.invite_started.connect(self._on_invite_started)
            self._group_inviter.invite_completed.connect(self._on_invite_completed)
    
    def _refresh_list(self):
        """Rafraîchit la liste des fenêtres"""
        windows = list(self._window_manager.windows)
        leader = self._window_manager.leader
        leader_hwnd = leader.hwnd if leader else None
        
        # Sauvegarde la sélection
        selected_hwnd = None
        current = self._list.currentItem()
        if current:
            selected_hwnd = current.data(Qt.ItemDataRole.UserRole)
        
        # Vide complètement la liste pour garantir l'ordre correct
        self._list.clear()
        for widget in self._window_items.values():
            widget.deleteLater()
        self._window_items.clear()
        
        # Recrée tous les widgets dans l'ordre du window manager
        for i, window in enumerate(windows):
            is_leader = window.hwnd == leader_hwnd
            
            widget = CompactWindowItem(window, is_leader)
            widget.initiative_changed.connect(self._on_initiative_changed)
            widget.soul_capture_changed.connect(self._on_soul_capture_changed)
            widget.focus_requested.connect(self._on_focus_requested)
            self._window_items[window.hwnd] = widget
            
            item = QListWidgetItem()
            item.setSizeHint(widget.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, window.hwnd)
            
            self._list.addItem(item)
            self._list.setItemWidget(item, widget)
            
            # Restaure la sélection
            if window.hwnd == selected_hwnd:
                self._list.setCurrentRow(i)
        
        count = len(windows)
        self._empty_label.setVisible(count == 0)
        self._list.setVisible(count > 0)
        self._count_label.setText(
            f"{count} / {MAX_DO_WINDOWS} fen\u00eatre{'s' if count != 1 else ''}"
        )
        self._apply_thumbnail_preference()
        self._sync_list_row_sizes()
        if count > 0 and self._show_thumbnails:
            self._thumb_timer.start()
        else:
            self._thumb_timer.stop()
    
    def _on_rows_moved(self, parent, start, end, dest, row):
        """Callback quand les lignes sont réorganisées par drag & drop"""
        # Récupère le nouvel ordre
        new_order = []
        for i in range(self._list.count()):
            item = self._list.item(i)
            hwnd = item.data(Qt.ItemDataRole.UserRole)
            if hwnd:
                new_order.append(hwnd)
        
        # Applique le nouvel ordre au window manager
        if new_order:
            self._window_manager.reorder_windows(new_order)
        self._sync_list_row_sizes()
    
    def _on_initiative_changed(self, hwnd: int, initiative: int):
        """Callback quand l'initiative change"""
        window = self._window_manager.get_window(hwnd)
        if window:
            self._window_manager.set_window_initiative(window, initiative)

    def _on_soul_capture_changed(self, hwnd: int, enabled: bool):
        """Callback quand le toggle pierre d'ame change"""
        window = self._window_manager.get_window(hwnd)
        if window:
            window.soul_capture = enabled

    def _on_focus_requested(self, hwnd: int):
        """Auto-focus la fenetre du personnage sans changer le leader"""
        window = self._window_manager.get_window(hwnd)
        if window:
            self._window_manager.bring_to_front(window)

    def _on_map_updated(self, hwnd: int, coords_str: str):
        """Met à jour les coordonnées de carte (no-op, colonne supprimée)"""
        pass
    
    def _on_status_updated(self, hwnd: int, status_str: str):
        """Met a jour le statut de combat (colore le nom)"""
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

            if hwnd in self._window_items:
                item = self._window_items[hwnd]
                item.window = window
                color = item._get_name_color()
                item._name.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 500;")
                item._status_label.setText(item._get_status_text())
                item._status_label.setStyleSheet(f"color: {color}; font-size: 9px; font-weight: 600;")
    
    def _on_auto_join_toggled(self, checked: bool):
        """Toggle l'entree automatique en combat"""
        self._combat_leader_manager.auto_join_combat = checked
        self._click_replicator.sync_right_click = not checked
    
    def _on_invite_clicked(self):
        """Lance l'invitation de groupe"""
        if not self._group_inviter:
            return
        if self._group_inviter.is_busy:
            self._group_inviter.cancel()
            return

        leader = self._window_manager.leader
        if not leader:
            return

        from ..models.window_info import WindowGroup
        group = leader.group if leader.group != WindowGroup.NONE else WindowGroup.NONE
        self._group_inviter.invite_group(group)

    def _on_invite_started(self):
        self._invite_action.setText("⏳  Invitation en cours...")
        self._invite_action.setEnabled(True)

    def _on_invite_completed(self, success: bool):
        self._invite_action.setText("📨  Inviter le groupe")
        self._invite_action.setEnabled(True)

    def _on_sync_clicked(self):
        """Toggle la synchronisation"""
        if self._click_replicator.is_enabled:
            self.sync_toggled.emit(False)
        else:
            self.sync_toggled.emit(True)
    
    def _on_sync_started(self):
        self._sync_btn.setText("⏸  PAUSE")
        self._sync_btn.setStyleSheet("""
            QPushButton {
                background: #b45309;
                border: none;
                border-radius: 6px;
                color: white;
                font-size: 12px;
                font-weight: bold;
                letter-spacing: 0.5px;
            }
            QPushButton:hover { background: #d97706; }
        """)

    def _on_sync_stopped(self):
        self._sync_btn.setText("▶  START")
        self._sync_btn.setStyleSheet("""
            QPushButton {
                background: #7c3aed;
                border: none;
                border-radius: 6px;
                color: white;
                font-size: 12px;
                font-weight: bold;
                letter-spacing: 0.5px;
            }
            QPushButton:hover { background: #8b5cf6; }
            QPushButton:pressed { background: #6d28d9; }
        """)
    
    def show_in_overlay_mode(self):
        """
        Configure la fenêtre pour être affichée en mode overlay
        (toujours au premier plan, sans bordures, déplaçable)
        """
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.show()
    
    # === Drag et Redimensionnement ===
    
    def _get_edge_at_pos(self, pos: QPoint) -> Optional[str]:
        """Détermine si la souris est sur un bord de redimensionnement"""
        rect = self.rect()
        margin = self._edge_margin
        
        on_right = pos.x() >= rect.width() - margin
        on_bottom = pos.y() >= rect.height() - margin
        
        if on_right and on_bottom:
            return 'corner'
        elif on_right:
            return 'right'
        elif on_bottom:
            return 'bottom'
        return None
    
    def mousePressEvent(self, event: QMouseEvent):
        """Début du drag ou redimensionnement"""
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            edge = self._get_edge_at_pos(pos)
            
            if edge:
                # Mode redimensionnement
                self._resize_edge = edge
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_size = self.size()
                self._drag_position = None
            else:
                # Mode déplacement
                self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self._resize_edge = None
            
            event.accept()
    
    def mouseMoveEvent(self, event: QMouseEvent):
        """Déplacement ou redimensionnement"""
        pos = event.position().toPoint()
        
        # Si pas de bouton pressé, juste changer le curseur
        if event.buttons() == Qt.MouseButton.NoButton:
            edge = self._get_edge_at_pos(pos)
            if edge == 'corner':
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif edge == 'right':
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif edge == 'bottom':
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        
        # Mode redimensionnement
        if event.buttons() == Qt.MouseButton.LeftButton and self._resize_edge:
            global_pos = event.globalPosition().toPoint()
            delta = global_pos - self._resize_start_pos
            
            new_width = self._resize_start_size.width()
            new_height = self._resize_start_size.height()
            
            if self._resize_edge in ('right', 'corner'):
                new_width = max(self.minimumWidth(), self._resize_start_size.width() + delta.x())
            
            if self._resize_edge in ('bottom', 'corner'):
                new_height = max(self.minimumHeight(), self._resize_start_size.height() + delta.y())
            
            self.resize(new_width, new_height)
            event.accept()
            return
        
        # Mode déplacement
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_position is not None:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
    
    def mouseReleaseEvent(self, event: QMouseEvent):
        """Fin du drag ou redimensionnement"""
        self._drag_position = None
        self._resize_edge = None
        self._resize_start_pos = None
        self._resize_start_size = None
        event.accept()

    def closeEvent(self, event):
        """Nettoie MITM, arrete le worker carte/combat et la rotation leader."""
        self._thumb_timer.stop()
        self._stop_mitm_proxy()
        if self._map_detector.is_running:
            self._map_detector.stop()
        self._combat_leader_manager.disable()
        super().closeEvent(event)

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        self._sync_list_row_sizes()

    def _sync_column_header(self, list_vp_width: int, row_h: int, thumb_side: int) -> None:
        """Aligne l'en-tete des colonnes sur les largeurs des lignes."""
        self._hdr_order.setFixedWidth(COMPACT_COL_ORDER_W)
        self._hdr_cls.setFixedWidth(COMPACT_COL_CLASS_W)
        show_t = self._show_thumbnails and thumb_side > 0
        self._lbl_thumb_header.setVisible(show_t)
        self._lbl_thumb_header.setFixedWidth(thumb_side if show_t else 0)
        self._hdr_status.setFixedWidth(COMPACT_COL_STATUS_W)
        self._hdr_soul.setFixedWidth(COMPACT_COL_SOUL_W)
        self._hdr_init.setFixedWidth(COMPACT_COL_INIT_SPIN_W)

    def _sync_list_row_sizes(self) -> None:
        """Repartit la hauteur de la liste entre les lignes (jusqu'a 9 comptes)."""
        n = self._list.count()
        vp = self._list.viewport()
        if n == 0:
            return
        vh = vp.height()
        if vh < 24:
            return
        row_h = min(COMPACT_LIST_ROW_MAX, max(COMPACT_LIST_ROW_MIN, vh // n))
        thumb_side = _compute_compact_thumb_side(vp.width(), row_h, self._show_thumbnails)
        w_hint = max(200, vp.width() - 4)
        for i in range(n):
            li = self._list.item(i)
            hwnd = li.data(Qt.ItemDataRole.UserRole)
            widget = self._window_items.get(hwnd) if hwnd else None
            if widget:
                widget.apply_row_layout(row_h, thumb_side)
            li.setSizeHint(QSize(w_hint, row_h))
        self._sync_column_header(vp.width(), row_h, thumb_side)
        if self._show_thumbnails and n > 0:
            QTimer.singleShot(0, self._refresh_thumbnails)

    def _read_show_thumbnails(self) -> bool:
        if self._profile_manager and self._profile_manager.current_profile:
            return self._profile_manager.current_profile.sync_config.show_window_thumbnails
        return True

    def _apply_thumbnail_preference(self) -> None:
        self._show_thumbnails = self._read_show_thumbnails()
        if hasattr(self, "_lbl_thumb_header"):
            self._lbl_thumb_header.setVisible(self._show_thumbnails)
        if not self._show_thumbnails:
            self._thumb_timer.stop()
            for w in self._window_items.values():
                w.set_thumbnail(None)

    def _refresh_thumbnails(self) -> None:
        """Met a jour les miniatures fenetre (PrintWindow)."""
        if not self._show_thumbnails:
            return
        dpr = float(self.devicePixelRatioF())
        if dpr <= 0.0:
            dpr = 1.0
        for hwnd, w in self._window_items.items():
            side = max(24, getattr(w, "_thumb_side", 32))
            pm = hwnd_to_thumbnail_pixmap(hwnd, side, dpr)
            w.set_thumbnail(pm)

