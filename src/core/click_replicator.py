"""
Réplicateur de clics souris vers les fenêtres followers
Utilise PostMessage pour injecter les clics de manière discrète
"""

import ctypes
import random
import time
from typing import Optional, TYPE_CHECKING
from PyQt6.QtCore import QObject, pyqtSignal, QThread, QMutex, QWaitCondition

from ..models.window_info import WindowInfo, WindowStatus
from ..utils.constants import (
    WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP,
    MK_LBUTTON, MK_RBUTTON, DEFAULT_DELAY_MIN, DEFAULT_DELAY_MAX
)

if TYPE_CHECKING:
    from .window_manager import WindowManager
    from .zone_manager import ZoneManager
    from .map_detector import MapDetector
    from .combat_leader_manager import CombatLeaderManager

user32 = ctypes.windll.user32

# Fix ctypes pour 64-bit
user32.PostMessageW.argtypes = [ctypes.wintypes.HWND, ctypes.c_uint, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]
user32.PostMessageW.restype = ctypes.wintypes.BOOL


def make_lparam(x: int, y: int) -> int:
    """Crée un LPARAM à partir de coordonnées x, y"""
    return (y << 16) | (x & 0xFFFF)


class ClickReplicatorWorker(QThread):
    """
    Worker thread pour la réplication des clics
    Évite de bloquer l'UI pendant l'injection
    """
    
    click_replicated = pyqtSignal(int)  # hwnd où le clic a été envoyé
    error_occurred = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._mutex = QMutex()
        self._condition = QWaitCondition()
        self._pending_clicks: list[tuple] = []
    
    def queue_click(self, hwnd: int, x: int, y: int, 
                   button: str, delay_ms: int = 0) -> None:
        """
        Ajoute un clic à la file d'attente
        
        Args:
            hwnd: Handle de la fenêtre cible
            x, y: Coordonnées client
            button: 'left' ou 'right'
            delay_ms: Délai avant injection
        """
        self._mutex.lock()
        self._pending_clicks.append((hwnd, x, y, button, delay_ms))
        self._condition.wakeOne()
        self._mutex.unlock()
    
    def run(self) -> None:
        """Boucle principale du worker"""
        self._running = True
        
        while self._running:
            self._mutex.lock()
            
            if not self._pending_clicks:
                # Attend un nouveau clic (timeout 100ms pour vérifier _running)
                self._condition.wait(self._mutex, 100)
            
            if self._pending_clicks:
                click_data = self._pending_clicks.pop(0)
            else:
                click_data = None
            
            self._mutex.unlock()
            
            if click_data:
                self._process_click(*click_data)
    
    def _process_click(self, hwnd: int, x: int, y: int, 
                       button: str, delay_ms: int) -> None:
        """Traite un clic de la file"""
        try:
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            
            lparam = make_lparam(x, y)
            
            if button == 'left':
                msg_down = WM_LBUTTONDOWN
                msg_up = WM_LBUTTONUP
                wparam = MK_LBUTTON
            else:
                msg_down = WM_RBUTTONDOWN
                msg_up = WM_RBUTTONUP
                wparam = MK_RBUTTON
            
            r1 = user32.PostMessageW(hwnd, msg_down, wparam, lparam)
            time.sleep(0.01)
            r2 = user32.PostMessageW(hwnd, msg_up, 0, lparam)
            
            print(f"[Worker] PostMessage hwnd={hwnd} ({x},{y}) {button} -> {r1},{r2}")
            self.click_replicated.emit(hwnd)
            
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self) -> None:
        """Arrête le worker proprement"""
        self._running = False
        self._mutex.lock()
        self._pending_clicks.clear()
        self._condition.wakeAll()
        self._mutex.unlock()
        self.wait(1000)  # Attend max 1s
    
    def clear_queue(self) -> None:
        """Vide la file d'attente"""
        self._mutex.lock()
        self._pending_clicks.clear()
        self._mutex.unlock()


