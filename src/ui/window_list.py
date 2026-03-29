"""
Widget de liste des fenêtres avec drag & drop
"""

from typing import Optional, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QFrame, QMenu, QComboBox, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QMimeData
from PyQt6.QtGui import QDrag, QColor

from ..models.window_info import WindowInfo, WindowStatus, WindowGroup
from .styles import StyleManager

if TYPE_CHECKING:
    from ..core.window_manager import WindowManager


class WindowItemWidget(QFrame):
    """Widget personnalisé pour un item de fenêtre dans la liste"""
    
    status_changed = pyqtSignal(int, str)  # hwnd, new_status
    group_changed = pyqtSignal(int, str)   # hwnd, new_group
    initiative_changed = pyqtSignal(int, int)  # hwnd, new_initiative
    
    def __init__(self, window: WindowInfo, total_windows: int = 1, parent=None):
        super().__init__(parent)
        self.window = window
        self._total_windows = total_windows
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Configure l'UI du widget"""
        self.setObjectName("windowItem")
        self.setStyleSheet("""
            QFrame#windowItem {
                background-color: #2d2d3d;
                border-radius: 8px;
                padding: 8px;
            }
            QFrame#windowItem:hover {
                background-color: #3d3d4d;
            }
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)
        
        # Numéro d'ordre
        self._order_label = QLabel(f"#{self.window.order + 1}")
        self._order_label.setFixedWidth(30)
        self._order_label.setStyleSheet("color: #6e6e7e; font-weight: bold;")
        layout.addWidget(self._order_label)
        
        # Indicateur de statut (couleur)
        self._status_indicator = QFrame()
        self._status_indicator.setFixedSize(8, 40)
        self._status_indicator.setStyleSheet("border-radius: 4px;")
        self._update_status_indicator()
        layout.addWidget(self._status_indicator)
        
        # Infos de la fenêtre
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        # Ligne 1: Nom + Coordonnées carte + Statut
        name_layout = QHBoxLayout()
        name_layout.setSpacing(8)
        
        self._title_label = QLabel(self.window.display_name)
        self._title_label.setStyleSheet("font-weight: 600; font-size: 14px;")
        name_layout.addWidget(self._title_label)
        
        self._map_label = QLabel(self.window.map_coords_str)
        self._map_label.setStyleSheet("color: #22c55e; font-size: 13px; font-weight: 500;")
        name_layout.addWidget(self._map_label)
        
        self._status_label = QLabel(self.window.game_status_str)
        self._status_label.setStyleSheet("color: #f59e0b; font-size: 12px; font-weight: 500;")
        name_layout.addWidget(self._status_label)
        
        name_layout.addStretch()
        
        info_layout.addLayout(name_layout)
        
        size_text = f"{self.window.width}x{self.window.height}"
        self._size_label = QLabel(size_text)
        self._size_label.setStyleSheet("color: #6e6e7e; font-size: 12px;")
        info_layout.addWidget(self._size_label)
        
        layout.addLayout(info_layout, 1)
        
        # Sélecteur d'initiative
        initiative_layout = QVBoxLayout()
        initiative_layout.setSpacing(0)
        
        initiative_label = QLabel("Initiative")
        initiative_label.setStyleSheet("color: #6e6e7e; font-size: 10px;")
        initiative_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        initiative_layout.addWidget(initiative_label)
        
        self._initiative_combo = QComboBox()
        self._update_initiative_options()
        self._initiative_combo.setCurrentIndex(self.window.initiative)
        self._initiative_combo.currentIndexChanged.connect(self._on_initiative_changed)
        self._initiative_combo.setFixedWidth(60)
        self._initiative_combo.setToolTip("Ordre d'initiative en combat")
        initiative_layout.addWidget(self._initiative_combo)
        
        layout.addLayout(initiative_layout)
        
        # Sélecteur de groupe
        self._group_combo = QComboBox()
        self._group_combo.addItems(["Aucun", "Groupe A", "Groupe B", "Groupe C"])
        self._group_combo.setCurrentIndex(self._group_to_index(self.window.group))
        self._group_combo.currentIndexChanged.connect(self._on_group_changed)
        self._group_combo.setFixedWidth(100)
        layout.addWidget(self._group_combo)
        
        # Boutons de statut
        status_layout = QHBoxLayout()
        status_layout.setSpacing(4)
        
        self._leader_btn = QPushButton("👑")
        self._leader_btn.setToolTip("Définir comme Leader")
        self._leader_btn.setFixedSize(32, 32)
        self._leader_btn.setCheckable(True)
        self._leader_btn.setChecked(self.window.is_leader())
        self._leader_btn.clicked.connect(self._on_leader_clicked)
        status_layout.addWidget(self._leader_btn)
        
        self._exclude_btn = QPushButton("🚫")
        self._exclude_btn.setToolTip("Exclure de la synchronisation")
        self._exclude_btn.setFixedSize(32, 32)
        self._exclude_btn.setCheckable(True)
        self._exclude_btn.setChecked(self.window.is_excluded())
        self._exclude_btn.clicked.connect(self._on_exclude_clicked)
        status_layout.addWidget(self._exclude_btn)
        
        layout.addLayout(status_layout)
        
        # Boutons monter/descendre
        move_layout = QVBoxLayout()
        move_layout.setSpacing(2)
        
        self._up_btn = QPushButton("▲")
        self._up_btn.setFixedSize(24, 20)
        self._up_btn.setToolTip("Monter")
        move_layout.addWidget(self._up_btn)
        
        self._down_btn = QPushButton("▼")
        self._down_btn.setFixedSize(24, 20)
        self._down_btn.setToolTip("Descendre")
        move_layout.addWidget(self._down_btn)
        
        layout.addLayout(move_layout)
    
    def _update_status_indicator(self) -> None:
        """Met à jour la couleur de l'indicateur de statut"""
        colors = {
            WindowStatus.LEADER: StyleManager.COLORS['accent_primary'],
            WindowStatus.FOLLOWER: StyleManager.COLORS['accent_secondary'],
            WindowStatus.EXCLUDED: StyleManager.COLORS['text_muted']
        }
        color = colors.get(self.window.status, '#6e6e7e')
        self._status_indicator.setStyleSheet(
            f"background-color: {color}; border-radius: 4px;"
        )
    
    def _group_to_index(self, group: WindowGroup) -> int:
        """Convertit un groupe en index de combo"""
        mapping = {
            WindowGroup.NONE: 0,
            WindowGroup.GROUP_A: 1,
            WindowGroup.GROUP_B: 2,
            WindowGroup.GROUP_C: 3
        }
        return mapping.get(group, 0)
    
    def _index_to_group(self, index: int) -> WindowGroup:
        """Convertit un index de combo en groupe"""
        mapping = {
            0: WindowGroup.NONE,
            1: WindowGroup.GROUP_A,
            2: WindowGroup.GROUP_B,
            3: WindowGroup.GROUP_C
        }
        return mapping.get(index, WindowGroup.NONE)
    
    def _on_leader_clicked(self) -> None:
        """Callback quand le bouton leader est cliqué"""
        if self._leader_btn.isChecked():
            self.status_changed.emit(self.window.hwnd, 'leader')
    
    def _on_exclude_clicked(self) -> None:
        """Callback quand le bouton exclure est cliqué"""
        if self._exclude_btn.isChecked():
            self.status_changed.emit(self.window.hwnd, 'excluded')
        else:
            self.status_changed.emit(self.window.hwnd, 'follower')
    
    def _on_group_changed(self, index: int) -> None:
        """Callback quand le groupe change"""
        group = self._index_to_group(index)
        self.group_changed.emit(self.window.hwnd, group.name)
    
    def _update_initiative_options(self) -> None:
        """Met à jour les options d'initiative selon le nombre de fenêtres"""
        self._initiative_combo.blockSignals(True)
        self._initiative_combo.clear()
        self._initiative_combo.addItem("-")  # 0 = non défini
        for i in range(1, self._total_windows + 1):
            self._initiative_combo.addItem(str(i))
        self._initiative_combo.blockSignals(False)
    
    def _on_initiative_changed(self, index: int) -> None:
        """Callback quand l'initiative change"""
        self.initiative_changed.emit(self.window.hwnd, index)
    
    def set_total_windows(self, total: int) -> None:
        """Met à jour le nombre total de fenêtres pour les options d'initiative"""
        if self._total_windows == total:
            return  # Pas de changement
        
        self._total_windows = total
        self._initiative_combo.blockSignals(True)
        current_initiative = self._initiative_combo.currentIndex()
        self._update_initiative_options()
        # Restaure l'initiative si toujours valide
        if current_initiative <= self._total_windows:
            self._initiative_combo.setCurrentIndex(current_initiative)
        else:
            self._initiative_combo.setCurrentIndex(0)
        self._initiative_combo.blockSignals(False)
    
    def update_display(self, window: WindowInfo, total_windows: int = None) -> None:
        """Met à jour l'affichage avec les nouvelles données"""
        self.window = window
        self._order_label.setText(f"#{window.order + 1}")
        self._title_label.setText(window.display_name)
        self._size_label.setText(f"{window.width}x{window.height}")
        self._map_label.setText(window.map_coords_str)
        self._status_label.setText(window.game_status_str)
        self._leader_btn.setChecked(window.is_leader())
        self._exclude_btn.setChecked(window.is_excluded())
        self._group_combo.setCurrentIndex(self._group_to_index(window.group))
        self._update_status_indicator()
        
        # Met à jour l'initiative
        if total_windows is not None:
            self.set_total_windows(total_windows)
        self._initiative_combo.blockSignals(True)
        self._initiative_combo.setCurrentIndex(window.initiative)
        self._initiative_combo.blockSignals(False)
    
    def update_map_coords(self, coords_str: str) -> None:
        """Met à jour uniquement les coordonnées de carte"""
        self._map_label.setText(coords_str)
    
    def update_game_status(self, status_str: str) -> None:
        """Met à jour uniquement le statut de combat"""
        self._status_label.setText(status_str)
        # Change la couleur selon le statut
        if "Combat" in status_str:
            self._status_label.setStyleSheet("color: #ef4444; font-size: 12px; font-weight: 500;")
        else:
            self._status_label.setStyleSheet("color: #22c55e; font-size: 12px; font-weight: 500;")


class WindowListWidget(QWidget):
    """
    Widget de liste des fenêtres avec support drag & drop
    """
    
    order_changed = pyqtSignal(list)  # Liste des hwnds dans le nouvel ordre
    
    def __init__(self, window_manager: 'WindowManager', parent=None):
        super().__init__(parent)
        self._window_manager = window_manager
        self._item_widgets: dict[int, WindowItemWidget] = {}
        self._setup_ui()
        self._setup_connections()
    
    def _setup_ui(self) -> None:
        """Configure l'UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        # Liste
        self._list = QListWidget()
        self._list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.setSpacing(4)
        self._list.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
            }
            QListWidget::item {
                background-color: transparent;
                border: none;
                padding: 2px;
            }
            QListWidget::item:selected {
                background-color: transparent;
            }
        """)
        
        # Connecte le drop pour détecter les réorganisations
        self._list.model().rowsMoved.connect(self._on_rows_moved)
        
        layout.addWidget(self._list)
        
        # Message si vide
        self._empty_label = QLabel(
            "Aucune fenêtre détectée.\n"
            "Cliquez sur 'Scanner' pour détecter les fenêtres Dofus Retro."
        )
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet("color: #6e6e7e; padding: 40px;")
        layout.addWidget(self._empty_label)
        
        self._update_empty_state()
    
    def _setup_connections(self) -> None:
        """Configure les connexions"""
        self._window_manager.windows_changed.connect(self.refresh)
    
    def refresh(self) -> None:
        """Rafraîchit la liste des fenêtres"""
        # Sauvegarde la sélection
        selected_hwnd = None
        current = self._list.currentItem()
        if current:
            widget = self._list.itemWidget(current)
            if isinstance(widget, WindowItemWidget):
                selected_hwnd = widget.window.hwnd
        
        # Vide la liste
        self._list.clear()
        self._item_widgets.clear()
        
        # Ajoute les fenêtres (le nombre total est passé dans _add_window_item)
        for window in self._window_manager.windows:
            self._add_window_item(window)
            
            # Restaure la sélection
            if window.hwnd == selected_hwnd:
                self._list.setCurrentRow(self._list.count() - 1)
        
        self._update_empty_state()
    
    def _add_window_item(self, window: WindowInfo) -> None:
        """Ajoute un item de fenêtre à la liste"""
        # Crée le widget avec le nombre total de fenêtres
        total = self._window_manager.window_count
        widget = WindowItemWidget(window, total_windows=total)
        widget.status_changed.connect(self._on_status_changed)
        widget.group_changed.connect(self._on_group_changed)
        widget.initiative_changed.connect(self._on_initiative_changed)
        widget._up_btn.clicked.connect(lambda: self._move_window(window, -1))
        widget._down_btn.clicked.connect(lambda: self._move_window(window, 1))
        
        # Crée l'item
        item = QListWidgetItem()
        item.setSizeHint(widget.sizeHint())
        item.setData(Qt.ItemDataRole.UserRole, window.hwnd)
        
        self._list.addItem(item)
        self._list.setItemWidget(item, widget)
        self._item_widgets[window.hwnd] = widget
    
    def _update_empty_state(self) -> None:
        """Met à jour l'affichage si la liste est vide"""
        is_empty = self._list.count() == 0
        self._list.setVisible(not is_empty)
        self._empty_label.setVisible(is_empty)
    
    def _on_status_changed(self, hwnd: int, status: str) -> None:
        """Callback quand le statut d'une fenêtre change"""
        window = self._window_manager.get_window(hwnd)
        if not window:
            return
        
        if status == 'leader':
            self._window_manager.set_leader(window)
        elif status == 'excluded':
            self._window_manager.exclude_window(window)
        elif status == 'follower':
            self._window_manager.include_window(window)
    
    def _on_group_changed(self, hwnd: int, group_name: str) -> None:
        """Callback quand le groupe d'une fenêtre change"""
        window = self._window_manager.get_window(hwnd)
        if window:
            group = WindowGroup[group_name]
            self._window_manager.set_window_group(window, group)
    
    def _on_initiative_changed(self, hwnd: int, initiative: int) -> None:
        """Callback quand l'initiative d'une fenêtre change"""
        window = self._window_manager.get_window(hwnd)
        if window:
            self._window_manager.set_window_initiative(window, initiative)
    
    def _move_window(self, window: WindowInfo, direction: int) -> None:
        """Déplace une fenêtre dans la liste"""
        self._window_manager.move_window(window, direction)
    
    def _on_rows_moved(self, parent, start, end, dest, row) -> None:
        """Callback quand les lignes sont réorganisées par drag & drop"""
        # Récupère le nouvel ordre
        new_order = []
        for i in range(self._list.count()):
            item = self._list.item(i)
            hwnd = item.data(Qt.ItemDataRole.UserRole)
            if hwnd:
                new_order.append(hwnd)
        
        # Applique le nouvel ordre
        if new_order:
            self._window_manager.reorder_windows(new_order)
            self.order_changed.emit(new_order)
    
    def get_selected_window(self) -> Optional[WindowInfo]:
        """Retourne la fenêtre sélectionnée"""
        current = self._list.currentItem()
        if current:
            hwnd = current.data(Qt.ItemDataRole.UserRole)
            return self._window_manager.get_window(hwnd)
        return None
    
    def update_map_coords(self, hwnd: int, coords_str: str) -> None:
        """Met à jour les coordonnées de carte d'une fenêtre"""
        if hwnd in self._item_widgets:
            self._item_widgets[hwnd].update_map_coords(coords_str)
    
    def update_game_status(self, hwnd: int, status_str: str) -> None:
        """Met à jour le statut de combat d'une fenêtre"""
        if hwnd in self._item_widgets:
            self._item_widgets[hwnd].update_game_status(status_str)

