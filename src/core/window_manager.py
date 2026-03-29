"""
Gestionnaire des fenêtres Dofus Retro
Détection, ordre et manipulation des fenêtres via Windows API
"""

import ctypes
from ctypes import wintypes
from typing import Optional, Callable
from PyQt6.QtCore import QObject, pyqtSignal, QTimer

from ..models.window_info import WindowInfo, WindowStatus, WindowGroup
from ..utils.constants import (
    DOFUS_WINDOW_TITLE, HWND_TOP, SWP_NOMOVE, SWP_NOSIZE,
    SWP_NOACTIVATE, SWP_SHOWWINDOW, DEFAULT_SCAN_INTERVAL,
    MAX_DO_WINDOWS,
)

# Windows API
user32 = ctypes.windll.user32


class WindowManager(QObject):
    """
    Gère la détection et manipulation des fenêtres Dofus Retro
    
    Signals:
        windows_changed: Émis quand la liste des fenêtres change
        window_closed: Émis quand une fenêtre se ferme (hwnd)
        leader_changed: Émis quand le leader change (WindowInfo)
        scan_completed: Émis après un scan (nombre de fenêtres)
    """
    
    windows_changed = pyqtSignal()
    window_closed = pyqtSignal(int)  # hwnd
    leader_changed = pyqtSignal(object)  # WindowInfo or None
    scan_completed = pyqtSignal(int)  # count
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._windows: list[WindowInfo] = []
        self._leader: Optional[WindowInfo] = None
        self._scan_timer: Optional[QTimer] = None
        self._auto_scan: bool = False
        self._current_focus_index: int = 0  # Index de la fenêtre courante pour le cycle
    
    @property
    def windows(self) -> list[WindowInfo]:
        """Liste des fenêtres détectées (copie)"""
        return self._windows.copy()
    
    @property
    def leader(self) -> Optional[WindowInfo]:
        """Fenêtre leader actuelle"""
        return self._leader
    
    @property
    def followers(self) -> list[WindowInfo]:
        """Liste des fenêtres followers"""
        return [w for w in self._windows if w.status == WindowStatus.FOLLOWER]
    
    @property
    def active_windows(self) -> list[WindowInfo]:
        """Fenêtres actives (non exclues)"""
        return [w for w in self._windows if w.status != WindowStatus.EXCLUDED]
    
    @property
    def window_count(self) -> int:
        """Nombre total de fenêtres"""
        return len(self._windows)
    
    def start_auto_scan(self, interval: int = DEFAULT_SCAN_INTERVAL) -> None:
        """Démarre le scan automatique périodique"""
        if self._scan_timer is None:
            self._scan_timer = QTimer(self)
            self._scan_timer.timeout.connect(self._auto_scan_tick)
        
        self._auto_scan = True
        self._scan_timer.start(interval)
    
    def stop_auto_scan(self) -> None:
        """Arrête le scan automatique"""
        self._auto_scan = False
        if self._scan_timer:
            self._scan_timer.stop()
    
    def _auto_scan_tick(self) -> None:
        """Tick du scan automatique - vérifie les fenêtres existantes"""
        self.validate_windows()
    
    def scan_windows(self) -> list[WindowInfo]:
        """
        Scanne toutes les fenêtres Windows et filtre celles de Dofus Retro
        
        Returns:
            Liste des fenêtres Dofus Retro trouvées
        """
        found_windows: list[WindowInfo] = []
        existing_hwnds = {w.hwnd for w in self._windows}
        
        def enum_callback(hwnd: int, _) -> bool:
            """Callback pour EnumWindows"""
            if not user32.IsWindowVisible(hwnd):
                return True
            
            # Récupère le titre
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return True
            
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value
            
            # Filtre par titre
            if DOFUS_WINDOW_TITLE not in title:
                return True
            
            # Exclut l'application elle-même (Dofus Retro Manager)
            if "Manager" in title:
                return True
            
            # Récupère la position et taille
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            
            x = rect.left
            y = rect.top
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            
            # Ignore les fenêtres minimisées ou trop petites
            if width < 100 or height < 100:
                return True
            
            # Crée ou met à jour WindowInfo
            existing = self._get_window_by_hwnd(hwnd)
            if existing:
                # Met à jour les infos
                existing.title = title
                existing.x = x
                existing.y = y
                existing.width = width
                existing.height = height
                existing.is_valid = True
                found_windows.append(existing)
            else:
                # Nouvelle fenêtre
                window = WindowInfo(
                    hwnd=hwnd,
                    title=title,
                    x=x, y=y,
                    width=width, height=height,
                    order=len(found_windows)
                )
                found_windows.append(window)
            
            return True
        
        # Type pour le callback
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        callback = WNDENUMPROC(enum_callback)
        
        # Énumère les fenêtres
        user32.EnumWindows(callback, 0)
        
        if len(found_windows) > MAX_DO_WINDOWS:
            print(
                f"[WindowManager] {len(found_windows)} fenetre(s) Dofus detectee(s) — "
                f"limite a {MAX_DO_WINDOWS}."
            )
            found_windows = found_windows[:MAX_DO_WINDOWS]
        
        # Met à jour la liste
        old_count = len(self._windows)
        self._windows = found_windows
        
        # Réassigne les ordres
        for i, window in enumerate(self._windows):
            window.order = i
        
        # Vérifie le leader
        if self._leader and self._leader not in self._windows:
            self._leader = None
        
        # Assigne un leader par défaut si nécessaire
        if not self._leader and self._windows:
            self._windows[0].status = WindowStatus.LEADER
            self._leader = self._windows[0]
            self.leader_changed.emit(self._leader)
        
        # Émet les signaux
        if len(self._windows) != old_count:
            self.windows_changed.emit()
        
        self.scan_completed.emit(len(self._windows))
        return self._windows
    
    def validate_windows(self) -> bool:
        """
        Vérifie que toutes les fenêtres existent encore
        
        Returns:
            True si toutes les fenêtres sont valides
        """
        invalid_hwnds = []
        
        for window in self._windows:
            if not user32.IsWindow(window.hwnd):
                window.is_valid = False
                invalid_hwnds.append(window.hwnd)
        
        # Supprime les fenêtres invalides
        if invalid_hwnds:
            self._windows = [w for w in self._windows if w.is_valid]
            
            for hwnd in invalid_hwnds:
                self.window_closed.emit(hwnd)
            
            # Vérifie le leader
            if self._leader and not self._leader.is_valid:
                self._leader = None
                if self._windows:
                    self.set_leader(self._windows[0])
            
            self.windows_changed.emit()
            return False
        
        return True
    
    def _get_window_by_hwnd(self, hwnd: int) -> Optional[WindowInfo]:
        """Récupère une fenêtre par son hwnd"""
        for window in self._windows:
            if window.hwnd == hwnd:
                return window
        return None
    
    def get_window(self, hwnd: int) -> Optional[WindowInfo]:
        """Récupère une fenêtre par son hwnd (API publique)"""
        return self._get_window_by_hwnd(hwnd)
    
    def get_window_at_index(self, index: int) -> Optional[WindowInfo]:
        """Récupère une fenêtre par son index"""
        if 0 <= index < len(self._windows):
            return self._windows[index]
        return None
    
    def set_leader(self, window: WindowInfo) -> bool:
        """
        Définit une fenêtre comme leader
        
        Args:
            window: Fenêtre à définir comme leader
            
        Returns:
            True si réussi
        """
        if window not in self._windows:
            return False
        
        # Retire le statut leader de l'ancien
        if self._leader:
            self._leader.status = WindowStatus.FOLLOWER
        
        # Assigne le nouveau leader
        window.status = WindowStatus.LEADER
        self._leader = window
        
        self.leader_changed.emit(self._leader)
        self.windows_changed.emit()
        return True
    
    def set_leader_by_hwnd(self, hwnd: int) -> bool:
        """Définit le leader par son hwnd"""
        window = self._get_window_by_hwnd(hwnd)
        if window:
            return self.set_leader(window)
        return False
    
    def set_leader_by_index(self, index: int) -> bool:
        """Définit le leader par son index"""
        window = self.get_window_at_index(index)
        if window:
            return self.set_leader(window)
        return False
    
    def next_leader(self) -> Optional[WindowInfo]:
        """Passe au leader suivant (cycle)"""
        if not self._windows:
            return None
        
        active = self.active_windows
        if not active:
            return None
        
        if self._leader:
            try:
                idx = active.index(self._leader)
                next_idx = (idx + 1) % len(active)
                self.set_leader(active[next_idx])
            except ValueError:
                self.set_leader(active[0])
        else:
            self.set_leader(active[0])
        
        return self._leader
    
    def exclude_window(self, window: WindowInfo) -> None:
        """Exclut une fenêtre de la synchronisation"""
        if window in self._windows:
            window.status = WindowStatus.EXCLUDED
            
            # Si c'était le leader, change
            if window == self._leader:
                self._leader = None
                followers = self.followers
                if followers:
                    self.set_leader(followers[0])
            
            self.windows_changed.emit()
    
    def include_window(self, window: WindowInfo) -> None:
        """Réinclut une fenêtre dans la synchronisation"""
        if window in self._windows:
            window.status = WindowStatus.FOLLOWER
            self.windows_changed.emit()
    
    def set_window_group(self, window: WindowInfo, group: WindowGroup) -> None:
        """Définit le groupe d'une fenêtre"""
        if window in self._windows:
            window.group = group
            self.windows_changed.emit()
    
    def set_window_initiative(self, window: WindowInfo, initiative: int) -> None:
        """Définit l'initiative d'une fenêtre (ordre en combat)"""
        if window in self._windows:
            # Ne fait rien si l'initiative n'a pas changé
            if window.initiative == initiative:
                return
            window.initiative = initiative
            # Note: On n'émet PAS windows_changed ici pour éviter une boucle de refresh
            # L'initiative est une propriété "légère" qui ne nécessite pas de refresh complet
    
    def get_windows_by_initiative(self) -> list[WindowInfo]:
        """Retourne les fenêtres triées par initiative (non-définies à la fin)"""
        defined = [w for w in self._windows if w.initiative > 0]
        undefined = [w for w in self._windows if w.initiative == 0]
        return sorted(defined, key=lambda w: w.initiative) + undefined
    
    def get_windows_by_group(self, group: WindowGroup) -> list[WindowInfo]:
        """Récupère les fenêtres d'un groupe"""
        return [w for w in self._windows if w.group == group]
    
    def reorder_windows(self, new_order: list[int]) -> bool:
        """
        Réordonne les fenêtres selon une liste de hwnds
        
        Args:
            new_order: Liste des hwnds dans le nouvel ordre
            
        Returns:
            True si réussi
        """
        if len(new_order) != len(self._windows):
            return False
        
        # Réordonne
        new_windows = []
        for hwnd in new_order:
            window = self._get_window_by_hwnd(hwnd)
            if window:
                new_windows.append(window)
        
        if len(new_windows) != len(self._windows):
            return False
        
        self._windows = new_windows
        
        # Met à jour les indices
        for i, window in enumerate(self._windows):
            window.order = i
        
        # Réinitialise l'index de cycle pour respecter le nouvel ordre
        self._current_focus_index = 0
        
        # Applique l'ordre Z-order Windows
        self._apply_z_order()
        
        self.windows_changed.emit()
        print(f"reorder_windows: Nouvel ordre = {[w.display_name for w in self._windows]}")
        return True
    
    def move_window(self, window: WindowInfo, direction: int) -> bool:
        """
        Déplace une fenêtre dans la liste
        
        Args:
            window: Fenêtre à déplacer
            direction: -1 pour monter, +1 pour descendre
            
        Returns:
            True si déplacé
        """
        if window not in self._windows:
            return False
        
        idx = self._windows.index(window)
        new_idx = idx + direction
        
        if new_idx < 0 or new_idx >= len(self._windows):
            return False
        
        # Échange
        self._windows[idx], self._windows[new_idx] = \
            self._windows[new_idx], self._windows[idx]
        
        # Met à jour les ordres
        self._windows[idx].order = idx
        self._windows[new_idx].order = new_idx
        
        # Applique le Z-order
        self._apply_z_order()
        
        self.windows_changed.emit()
        return True
    
    def _apply_z_order(self) -> None:
        """Applique l'ordre Z des fenêtres Windows"""
        # La première fenêtre doit être au premier plan
        for i, window in enumerate(reversed(self._windows)):
            user32.SetWindowPos(
                window.hwnd,
                HWND_TOP,
                0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            )
    
    def bring_to_front(self, window: WindowInfo) -> bool:
        """
        Met une fenêtre au premier plan
        
        Args:
            window: Fenêtre à mettre au premier plan
            
        Returns:
            True si réussi
        """
        if window not in self._windows:
            return False
        
        hwnd = window.hwnd
        
        try:
            # Technique pour contourner les restrictions de SetForegroundWindow
            
            # 1. Simule un appui ALT pour "débloquer" SetForegroundWindow
            # keybd_event(VK_MENU, 0, 0, 0) puis keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(0x12, 0, 0, 0)  # ALT down
            user32.keybd_event(0x12, 0, 2, 0)  # ALT up (KEYEVENTF_KEYUP = 2)
            
            # 2. Récupère le thread de la fenêtre cible
            target_thread = user32.GetWindowThreadProcessId(hwnd, None)
            current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
            
            # 3. Attache les threads pour permettre le changement de focus
            attached = False
            if target_thread != current_thread:
                attached = user32.AttachThreadInput(current_thread, target_thread, True)
            
            # 4. Restaure si minimisée
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            
            # 5. Met au premier plan avec plusieurs méthodes
            user32.ShowWindow(hwnd, 5)  # SW_SHOW
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            
            # 6. Détache les threads
            if attached:
                user32.AttachThreadInput(current_thread, target_thread, False)
            
            print(f"bring_to_front: {window.display_name} (hwnd={hwnd})")
            return True
            
        except Exception as e:
            print(f"Erreur bring_to_front: {e}")
            return False
    
    def bring_to_front_by_index(self, index: int) -> bool:
        """Met au premier plan par index"""
        window = self.get_window_at_index(index)
        if window:
            return self.bring_to_front(window)
        return False
    
    def cycle_focus(self) -> Optional[WindowInfo]:
        """
        Cycle le focus entre les fenêtres actives dans l'ordre défini par l'utilisateur
        
        Returns:
            Fenêtre maintenant au focus
        """
        active = self.active_windows
        if not active:
            print("cycle_focus: Aucune fenêtre active")
            return None
        
        if len(active) == 1:
            self.bring_to_front(active[0])
            return active[0]
        
        # Détecte la fenêtre actuellement au premier plan
        foreground = self.get_foreground_window()
        
        # Trouve l'index de la fenêtre au premier plan dans la liste active
        current_index = 0
        if foreground and foreground in active:
            current_index = active.index(foreground)
        
        # Passe à la fenêtre suivante dans l'ordre défini
        next_index = (current_index + 1) % len(active)
        next_window = active[next_index]
        
        # Mémorise l'index pour le cas où la détection échoue
        self._current_focus_index = next_index
        
        current_name = foreground.display_name if foreground else "?"
        print(f"cycle_focus: {current_name} -> {next_window.display_name} (index {current_index} -> {next_index})")
        
        self.bring_to_front(next_window)
        return next_window
    
    def get_foreground_window(self) -> Optional[WindowInfo]:
        """Retourne la fenêtre Dofus actuellement au premier plan"""
        hwnd = user32.GetForegroundWindow()
        return self._get_window_by_hwnd(hwnd)
    
    def is_dofus_focused(self) -> bool:
        """Vérifie si une fenêtre Dofus est au premier plan"""
        return self.get_foreground_window() is not None
    
    def get_window_client_rect(self, window: WindowInfo) -> tuple[int, int, int, int]:
        """
        Récupère le rectangle client d'une fenêtre
        
        Returns:
            (x, y, width, height) de la zone client
        """
        # GetClientRect retourne des coordonnées relatives (0,0)
        rect = wintypes.RECT()
        user32.GetClientRect(window.hwnd, ctypes.byref(rect))
        
        # ClientToScreen pour les coordonnées absolues
        point = wintypes.POINT(0, 0)
        user32.ClientToScreen(window.hwnd, ctypes.byref(point))
        
        return (point.x, point.y, rect.right, rect.bottom)
    
    def screen_to_client(self, window: WindowInfo, x: int, y: int) -> tuple[int, int]:
        """
        Convertit des coordonnées écran en coordonnées client
        
        Args:
            window: Fenêtre cible
            x, y: Coordonnées écran
            
        Returns:
            (x, y) en coordonnées client
        """
        point = wintypes.POINT(x, y)
        user32.ScreenToClient(window.hwnd, ctypes.byref(point))
        return (point.x, point.y)
    
    def client_to_screen(self, window: WindowInfo, x: int, y: int) -> tuple[int, int]:
        """
        Convertit des coordonnées client en coordonnées écran
        
        Args:
            window: Fenêtre source
            x, y: Coordonnées client
            
        Returns:
            (x, y) en coordonnées écran
        """
        point = wintypes.POINT(x, y)
        user32.ClientToScreen(window.hwnd, ctypes.byref(point))
        return (point.x, point.y)
    
    def check_resolution_mismatch(self) -> list[tuple[WindowInfo, WindowInfo]]:
        """
        Vérifie si les fenêtres ont des résolutions différentes
        
        Returns:
            Liste de paires de fenêtres avec résolutions différentes
        """
        mismatches = []
        
        if len(self._windows) < 2:
            return mismatches
        
        reference = self._windows[0]
        for window in self._windows[1:]:
            if window.size != reference.size:
                mismatches.append((reference, window))
        
        return mismatches
    
    def clear(self) -> None:
        """Vide la liste des fenêtres"""
        self._windows.clear()
        self._leader = None
        self.windows_changed.emit()