class ClickReplicator(QObject):
    """
    Réplicateur de clics souris
    
    Reçoit les clics du leader et les propage aux followers
    via PostMessage Windows.
    
    Signals:
        sync_started: Émis quand la synchronisation démarre
        sync_stopped: Émis quand la synchronisation s'arrête
        click_sent: Émis quand un clic est envoyé (x, y, button, target_count)
        click_replicated: Émis pour chaque clic répliqué (hwnd)
        stats_updated: Émis quand les stats changent (total_clicks)
    """
    
    sync_started = pyqtSignal()
    sync_stopped = pyqtSignal()
    click_sent = pyqtSignal(int, int, str, int)  # x, y, button, target_count
    click_replicated = pyqtSignal(int)  # hwnd
    stats_updated = pyqtSignal(int)  # total_clicks
    
    def __init__(self, window_manager: 'WindowManager', 
                 zone_manager: 'ZoneManager', parent=None):
        super().__init__(parent)
        
        self._window_manager = window_manager
        self._zone_manager = zone_manager
        self._map_detector: Optional['MapDetector'] = None  # Initialisé plus tard
        self._combat_leader_manager: Optional['CombatLeaderManager'] = None  # Initialisé plus tard
        
        # État
        self._enabled = False
        self._sync_left = True
        self._sync_right = True
        self._use_random_delay = True
        self._delay_min = DEFAULT_DELAY_MIN
        self._delay_max = DEFAULT_DELAY_MAX
        self._preparation_zone_propagation = True  # Propager les clics de zone de préparation
        
        # Statistiques
        self._total_clicks = 0
        
        # Worker thread
        self._worker: Optional[ClickReplicatorWorker] = None
    
    def set_map_detector(self, map_detector: 'MapDetector') -> None:
        """Configure le détecteur de carte pour la propagation de zone de préparation"""
        self._map_detector = map_detector
    
    def set_combat_leader_manager(self, manager: 'CombatLeaderManager') -> None:
        """Configure le gestionnaire de combat pour la gestion des tours"""
        self._combat_leader_manager = manager
    
    @property
    def is_enabled(self) -> bool:
        """La synchronisation est-elle active"""
        return self._enabled
    
    @property
    def total_clicks(self) -> int:
        """Nombre total de clics répliqués"""
        return self._total_clicks
    
    @property
    def sync_left_click(self) -> bool:
        return self._sync_left
    
    @sync_left_click.setter
    def sync_left_click(self, value: bool) -> None:
        self._sync_left = value
    
    @property
    def sync_right_click(self) -> bool:
        return self._sync_right
    
    @sync_right_click.setter
    def sync_right_click(self, value: bool) -> None:
        self._sync_right = value
    
    @property
    def use_random_delay(self) -> bool:
        return self._use_random_delay
    
    @use_random_delay.setter
    def use_random_delay(self, value: bool) -> None:
        self._use_random_delay = value
    
    def set_delay(self, min_ms: int, max_ms: int) -> None:
        """Configure le délai aléatoire"""
        self._delay_min = max(0, min_ms)
        self._delay_max = max(self._delay_min, max_ms)
    
    def start(self) -> bool:
        """
        Démarre la synchronisation
        
        Returns:
            True si démarré avec succès
        """
        if self._enabled:
            return True
        
        # Vérifie qu'il y a assez de fenêtres
        if self._window_manager.window_count < 2:
            return False
        
        # Vérifie qu'il y a un leader
        if not self._window_manager.leader:
            return False
        
        # Démarre le worker
        self._worker = ClickReplicatorWorker(self)
        self._worker.click_replicated.connect(self._on_click_replicated)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()
        
        self._enabled = True
        self.sync_started.emit()
        return True
    
    def stop(self) -> None:
        """Arrête la synchronisation"""
        if not self._enabled:
            return
        
        self._enabled = False
        
        # Arrête le worker
        if self._worker:
            self._worker.stop()
            self._worker = None
        
        self.sync_stopped.emit()
    
    def toggle(self) -> bool:
        """Bascule l'état de synchronisation"""
        if self._enabled:
            self.stop()
        else:
            return self.start()
        return not self._enabled
    
    def emergency_stop(self) -> None:
        """Arrêt d'urgence - coupe immédiatement"""
        self._enabled = False
        
        if self._worker:
            self._worker.clear_queue()
            self._worker.stop()
            self._worker = None
        
        self.sync_stopped.emit()
    
    def on_click(self, screen_x: int, screen_y: int, button: str, 
                 source_hwnd: int) -> bool:
        """
        Appelé quand un clic est détecté sur une fenêtre Dofus
        
        Args:
            screen_x, screen_y: Coordonnées écran du clic
            button: 'left' ou 'right'
            source_hwnd: Handle de la fenêtre source
            
        Returns:
            True si le clic a été propagé
        """
        if not self._enabled:
            return False
        
        if button == 'left' and not self._sync_left:
            return False
        if button == 'right' and not self._sync_right:
            return False
        
        source_window = self._window_manager.get_window(source_hwnd)
        if not source_window:
            print(f"[Replicator] ERREUR: hwnd={source_hwnd} non trouvé dans le manager")
            return False
        
        client_x, client_y = self._window_manager.screen_to_client(
            source_window, screen_x, screen_y
        )
        
        if self._is_in_combat_active():
            if self._is_click_on_passe_tour_zone(source_hwnd, client_x, client_y):
                self._handle_passe_tour_click(source_hwnd)
            return False
        
        if self._is_in_preparation_phase():
            if self._is_click_on_preparation_zone(source_hwnd, client_x, client_y):
                return self._handle_preparation_click(source_window, client_x, client_y, button)
            return False
        
        leader = self._window_manager.leader
        if not leader or leader.hwnd != source_hwnd:
            return False
        
        if not self._zone_manager.is_click_allowed(client_x, client_y):
            print(f"[Replicator] Bloqué par zone @ client({client_x},{client_y})")
            return False
        
        targets = self._get_targets(leader)
        if not targets:
            print(f"[Replicator] Aucun follower trouvé!")
            return False
        
        print(f"[Replicator] OK -> {len(targets)} cible(s) @ ({client_x},{client_y})")
        self._replicate_to_targets(client_x, client_y, button, leader, targets)
        
        self.click_sent.emit(client_x, client_y, button, len(targets))
        return True
    
    def _is_in_combat_active(self) -> bool:
        """
        Vérifie si au moins une fenêtre est en combat actif (tour de jeu)
        En combat actif, la propagation est désactivée
        """
        if not self._combat_leader_manager:
            return False
        
        return self._combat_leader_manager.is_any_in_combat_active()
    
    def _is_click_on_passe_tour_zone(self, hwnd: int, client_x: int, client_y: int) -> bool:
        """
        Vérifie si le clic est sur la zone du bouton "passe tour"
        """
        if not self._map_detector:
            return False
        
        return self._map_detector.is_point_in_passe_tour_zone(hwnd, client_x, client_y)
    
    def _handle_passe_tour_click(self, hwnd: int) -> None:
        """
        Gère un clic sur le bouton "passe tour"
        Notifie le CombatLeaderManager pour passer à l'initiative suivante
        """
        print(f"[ClickReplicator] Clic sur PASSE TOUR détecté (hwnd={hwnd})")
        
        if self._combat_leader_manager and self._combat_leader_manager.is_enabled:
            self._combat_leader_manager.on_passe_tour_clicked(hwnd)
    
    def _is_in_preparation_phase(self) -> bool:
        """
        Vérifie si toutes les instances sont en phase de préparation
        """
        if not self._preparation_zone_propagation:
            return False
        
        if not self._map_detector:
            return False
        
        return self._map_detector.are_all_in_preparation()
    
    def _is_click_on_preparation_zone(self, hwnd: int, client_x: int, client_y: int) -> bool:
        """
        Vérifie si le clic est sur la zone de l'image "preparation"
        """
        if not self._map_detector:
            return False
        
        return self._map_detector.is_point_in_preparation_zone(hwnd, client_x, client_y)
    
    def _handle_preparation_click(self, source: WindowInfo, 
                                   client_x: int, client_y: int, 
                                   button: str) -> bool:
        """
        Gère un clic sur la zone "preparation" - propage à TOUTES les fenêtres
        pour que tout le monde soit prêt en même temps.
        """
        if not self._worker:
            return False
        
        print(f"[ClickReplicator] Clic sur zone PRÉPARATION ({client_x}, {client_y}) - propagation!")
        
        # Propage à TOUTES les fenêtres SAUF la source
        targets = [w for w in self._window_manager.active_windows if w.hwnd != source.hwnd]
        
        if not targets:
            return False
        
        source_size = source.size
        
        for i, target in enumerate(targets):
            # Calcule les coordonnées ajustées si résolutions différentes
            target_x, target_y = self._scale_coordinates(
                client_x, client_y, source_size, target.size
            )
            
            # Calcule le délai
            if self._use_random_delay:
                delay = random.randint(self._delay_min, self._delay_max)
            else:
                delay = 0
            
            # Ajoute à la file
            self._worker.queue_click(target.hwnd, target_x, target_y, button, delay)
        
        print(f"[ClickReplicator] Clic 'Prêt' propagé à {len(targets)} fenêtre(s)")
        self.click_sent.emit(client_x, client_y, button, len(targets))
        return True
    
    def _get_targets(self, leader: WindowInfo) -> list[WindowInfo]:
        """
        Récupère les fenêtres cibles pour la réplication
        
        Prend en compte les groupes si configurés
        """
        # Si le leader a un groupe, ne propage qu'au même groupe
        if leader.group.name != 'NONE':
            targets = [
                w for w in self._window_manager.windows
                if w.status == WindowStatus.FOLLOWER
                and w.group == leader.group
            ]
        else:
            # Tous les followers
            targets = self._window_manager.followers
        
        return targets
    
    def _replicate_to_targets(self, client_x: int, client_y: int, 
                              button: str, source: WindowInfo,
                              targets: list[WindowInfo]) -> None:
        """Réplique le clic vers les fenêtres cibles"""
        if not self._worker:
            return
        
        source_size = source.size
        
        for i, target in enumerate(targets):
            # Calcule les coordonnées ajustées si résolutions différentes
            target_x, target_y = self._scale_coordinates(
                client_x, client_y, source_size, target.size
            )
            
            # Calcule le délai
            if self._use_random_delay:
                delay = random.randint(self._delay_min, self._delay_max)
            else:
                delay = 0
            
            # Ajoute à la file
            self._worker.queue_click(target.hwnd, target_x, target_y, 
                                    button, delay)
    
    def _scale_coordinates(self, x: int, y: int, 
                          source_size: tuple[int, int],
                          target_size: tuple[int, int]) -> tuple[int, int]:
        """
        Adapte les coordonnées si les fenêtres ont des tailles différentes
        """
        src_w, src_h = source_size
        tgt_w, tgt_h = target_size
        
        if src_w == tgt_w and src_h == tgt_h:
            return (x, y)
        
        # Scale proportionnel
        scale_x = tgt_w / src_w if src_w > 0 else 1
        scale_y = tgt_h / src_h if src_h > 0 else 1
        
        return (int(x * scale_x), int(y * scale_y))
    
    def _on_click_replicated(self, hwnd: int) -> None:
        """Callback quand un clic est répliqué"""
        self._total_clicks += 1
        self.click_replicated.emit(hwnd)
        self.stats_updated.emit(self._total_clicks)
    
    def _on_error(self, error: str) -> None:
        """Callback en cas d'erreur"""
        print(f"ClickReplicator error: {error}")
    
    def reset_stats(self) -> None:
        """Remet les statistiques à zéro"""
        self._total_clicks = 0
        self.stats_updated.emit(0)
    
    def get_stats(self) -> dict:
        """Retourne les statistiques"""
        return {
            'total_clicks': self._total_clicks,
            'is_enabled': self._enabled,
            'delay_min': self._delay_min,
            'delay_max': self._delay_max
        }

