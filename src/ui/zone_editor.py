"""
Éditeur visuel de zones de clic avec capture d'écran
"""

import ctypes
from ctypes import wintypes
from typing import Optional, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QWidget, QPushButton,
    QLabel, QListWidget, QListWidgetItem, QGroupBox, QFormLayout,
    QLineEdit, QSpinBox, QComboBox, QCheckBox, QColorDialog,
    QFrame, QMessageBox, QSplitter
)
from PyQt6.QtCore import Qt, QRect, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QMouseEvent, QPixmap, QImage

from ..models.zone import Zone, ZoneType
from .styles import StyleManager

if TYPE_CHECKING:
    from ..core.zone_manager import ZoneManager
    from ..core.window_manager import WindowManager

# Pour la capture d'écran
try:
    from PIL import Image, ImageGrab
    import win32gui
    import win32ui
    import win32con
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

user32 = ctypes.windll.user32


def capture_window(hwnd: int) -> Optional[QPixmap]:
    """
    Capture la zone CLIENT d'une fenetre Windows via PrintWindow (fonctionne
    meme si la fenetre est en arriere-plan) et retourne un QPixmap.
    Les coordonnees sont en espace client (0,0 = coin superieur gauche du contenu).
    """
    if not PIL_AVAILABLE:
        return None

    try:
        if not win32gui.IsWindow(hwnd):
            print(f"[ZoneEditor] hwnd {hwnd} invalide")
            return None

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        win_w = right - left
        win_h = bottom - top
        if win_w <= 0 or win_h <= 0:
            return None

        # Capture la fenetre complete via PrintWindow
        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()

        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, win_w, win_h)
        save_dc.SelectObject(bitmap)

        result = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        if result == 0:
            ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 0)

        bmpinfo = bitmap.GetInfo()
        bmpstr = bitmap.GetBitmapBits(True)

        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)

        import numpy as np
        img = np.frombuffer(bmpstr, dtype=np.uint8)
        img = img.reshape((bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4))

        # Decoupage vers la zone client uniquement
        client_rect = wintypes.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(client_rect))
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))

        offset_x = pt.x - left
        offset_y = pt.y - top
        cw = client_rect.right
        ch = client_rect.bottom

        if offset_x < 0 or offset_y < 0:
            offset_x, offset_y = 0, 0
        end_y = min(offset_y + ch, win_h)
        end_x = min(offset_x + cw, win_w)
        client_img = np.ascontiguousarray(img[offset_y:end_y, offset_x:end_x])

        h, w = client_img.shape[:2]
        if h <= 0 or w <= 0:
            return None

        # Bitmap Windows = BGRA ; QImage Format_ARGB32 = 0xAARRGGBB = BGRA en little-endian
        qimage = QImage(client_img.data, w, h, w * 4, QImage.Format.Format_ARGB32)
        pixmap = QPixmap.fromImage(qimage.copy())

        print(f"[ZoneEditor] Capture client area via PrintWindow: {w}x{h}")
        return pixmap

    except Exception as e:
        print(f"Erreur capture: {e}")
        import traceback
        traceback.print_exc()
        return None


