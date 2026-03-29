"""
Gestionnaire de disposition des fenêtres
Permet d'organiser automatiquement les fenêtres Dofus
"""

import ctypes
from ctypes import wintypes
from enum import Enum, auto
from typing import TYPE_CHECKING
from PyQt6.QtCore import QObject, pyqtSignal

from ..models.window_info import WindowInfo
from ..utils.constants import SWP_NOZORDER, SWP_NOACTIVATE, HWND_TOP

if TYPE_CHECKING:
    from .window_manager import WindowManager

user32 = ctypes.windll.user32


class LayoutType(Enum):
    """Types de dispositions disponibles"""
    GRID = auto()
    HORIZONTAL = auto()
    VERTICAL = auto()
    CASCADE = auto()
    CENTER = auto()
    STACK = auto()  # Toutes superposées


class LayoutManager(QObject):
    """
    Gère la disposition automatique des fenêtres
    
    Signals:
        layout_applied: Émis quand un layout est appliqué (LayoutType)
        layout_error: Émis en cas d'erreur (message)
    """
    
    layout_applied = pyqtSignal(object)  # LayoutType
    layout_error = pyqtSignal(str)
    
    def __init__(self, window_manager: 'WindowManager', parent=None):
        super().__init__(parent)
        self._window_manager = window_manager
        
        # Marges et espacements
        self._margin = 10  # Marge écran
        self._spacing = 5  # Espacement entre fenêtres
        self._cascade_offset = 30  # Décalage cascade
    
    @property
    def margin(self) -> int:
        return self._margin
    
    @margin.setter
    def margin(self, value: int) -> None:
        self._margin = max(0, value)
    
    @property
    def spacing(self) -> int:
        return self._spacing
    
    @spacing.setter
    def spacing(self, value: int) -> None:
        self._spacing = max(0, value)
    
    def _get_screen_size(self) -> tuple[int, int]:
        """Récupère la taille de l'écran principal"""
        width = user32.GetSystemMetrics(0)  # SM_CXSCREEN
        height = user32.GetSystemMetrics(1)  # SM_CYSCREEN
        return (width, height)
    
    def _get_work_area(self) -> tuple[int, int, int, int]:
        """
        Récupère la zone de travail (sans barre des tâches)
        
        Returns:
            (x, y, width, height)
        """
        rect = wintypes.RECT()
        user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
        return (rect.left, rect.top, 
                rect.right - rect.left, 
                rect.bottom - rect.top)
    
    def _move_window(self, window: WindowInfo, x: int, y: int, 
                    width: int = None, height: int = None) -> bool:
        """
        Déplace et redimensionne une fenêtre
        
        Args:
            window: Fenêtre à déplacer
            x, y: Nouvelle position
            width, height: Nouvelle taille (optionnel)
        """
        if width is None:
            width = window.width
        if height is None:
            height = window.height
        
        result = user32.SetWindowPos(
            window.hwnd,
            HWND_TOP,
            x, y, width, height,
            SWP_NOZORDER | SWP_NOACTIVATE
        )
        
        if result:
            window.x = x
            window.y = y
            window.width = width
            window.height = height
        
        return bool(result)
    
    def apply_layout(self, layout_type: LayoutType, 
                    windows: list[WindowInfo] = None) -> bool:
        """
        Applique une disposition aux fenêtres
        
        Args:
            layout_type: Type de disposition
            windows: Fenêtres à organiser (ou toutes par défaut)
            
        Returns:
            True si appliqué avec succès
        """
        if windows is None:
            windows = self._window_manager.windows
        
        if not windows:
            self.layout_error.emit("Aucune fenêtre à organiser")
            return False
        
        try:
            if layout_type == LayoutType.GRID:
                self._apply_grid(windows)
            elif layout_type == LayoutType.HORIZONTAL:
                self._apply_horizontal(windows)
            elif layout_type == LayoutType.VERTICAL:
                self._apply_vertical(windows)
            elif layout_type == LayoutType.CASCADE:
                self._apply_cascade(windows)
            elif layout_type == LayoutType.CENTER:
                self._apply_center(windows)
            elif layout_type == LayoutType.STACK:
                self._apply_stack(windows)
            
            self.layout_applied.emit(layout_type)
            return True
            
        except Exception as e:
            self.layout_error.emit(str(e))
            return False
    
    def _apply_grid(self, windows: list[WindowInfo], cols: int = None) -> None:
        """
        Dispose les fenêtres en grille
        
        Calcule automatiquement le nombre de colonnes si non spécifié
        """
        n = len(windows)
        if n == 0:
            return
        
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        # Calcule le nombre optimal de colonnes
        if cols is None:
            if n <= 2:
                cols = n
            elif n <= 4:
                cols = 2
            elif n <= 6:
                cols = 3
            else:
                cols = 4
        
        rows = (n + cols - 1) // cols
        
        # Calcule la taille des cellules
        cell_w = (work_w - 2 * self._margin - (cols - 1) * self._spacing) // cols
        cell_h = (work_h - 2 * self._margin - (rows - 1) * self._spacing) // rows
        
        # Positionne chaque fenêtre
        for i, window in enumerate(windows):
            row = i // cols
            col = i % cols
            
            x = work_x + self._margin + col * (cell_w + self._spacing)
            y = work_y + self._margin + row * (cell_h + self._spacing)
            
            self._move_window(window, x, y, cell_w, cell_h)
    
    def _apply_horizontal(self, windows: list[WindowInfo]) -> None:
        """Dispose les fenêtres côte à côte horizontalement"""
        n = len(windows)
        if n == 0:
            return
        
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        # Calcule la largeur de chaque fenêtre
        win_w = (work_w - 2 * self._margin - (n - 1) * self._spacing) // n
        win_h = work_h - 2 * self._margin
        
        for i, window in enumerate(windows):
            x = work_x + self._margin + i * (win_w + self._spacing)
            y = work_y + self._margin
            
            self._move_window(window, x, y, win_w, win_h)
    
    def _apply_vertical(self, windows: list[WindowInfo]) -> None:
        """Dispose les fenêtres empilées verticalement"""
        n = len(windows)
        if n == 0:
            return
        
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        # Calcule la hauteur de chaque fenêtre
        win_w = work_w - 2 * self._margin
        win_h = (work_h - 2 * self._margin - (n - 1) * self._spacing) // n
        
        for i, window in enumerate(windows):
            x = work_x + self._margin
            y = work_y + self._margin + i * (win_h + self._spacing)
            
            self._move_window(window, x, y, win_w, win_h)
    
    def _apply_cascade(self, windows: list[WindowInfo]) -> None:
        """Dispose les fenêtres en cascade (décalées)"""
        if not windows:
            return
        
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        # Utilise la taille de la première fenêtre comme référence
        ref_w = windows[0].width
        ref_h = windows[0].height
        
        # Limite la taille si nécessaire
        max_offset = self._cascade_offset * (len(windows) - 1)
        if ref_w + max_offset > work_w - 2 * self._margin:
            ref_w = work_w - 2 * self._margin - max_offset
        if ref_h + max_offset > work_h - 2 * self._margin:
            ref_h = work_h - 2 * self._margin - max_offset
        
        for i, window in enumerate(windows):
            x = work_x + self._margin + i * self._cascade_offset
            y = work_y + self._margin + i * self._cascade_offset
            
            self._move_window(window, x, y, ref_w, ref_h)
    
    def _apply_center(self, windows: list[WindowInfo]) -> None:
        """Centre toutes les fenêtres sur l'écran (gardent leur taille)"""
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        for window in windows:
            x = work_x + (work_w - window.width) // 2
            y = work_y + (work_h - window.height) // 2
            
            self._move_window(window, x, y)
    
    def _apply_stack(self, windows: list[WindowInfo]) -> None:
        """Superpose toutes les fenêtres au même endroit"""
        if not windows:
            return
        
        work_x, work_y, work_w, work_h = self._get_work_area()
        
        # Utilise la taille de la première fenêtre
        ref_w = windows[0].width
        ref_h = windows[0].height
        
        # Centre
        x = work_x + (work_w - ref_w) // 2
        y = work_y + (work_h - ref_h) // 2
        
        for window in windows:
            self._move_window(window, x, y, ref_w, ref_h)
    
    def resize_all(self, width: int, height: int) -> None:
        """Redimensionne toutes les fenêtres à la même taille"""
        for window in self._window_manager.windows:
            self._move_window(window, window.x, window.y, width, height)
    
    def save_positions(self) -> dict:
        """
        Sauvegarde les positions actuelles
        
        Returns:
            Dict hwnd -> (x, y, width, height)
        """
        return {
            str(w.hwnd): (w.x, w.y, w.width, w.height)
            for w in self._window_manager.windows
        }
    
    def restore_positions(self, positions: dict) -> int:
        """
        Restaure des positions sauvegardées
        
        Args:
            positions: Dict hwnd -> (x, y, width, height)
            
        Returns:
            Nombre de fenêtres restaurées
        """
        restored = 0
        
        for window in self._window_manager.windows:
            key = str(window.hwnd)
            if key in positions:
                x, y, w, h = positions[key]
                if self._move_window(window, x, y, w, h):
                    restored += 1
        
        return restored

