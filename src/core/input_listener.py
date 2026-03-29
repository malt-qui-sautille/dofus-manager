"""
Écouteur d'entrées global (souris)
Utilise pynput pour détecter les clics souris
"""

import ctypes
import ctypes.wintypes as wt
from typing import Optional, Callable, TYPE_CHECKING
from PyQt6.QtCore import QObject, pyqtSignal, QThread

try:
    from pynput import mouse
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False

if TYPE_CHECKING:
    from .window_manager import WindowManager

user32 = ctypes.windll.user32

# Fix ctypes pour 64-bit : déclarer les types de retour et arguments
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, ctypes.c_uint]
user32.GetAncestor.restype = wt.HWND


class MouseListenerThread(QThread):
    """
    Thread séparé pour l'écoute de la souris
    Évite de bloquer l'UI Qt
    """
    
    # Signaux pour communiquer avec le thread principal
    mouse_clicked = pyqtSignal(int, int, str, bool)  # x, y, button, pressed
    listener_error = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._listener: Optional[mouse.Listener] = None
        self._running = False
    
    def run(self) -> None:
        """Démarre l'écoute de la souris"""
        if not PYNPUT_AVAILABLE:
            self.listener_error.emit("pynput n'est pas installé")
            return
        
        self._running = True
        
        try:
            self._listener = mouse.Listener(
                on_click=self._on_click
            )
            self._listener.start()
            self._listener.join()
        except Exception as e:
            self.listener_error.emit(str(e))
    
    def _on_click(self, x: int, y: int, button, pressed: bool) -> None:
        """Callback pynput pour les clics"""
        if not self._running:
            return
        
        # Convertit le bouton
        if button == mouse.Button.left:
            btn_str = 'left'
        elif button == mouse.Button.right:
            btn_str = 'right'
        else:
            return  # Ignore les autres boutons
        
        # Émet le signal (thread-safe via Qt)
        self.mouse_clicked.emit(int(x), int(y), btn_str, pressed)
    
    def stop(self) -> None:
        """Arrête l'écoute"""
        self._running = False
        if self._listener:
            self._listener.stop()
        self.quit()
        self.wait(1000)


class InputListener(QObject):
    """
    Gestionnaire d'écoute des entrées utilisateur
    
    Écoute les clics souris globaux et vérifie s'ils proviennent
    d'une fenêtre Dofus (leader).
    
    Signals:
        click_detected: Émis quand un clic est détecté sur le leader
                       (screen_x, screen_y, button, source_hwnd)
        listener_started: Émis quand l'écoute démarre
        listener_stopped: Émis quand l'écoute s'arrête
        error_occurred: Émis en cas d'erreur (message)
    """
    
    click_detected = pyqtSignal(int, int, str, int)  # x, y, button, hwnd
    listener_started = pyqtSignal()
    listener_stopped = pyqtSignal()
    error_occurred = pyqtSignal(str)
    
    def __init__(self, window_manager: 'WindowManager', parent=None):
        super().__init__(parent)
        
        self._window_manager = window_manager
        self._listener_thread: Optional[MouseListenerThread] = None
        self._enabled = False
        self._filter_to_dofus = True  # Ne capture que les clics sur Dofus
    
    @property
    def is_listening(self) -> bool:
        """L'écoute est-elle active"""
        return self._enabled and self._listener_thread is not None
    
    @property
    def filter_to_dofus(self) -> bool:
        """Filtre uniquement les clics sur fenêtres Dofus"""
        return self._filter_to_dofus
    
    @filter_to_dofus.setter
    def filter_to_dofus(self, value: bool) -> None:
        self._filter_to_dofus = value
    
    def start(self) -> bool:
        """
        Démarre l'écoute des entrées
        
        Returns:
            True si démarré avec succès
        """
        if not PYNPUT_AVAILABLE:
            self.error_occurred.emit("pynput n'est pas installé")
            return False
        
        if self._enabled:
            return True
        
        # Crée et démarre le thread d'écoute
        self._listener_thread = MouseListenerThread(self)
        self._listener_thread.mouse_clicked.connect(self._on_mouse_click)
        self._listener_thread.listener_error.connect(self._on_error)
        self._listener_thread.start()
        
        self._enabled = True
        self.listener_started.emit()
        return True
    
    def stop(self) -> None:
        """Arrête l'écoute des entrées"""
        if not self._enabled:
            return
        
        self._enabled = False
        
        if self._listener_thread:
            self._listener_thread.stop()
            self._listener_thread = None
        
        self.listener_stopped.emit()
    
    def _on_mouse_click(self, x: int, y: int, button: str, pressed: bool) -> None:
        """
        Callback quand un clic souris est détecté
        
        Vérifie si le clic provient d'une fenêtre Dofus (leader)
        et émet le signal approprié
        """
        if not pressed or not self._enabled:
            return
        
        point = wt.POINT(x, y)
        hwnd = user32.WindowFromPoint(point)
        
        if self._filter_to_dofus:
            window = self._window_manager.get_window(hwnd)
            
            if not window:
                parent_hwnd = user32.GetAncestor(hwnd, 2)  # GA_ROOT
                window = self._window_manager.get_window(parent_hwnd)
                if window:
                    hwnd = parent_hwnd
                else:
                    return
            
            leader = self._window_manager.leader
            if not leader:
                print(f"[InputListener] SKIP: pas de leader defini")
                return
            if leader.hwnd != hwnd:
                print(f"[InputListener] SKIP: clic sur '{window.display_name}' (hwnd={hwnd}) != leader '{leader.display_name}' (hwnd={leader.hwnd})")
                return
            
            print(f"[InputListener] OK clic {button} sur '{leader.display_name}' ({x},{y})")
        
        self.click_detected.emit(x, y, button, hwnd)
    
    def _on_error(self, error: str) -> None:
        """Callback en cas d'erreur du listener"""
        self._enabled = False
        self.error_occurred.emit(error)
        self.listener_stopped.emit()
    
    def is_click_on_dofus(self, x: int, y: int) -> bool:
        """
        Vérifie si des coordonnées correspondent à une fenêtre Dofus
        
        Args:
            x, y: Coordonnées écran
            
        Returns:
            True si sur une fenêtre Dofus gérée
        """
        hwnd = user32.WindowFromPoint(ctypes.wintypes.POINT(x, y))
        
        # Vérifie la fenêtre directe
        if self._window_manager.get_window(hwnd):
            return True
        
        # Vérifie la fenêtre parent
        parent_hwnd = user32.GetAncestor(hwnd, 2)
        return self._window_manager.get_window(parent_hwnd) is not None
    
    def get_window_at_point(self, x: int, y: int) -> Optional[int]:
        """
        Récupère le hwnd de la fenêtre Dofus à une position
        
        Returns:
            hwnd ou None
        """
        hwnd = user32.WindowFromPoint(ctypes.wintypes.POINT(x, y))
        
        if self._window_manager.get_window(hwnd):
            return hwnd
        
        parent_hwnd = user32.GetAncestor(hwnd, 2)
        if self._window_manager.get_window(parent_hwnd):
            return parent_hwnd
        
        return None