class ZonePreview(QFrame):
    """
    Widget de prévisualisation des zones
    Permet de dessiner et visualiser les zones sur un fond (capture d'écran ou grille)
    """
    
    zone_drawn = pyqtSignal(int, int, int, int)  # x, y, width, height
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 300)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {StyleManager.COLORS['bg_darkest']};
                border: 2px solid {StyleManager.COLORS['border']};
                border-radius: 8px;
            }}
        """)
        
        self._zones: list[Zone] = []
        self._selected_zone: Optional[Zone] = None
        self._background: Optional[QPixmap] = None
        self._bg_width: int = 800  # Résolution de référence
        self._bg_height: int = 600
        
        # Pour le dessin
        self._drawing = False
        self._draw_start = None
        self._draw_current = None
    
    def set_zones(self, zones: list[Zone]) -> None:
        """Définit les zones à afficher"""
        self._zones = zones
        self.update()
    
    def set_selected(self, zone: Optional[Zone]) -> None:
        """Définit la zone sélectionnée"""
        self._selected_zone = zone
        self.update()
    
    def set_background(self, pixmap: QPixmap) -> None:
        """Définit l'image de fond (capture d'écran)"""
        self._background = pixmap
        if pixmap:
            self._bg_width = pixmap.width()
            self._bg_height = pixmap.height()
        self.update()
    
    def clear_background(self) -> None:
        """Supprime l'image de fond"""
        self._background = None
        self._bg_width = 800
        self._bg_height = 600
        self.update()
    
    def get_scale_factors(self) -> tuple[float, float]:
        """Retourne les facteurs d'échelle (preview -> réel)"""
        scale_x = self._bg_width / self.width() if self.width() > 0 else 1
        scale_y = self._bg_height / self.height() if self.height() > 0 else 1
        return scale_x, scale_y
    
    def paintEvent(self, event) -> None:
        """Dessine les zones"""
        super().paintEvent(event)
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Dessine le fond
        if self._background:
            # Redimensionne pour tenir dans le widget
            scaled = self._background.scaled(
                self.width(), self.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            # Centre l'image
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
        else:
            # Dessine une grille si pas de capture
            pen = QPen(QColor(StyleManager.COLORS['border']))
            pen.setStyle(Qt.PenStyle.DotLine)
            painter.setPen(pen)
            
            for x in range(0, self.width(), 50):
                painter.drawLine(x, 0, x, self.height())
            for y in range(0, self.height(), 50):
                painter.drawLine(0, y, self.width(), y)
        
        # Calcule les facteurs d'échelle
        scale_x = self.width() / self._bg_width
        scale_y = self.height() / self._bg_height
        
        # Dessine les zones existantes
        for zone in self._zones:
            if not zone.enabled:
                continue
            
            x = int(zone.x * scale_x)
            y = int(zone.y * scale_y)
            w = int(zone.width * scale_x)
            h = int(zone.height * scale_y)
            
            # Couleur selon le type
            color = QColor(zone.color)
            
            # Zone sélectionnée = plus opaque
            if zone == self._selected_zone:
                color.setAlpha(150)
                pen = QPen(QColor(StyleManager.COLORS['accent_primary']))
                pen.setWidth(3)
            else:
                color.setAlpha(80)
                pen = QPen(color)
                pen.setWidth(2)
            
            painter.setPen(pen)
            painter.setBrush(QBrush(color))
            painter.drawRect(x, y, w, h)
            
            # Nom de la zone
            painter.setPen(QColor("#ffffff"))
            painter.drawText(x + 4, y + 16, zone.name)
        
        # Zone en cours de dessin
        if self._drawing and self._draw_start and self._draw_current:
            pen = QPen(QColor(StyleManager.COLORS['accent_primary']))
            pen.setWidth(2)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            
            brush = QBrush(QColor(StyleManager.COLORS['accent_primary']))
            brush.setStyle(Qt.BrushStyle.Dense6Pattern)
            painter.setBrush(brush)
            
            rect = self._get_draw_rect()
            painter.drawRect(rect)
        
        painter.end()
    
    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Démarre le dessin d'une zone"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drawing = True
            self._draw_start = event.position().toPoint()
            self._draw_current = self._draw_start
    
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Continue le dessin"""
        if self._drawing:
            self._draw_current = event.position().toPoint()
            self.update()
    
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Termine le dessin"""
        if event.button() == Qt.MouseButton.LeftButton and self._drawing:
            self._drawing = False
            
            if self._draw_start and self._draw_current:
                rect = self._get_draw_rect()
                
                # Convertit en coordonnées réelles
                scale_x, scale_y = self.get_scale_factors()
                
                x = int(rect.x() * scale_x)
                y = int(rect.y() * scale_y)
                w = int(rect.width() * scale_x)
                h = int(rect.height() * scale_y)
                
                if w > 10 and h > 10:  # Ignore les zones trop petites
                    self.zone_drawn.emit(x, y, w, h)
            
            self._draw_start = None
            self._draw_current = None
            self.update()
    
    def _get_draw_rect(self) -> QRect:
        """Calcule le rectangle de dessin"""
        if not self._draw_start or not self._draw_current:
            return QRect()
        
        x1, y1 = self._draw_start.x(), self._draw_start.y()
        x2, y2 = self._draw_current.x(), self._draw_current.y()
        
        return QRect(
            min(x1, x2), min(y1, y2),
            abs(x2 - x1), abs(y2 - y1)
        )


class ZoneEditorDialog(QDialog):
    """
    Dialogue d'edition des zones de clic avec capture d'ecran
    """

    def __init__(self, zone_manager: 'ZoneManager', parent=None,
                 window_manager: 'WindowManager' = None,
                 profile_manager=None):
        super().__init__(parent)
        self._zone_manager = zone_manager
        self._window_manager = window_manager
        self._profile_manager = profile_manager
        self._selected_zone: Optional[Zone] = None

        self._setup_ui()
        self._load_zones()
    
    def _setup_ui(self) -> None:
        """Configure l'UI"""
        self.setWindowTitle("Éditeur de zones")
        self.setMinimumSize(900, 650)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # Barre d'outils en haut
        toolbar = QHBoxLayout()
        
        # Bouton capture d'écran
        self._capture_btn = QPushButton("📸 Capturer l'écran du Leader")
        self._capture_btn.setProperty("class", "primary")
        self._capture_btn.setMinimumHeight(40)
        self._capture_btn.clicked.connect(self._capture_leader)
        toolbar.addWidget(self._capture_btn)
        
        # Bouton effacer capture
        clear_btn = QPushButton("🗑 Effacer la capture")
        clear_btn.clicked.connect(self._clear_capture)
        toolbar.addWidget(clear_btn)
        
        toolbar.addStretch()
        
        # Info
        info = QLabel("Dessinez les zones sur la capture ou utilisez le formulaire")
        info.setStyleSheet(f"color: {StyleManager.COLORS['text_secondary']};")
        toolbar.addWidget(info)
        
        layout.addLayout(toolbar)
        
        # Splitter principal
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Panneau gauche - Liste et prévisualisation
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # Liste des zones
        list_label = QLabel("Zones définies:")
        list_label.setStyleSheet("font-weight: bold;")
        left_layout.addWidget(list_label)
        
        self._zone_list = QListWidget()
        self._zone_list.setMaximumHeight(120)
        self._zone_list.currentRowChanged.connect(self._on_zone_selected)
        left_layout.addWidget(self._zone_list)
        
        # Boutons liste
        list_buttons = QHBoxLayout()
        
        add_btn = QPushButton("+ Ajouter")
        add_btn.clicked.connect(self._add_zone)
        list_buttons.addWidget(add_btn)
        
        remove_btn = QPushButton("- Supprimer")
        remove_btn.clicked.connect(self._remove_zone)
        list_buttons.addWidget(remove_btn)
        
        list_buttons.addStretch()
        left_layout.addLayout(list_buttons)
        
        # Preview avec capture
        preview_label = QLabel("Aperçu (cliquez et glissez pour créer une zone):")
        preview_label.setStyleSheet("font-weight: bold; margin-top: 8px;")
        left_layout.addWidget(preview_label)
        
        self._preview = ZonePreview()
        self._preview.zone_drawn.connect(self._on_zone_drawn)
        left_layout.addWidget(self._preview, 1)
        
        splitter.addWidget(left_panel)
        
        # Panneau droit - Éditeur de zone
        right_panel = self._create_zone_editor()
        splitter.addWidget(right_panel)
        
        splitter.setSizes([600, 300])
        layout.addWidget(splitter, 1)
        
        # Boutons
        buttons_layout = QHBoxLayout()

        save_btn = QPushButton("Sauvegarder les zones")
        save_btn.setProperty("class", "primary")
        save_btn.clicked.connect(self._save_zones_to_profile)
        buttons_layout.addWidget(save_btn)

        buttons_layout.addStretch()

        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(self.accept)
        buttons_layout.addWidget(close_btn)

        layout.addLayout(buttons_layout)
    
    def _create_zone_editor(self) -> QWidget:
        """Crée le panneau d'édition de zone"""
        panel = QGroupBox("Propriétés de la zone")
        layout = QFormLayout(panel)
        layout.setSpacing(12)
        
        # Nom
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Nom de la zone")
        self._name_edit.textChanged.connect(self._on_zone_edited)
        layout.addRow("Nom:", self._name_edit)
        
        # Type
        self._type_combo = QComboBox()
        self._type_combo.addItems([
            "Exclue (ignore les clics)",
            "Autorisée (accepte les clics)",
            "Combat - Barre de sorts",
            "Combat - Fin de tour"
        ])
        self._type_combo.currentIndexChanged.connect(self._on_zone_edited)
        layout.addRow("Type:", self._type_combo)
        
        # Position
        pos_layout = QHBoxLayout()
        
        self._x_spin = QSpinBox()
        self._x_spin.setRange(0, 4000)
        self._x_spin.valueChanged.connect(self._on_zone_edited)
        pos_layout.addWidget(QLabel("X:"))
        pos_layout.addWidget(self._x_spin)
        
        self._y_spin = QSpinBox()
        self._y_spin.setRange(0, 4000)
        self._y_spin.valueChanged.connect(self._on_zone_edited)
        pos_layout.addWidget(QLabel("Y:"))
        pos_layout.addWidget(self._y_spin)
        
        layout.addRow("Position:", pos_layout)
        
        # Taille
        size_layout = QHBoxLayout()
        
        self._w_spin = QSpinBox()
        self._w_spin.setRange(10, 4000)
        self._w_spin.valueChanged.connect(self._on_zone_edited)
        size_layout.addWidget(QLabel("L:"))
        size_layout.addWidget(self._w_spin)
        
        self._h_spin = QSpinBox()
        self._h_spin.setRange(10, 4000)
        self._h_spin.valueChanged.connect(self._on_zone_edited)
        size_layout.addWidget(QLabel("H:"))
        size_layout.addWidget(self._h_spin)
        
        layout.addRow("Taille:", size_layout)
        
        # Couleur
        color_layout = QHBoxLayout()
        self._color_btn = QPushButton()
        self._color_btn.setFixedSize(60, 30)
        self._color_btn.clicked.connect(self._pick_color)
        self._current_color = "#ff0000"
        self._update_color_button()
        color_layout.addWidget(self._color_btn)
        color_layout.addStretch()
        layout.addRow("Couleur:", color_layout)
        
        # Activée
        self._enabled_check = QCheckBox("Zone active")
        self._enabled_check.setChecked(True)
        self._enabled_check.stateChanged.connect(self._on_zone_edited)
        layout.addRow(self._enabled_check)
        
        # Info résolution
        self._resolution_label = QLabel("")
        self._resolution_label.setStyleSheet(f"color: {StyleManager.COLORS['text_muted']}; font-size: 11px;")
        layout.addRow(self._resolution_label)
        
        return panel
    
    def set_window_manager(self, wm: 'WindowManager') -> None:
        """Définit le window manager pour la capture"""
        self._window_manager = wm
    
    def _capture_leader(self) -> None:
        """Capture l'ecran de la fenetre leader via PrintWindow (arriere-plan)"""
        if not self._window_manager:
            QMessageBox.warning(
                self, "Erreur",
                "Impossible de capturer : gestionnaire de fenetres non disponible."
            )
            return

        leader = self._window_manager.leader
        if not leader:
            QMessageBox.warning(
                self, "Pas de leader",
                "Aucune fenetre leader definie.\n"
                "Scannez les fenetres et definissez un leader d'abord."
            )
            return

        if not PIL_AVAILABLE:
            QMessageBox.warning(
                self, "Pillow manquant",
                "La bibliotheque Pillow n'est pas installee.\n"
                "Installez-la avec: pip install Pillow"
            )
            return

        pixmap = capture_window(leader.hwnd)

        if pixmap:
            self._preview.set_background(pixmap)
            self._resolution_label.setText(
                f"Resolution capturee: {pixmap.width()} x {pixmap.height()}"
            )
        else:
            QMessageBox.warning(
                self, "Echec",
                "Impossible de capturer la fenetre.\n"
                "Verifiez que la fenetre Dofus est ouverte."
            )
    
    def _clear_capture(self) -> None:
        """Efface la capture"""
        self._preview.clear_background()
        self._resolution_label.setText("")
    
    def _load_zones(self) -> None:
        """Charge les zones depuis le manager"""
        self._zone_list.clear()
        
        for zone in self._zone_manager.zones:
            item = QListWidgetItem(f"{zone.name} ({zone.zone_type.name})")
            item.setData(Qt.ItemDataRole.UserRole, zone)
            self._zone_list.addItem(item)
        
        self._preview.set_zones(self._zone_manager.zones)
    
    def _on_zone_selected(self, row: int) -> None:
        """Callback quand une zone est sélectionnée"""
        if row < 0:
            self._selected_zone = None
            self._clear_editor()
            return
        
        item = self._zone_list.item(row)
        if item:
            zone = item.data(Qt.ItemDataRole.UserRole)
            self._selected_zone = zone
            self._load_zone_to_editor(zone)
            self._preview.set_selected(zone)
    
    def _load_zone_to_editor(self, zone: Zone) -> None:
        """Charge une zone dans l'éditeur"""
        # Bloque les signaux pendant le chargement
        widgets = [self._name_edit, self._type_combo, self._x_spin, 
                   self._y_spin, self._w_spin, self._h_spin, self._enabled_check]
        for w in widgets:
            w.blockSignals(True)
        
        self._name_edit.setText(zone.name)
        
        type_index = {
            ZoneType.EXCLUDED: 0,
            ZoneType.ALLOWED: 1,
            ZoneType.COMBAT_SPELLS: 2,
            ZoneType.COMBAT_END_TURN: 3
        }
        self._type_combo.setCurrentIndex(type_index.get(zone.zone_type, 0))
        
        self._x_spin.setValue(zone.x)
        self._y_spin.setValue(zone.y)
        self._w_spin.setValue(zone.width)
        self._h_spin.setValue(zone.height)
        
        self._current_color = zone.color
        self._update_color_button()
        
        self._enabled_check.setChecked(zone.enabled)
        
        for w in widgets:
            w.blockSignals(False)
    
    def _clear_editor(self) -> None:
        """Vide l'éditeur"""
        self._name_edit.clear()
        self._type_combo.setCurrentIndex(0)
        self._x_spin.setValue(0)
        self._y_spin.setValue(0)
        self._w_spin.setValue(100)
        self._h_spin.setValue(100)
        self._enabled_check.setChecked(True)
    
    def _on_zone_edited(self) -> None:
        """Callback quand la zone est modifiée"""
        if not self._selected_zone:
            return
        
        # Met à jour la zone
        self._selected_zone.name = self._name_edit.text()
        
        type_mapping = {
            0: ZoneType.EXCLUDED,
            1: ZoneType.ALLOWED,
            2: ZoneType.COMBAT_SPELLS,
            3: ZoneType.COMBAT_END_TURN
        }
        self._selected_zone.zone_type = type_mapping.get(
            self._type_combo.currentIndex(), ZoneType.EXCLUDED
        )
        
        self._selected_zone.x = self._x_spin.value()
        self._selected_zone.y = self._y_spin.value()
        self._selected_zone.width = self._w_spin.value()
        self._selected_zone.height = self._h_spin.value()
        self._selected_zone.color = self._current_color
        self._selected_zone.enabled = self._enabled_check.isChecked()
        
        # Met à jour la liste et le preview
        row = self._zone_list.currentRow()
        if row >= 0:
            item = self._zone_list.item(row)
            item.setText(f"{self._selected_zone.name} ({self._selected_zone.zone_type.name})")
        
        self._preview.set_zones(self._zone_manager.zones)
        self._preview.update()
        
        # Sauvegarde dans le manager
        self._zone_manager.set_zones(self._zone_manager.zones)
    
    def _add_zone(self) -> None:
        """Ajoute une nouvelle zone"""
        zone = Zone(
            name=f"Zone {len(self._zone_manager.zones) + 1}",
            x=100, y=100,
            width=200, height=150,
            zone_type=ZoneType.EXCLUDED
        )
        
        self._zone_manager.add_zone(zone)
        self._load_zones()
        
        # Sélectionne la nouvelle zone
        self._zone_list.setCurrentRow(self._zone_list.count() - 1)
    
    def _remove_zone(self) -> None:
        """Supprime la zone sélectionnée"""
        if not self._selected_zone:
            return
        
        reply = QMessageBox.question(
            self, "Supprimer",
            f"Supprimer la zone '{self._selected_zone.name}' ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self._zone_manager.remove_zone(self._selected_zone.name)
            self._selected_zone = None
            self._load_zones()
            self._clear_editor()
    
    def _on_zone_drawn(self, x: int, y: int, w: int, h: int) -> None:
        """Callback quand une zone est dessinée sur le preview"""
        # Crée une nouvelle zone avec ces coordonnées
        zone = Zone(
            name=f"Zone {len(self._zone_manager.zones) + 1}",
            x=x, y=y,
            width=w, height=h,
            zone_type=ZoneType.EXCLUDED
        )
        
        self._zone_manager.add_zone(zone)
        self._load_zones()
        
        # Sélectionne la nouvelle zone
        self._zone_list.setCurrentRow(self._zone_list.count() - 1)
    
    def _pick_color(self) -> None:
        """Ouvre le sélecteur de couleur"""
        color = QColorDialog.getColor(
            QColor(self._current_color),
            self,
            "Choisir une couleur"
        )
        
        if color.isValid():
            self._current_color = color.name()
            self._update_color_button()
            self._on_zone_edited()
    
    def _update_color_button(self) -> None:
        """Met à jour l'apparence du bouton de couleur"""
        self._color_btn.setStyleSheet(
            f"background-color: {self._current_color}; "
            f"border: 2px solid {StyleManager.COLORS['border']}; "
            f"border-radius: 4px;"
        )

    def _save_zones_to_profile(self) -> None:
        """Sauvegarde les zones dans le profil courant"""
        if not self._profile_manager:
            QMessageBox.warning(
                self, "Erreur",
                "Aucun gestionnaire de profils disponible.\n"
                "Les zones sont appliquees en memoire mais ne seront pas persistees."
            )
            return

        profile = self._profile_manager.current_profile
        if not profile:
            QMessageBox.warning(self, "Erreur", "Aucun profil selectionne.")
            return

        profile.zones = list(self._zone_manager.zones)
        self._profile_manager.save_profile(profile)
        QMessageBox.information(
            self, "Sauvegarde",
            f"Zones sauvegardees dans le profil '{profile.name}' "
            f"({len(profile.zones)} zones)."
        )
