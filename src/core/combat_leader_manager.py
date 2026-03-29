"""
Gestionnaire de switch automatique du leader pendant les combats
Gère la rotation par initiative et le passage de tour
"""

from typing import Optional, Set, TYPE_CHECKING
from PyQt6.QtCore import QObject, pyqtSignal, QTimer

if TYPE_CHECKING:
    from .window_manager import WindowManager
    from .map_detector import MapDetector
    from ..models.window_info import WindowInfo

from ..models.window_info import GameStatus
from .map_detector import click_combat_auto_on_window


class CombatLeaderManager(QObject):
    """
    Gère le switch automatique du leader pendant les combats
    
    Logique de combat actif (tour par tour):
    1. Quand on détecte "combat_lancer" -> IN_COMBAT_ACTIVE
    2. Switch vers la fenêtre avec la plus faible initiative
    3. Quand clic sur "passe_tour" -> switch vers l'initiative suivante
    4. La propagation des clics est désactivée en combat actif
    
    Logique de préparation:
    1. Quand le leader entre en combat/préparation -> switch UNE SEULE FOIS
    2. Le nouveau leader propage les clics (sauf en combat actif)
    
    Signals:
        leader_switched: Émis quand le leader change (old_hwnd, new_hwnd)
        all_in_combat: Émis quand toutes les instances sont en combat
        turn_changed: Émis quand le tour passe à l'initiative suivante (hwnd, initiative)
        combat_active_started: Émis quand le combat actif commence pour une fenêtre
    """
    
    leader_switched = pyqtSignal(int, int)  # old_hwnd, new_hwnd
    all_in_combat = pyqtSignal()
    turn_changed = pyqtSignal(int, int)  # hwnd, initiative
    combat_active_started = pyqtSignal(int)  # hwnd
    
    def __init__(self, window_manager: 'WindowManager', map_detector: 'MapDetector', parent=None):
        super().__init__(parent)
        self._window_manager = window_manager
        self._map_detector = map_detector
        
        # État
        self._enabled = False
        self._auto_join_combat = False  # Option entrée auto en combat
        self._already_switched_leaders: Set[int] = set()  # Leaders qui ont déjà été switchés
        self._already_auto_joined: Set[int] = set()  # Fenêtres qui ont déjà reçu le clic auto join
        self._current_initiative_turn: int = 0  # Initiative actuelle (0 = pas de tour en cours)
        self._combat_active_windows: Set[int] = set()  # Fenêtres en combat actif (déjà gérées)
        self._original_leader_hwnd: Optional[int] = None  # Leader original avant le combat
        
        # Timer pour le scan auto join en boucle
        self._auto_join_timer: Optional[QTimer] = None
        self._auto_join_leader_hwnd: Optional[int] = None  # hwnd du leader pour le scan
        self._auto_join_scan_count: int = 0  # Compteur de scans
        self._auto_join_max_scans: int = 120  # Max 120 scans = 30 secondes à 250ms
        
        # Connecte les signaux
        self._map_detector.status_updated.connect(self._on_status_updated)
        self._map_detector.fin_combat_detected.connect(self._on_fin_combat_detected)
    
    @property
    def is_enabled(self) -> bool:
        """Le switch automatique est-il activé"""
        return self._enabled
    
    @property
    def current_initiative(self) -> int:
        """Retourne l'initiative du tour actuel"""
        return self._current_initiative_turn
    
    @property
    def auto_join_combat(self) -> bool:
        """L'entrée automatique en combat est-elle activée"""
        return self._auto_join_combat
    
    @auto_join_combat.setter
    def auto_join_combat(self, value: bool) -> None:
        """Active/désactive l'entrée automatique en combat"""
        self._auto_join_combat = value
        if not value:
            self._already_auto_joined.clear()
            self._stop_auto_join_timer()
        status = "✅ ACTIVÉE" if value else "❌ DÉSACTIVÉE"
        print(f"[AUTO JOIN] Entrée automatique en combat: {status}")
        if value:
            print(f"[AUTO JOIN] L'image 'combat_auto.png' sera cherchée sur les autres fenêtres")
    
    def enable(self) -> None:
        """Active le switch automatique du leader"""
        if self._enabled:
            return
        
        self._enabled = True
        self._already_switched_leaders.clear()
        self._already_auto_joined.clear()
        self._current_initiative_turn = 0
        self._combat_active_windows.clear()
        
        # Sauvegarde le leader original
        current_leader = self._window_manager.leader
        self._original_leader_hwnd = current_leader.hwnd if current_leader else None
        
        print(f"[CombatLeaderManager] Switch automatique activé (leader original: {self._original_leader_hwnd})")
    
    def disable(self) -> None:
        """Désactive le switch automatique du leader"""
        if not self._enabled:
            return
        
        self._enabled = False
        self._already_switched_leaders.clear()
        self._already_auto_joined.clear()
        self._current_initiative_turn = 0
        self._combat_active_windows.clear()
        self._stop_auto_join_timer()
        print("[CombatLeaderManager] Switch automatique désactivé")
    
    def _on_status_updated(self, hwnd: int, status_str: str) -> None:
        """Appelé quand le statut d'une fenêtre change"""
        if not self._enabled:
            return
        
        current_leader = self._window_manager.leader
        
        # Gestion du combat actif (tour de jeu)
        if "Tour actif" in status_str:
            self._handle_combat_active(hwnd)
            return
        
        # Gestion du combat normal / préparation
        if not current_leader:
            return
        
        if hwnd != current_leader.hwnd:
            return
        
        # Si le leader vient d'entrer en combat ET qu'on n'a pas déjà switché pour ce leader
        if "Combat" in status_str and hwnd not in self._already_switched_leaders:
            print(f"[CombatLeaderManager] Leader {current_leader.display_name} en combat!")
            self._handle_leader_in_combat()
    
    def _handle_combat_active(self, hwnd: int) -> None:
        """Gère le passage en combat actif (tour de jeu)"""
        # Vérifie si on a déjà traité cette fenêtre pour le combat actif
        if hwnd in self._combat_active_windows:
            return
        
        self._combat_active_windows.add(hwnd)
        
        window = self._window_manager.get_window(hwnd)
        if not window:
            return
        
        print(f"[CombatLeaderManager] Combat actif détecté: {window.display_name}")
        self.combat_active_started.emit(hwnd)
        
        # Switch vers la fenêtre avec la plus faible initiative
        self._switch_to_lowest_initiative()
    
    def _switch_to_lowest_initiative(self) -> None:
        """Switch le focus vers la fenêtre avec la plus faible initiative (1)"""
        # Trouve les fenêtres triées par initiative
        windows_by_init = self._window_manager.get_windows_by_initiative()
        
        if not windows_by_init:
            print("[CombatLeaderManager] Aucune fenêtre avec initiative définie")
            return
        
        # La première fenêtre a l'initiative la plus basse
        target_window = windows_by_init[0]
        current_leader = self._window_manager.leader
        
        if current_leader and target_window.hwnd != current_leader.hwnd:
            old_hwnd = current_leader.hwnd
            self._window_manager.set_leader(target_window)
            self._window_manager.bring_to_front(target_window)
            self._current_initiative_turn = target_window.initiative
            
            print(f"[CombatLeaderManager] Switch initiative: {current_leader.display_name} -> {target_window.display_name} (init={target_window.initiative})")
            self.leader_switched.emit(old_hwnd, target_window.hwnd)
            self.turn_changed.emit(target_window.hwnd, target_window.initiative)
        else:
            # Le leader actuel a déjà la plus basse initiative
            self._current_initiative_turn = target_window.initiative if target_window else 0
            if target_window:
                self._window_manager.bring_to_front(target_window)
                self.turn_changed.emit(target_window.hwnd, target_window.initiative)
    
    def on_passe_tour_clicked(self, hwnd: int) -> None:
        """
        Appelé quand on clique sur le bouton 'passe tour'
        Switch vers l'initiative suivante après un délai de 0.5s
        """
        if not self._enabled:
            return
        
        print(f"[CombatLeaderManager] Passe tour cliqué (hwnd={hwnd}) - délai 0.3s...")
        
        # Délai de 300ms avant le changement de focus
        QTimer.singleShot(300, self._switch_to_next_initiative)
    
    def _switch_to_next_initiative(self) -> None:
        """Switch le focus vers l'initiative suivante"""
        # Trouve les fenêtres triées par initiative
        windows_by_init = self._window_manager.get_windows_by_initiative()
        
        if not windows_by_init:
            print("[CombatLeaderManager] Aucune fenêtre avec initiative définie")
            return
        
        # Trouve l'index de l'initiative actuelle
        current_idx = -1
        for i, window in enumerate(windows_by_init):
            if window.initiative == self._current_initiative_turn:
                current_idx = i
                break
        
        # Passe à l'initiative suivante (boucle au début si fin de liste)
        next_idx = (current_idx + 1) % len(windows_by_init)
        target_window = windows_by_init[next_idx]
        current_leader = self._window_manager.leader
        
        if current_leader:
            old_hwnd = current_leader.hwnd
        else:
            old_hwnd = 0
        
        self._window_manager.set_leader(target_window)
        self._window_manager.bring_to_front(target_window)
        self._current_initiative_turn = target_window.initiative
        
        print(f"[CombatLeaderManager] Prochain tour: {target_window.display_name} (init={target_window.initiative})")
        self.leader_switched.emit(old_hwnd, target_window.hwnd)
        self.turn_changed.emit(target_window.hwnd, target_window.initiative)
    
    def _handle_leader_in_combat(self) -> None:
        """Gère le cas où le leader entre en combat - UN SEUL SWITCH"""
        current_leader = self._window_manager.leader
        if not current_leader:
            return
        
        # Marque ce leader comme déjà traité
        self._already_switched_leaders.add(current_leader.hwnd)
        
        # Si l'entrée auto en combat est activée, on reste sur le leader
        # et on clique automatiquement sur les autres fenêtres (pas de switch)
        if self._auto_join_combat:
            self._auto_join_other_windows(current_leader.hwnd)
            print(f"[AUTO JOIN] Mode auto activé - on reste sur {current_leader.display_name}")
            return  # PAS de switch de focus
        
        # MODE MANUEL : switch vers une autre fenêtre pour cliquer manuellement
        
        # Vérifie d'abord si toutes les instances sont en combat
        if self._are_all_in_combat():
            print("[CombatLeaderManager] Toutes les instances sont en combat!")
            self.all_in_combat.emit()
            return
        
        # Cherche la prochaine instance qui n'est PAS en combat
        next_leader = self._find_next_available_leader()
        
        if next_leader:
            # Passe au leader suivant (UNE SEULE FOIS)
            old_hwnd = current_leader.hwnd
            self._window_manager.set_leader(next_leader)
            self.leader_switched.emit(old_hwnd, next_leader.hwnd)
            print(f"[CombatLeaderManager] Switch: {current_leader.display_name} -> {next_leader.display_name}")
            
            # Met la nouvelle fenêtre leader au premier plan
            self._window_manager.bring_to_front(next_leader)
        else:
            # Toutes les instances sont en combat
            print("[CombatLeaderManager] Toutes les instances sont en combat!")
            self.all_in_combat.emit()
    
    def _auto_join_other_windows(self, leader_hwnd: int) -> None:
        """
        Démarre le scan en boucle pour chercher combat_auto.png sur les autres fenêtres
        
        Args:
            leader_hwnd: hwnd du leader actuel (à exclure)
        """
        # Arrête le timer précédent s'il existe
        self._stop_auto_join_timer()
        
        # Initialise le scan
        self._auto_join_leader_hwnd = leader_hwnd
        self._auto_join_scan_count = 0
        
        active_windows = self._window_manager.active_windows
        windows_to_scan = [w for w in active_windows if w.hwnd != leader_hwnd]
        
        print(f"[AUTO JOIN] === Démarrage du scan sur {len(windows_to_scan)} fenêtre(s) ===")
        print(f"[AUTO JOIN] Scan toutes les 250ms pendant max 30 secondes")
        
        # Crée et démarre le timer
        self._auto_join_timer = QTimer(self)
        self._auto_join_timer.timeout.connect(self._auto_join_scan_tick)
        self._auto_join_timer.start(250)  # 250ms
        
        # Fait un premier scan immédiat
        self._auto_join_scan_tick()
    
    def _auto_join_scan_tick(self) -> None:
        """Tick du timer - scan les fenêtres pour combat_auto.png"""
        self._auto_join_scan_count += 1
        
        # Vérifie si on a atteint la limite
        if self._auto_join_scan_count > self._auto_join_max_scans:
            print(f"[AUTO JOIN] ⏱️ Timeout - arrêt du scan après {self._auto_join_max_scans * 250 / 1000:.1f}s")
            self._stop_auto_join_timer()
            return
        
        active_windows = self._window_manager.active_windows
        windows_to_scan = [w for w in active_windows 
                          if w.hwnd != self._auto_join_leader_hwnd 
                          and w.hwnd not in self._already_auto_joined]
        
        # Si toutes les fenêtres ont été traitées, arrête le timer
        if not windows_to_scan:
            print(f"[AUTO JOIN] ✅ Toutes les fenêtres ont rejoint le combat!")
            self._stop_auto_join_timer()
            return
        
        # Scan les fenêtres restantes
        for window in windows_to_scan:
            if click_combat_auto_on_window(window.hwnd):
                self._already_auto_joined.add(window.hwnd)
                print(f"[AUTO JOIN] ✅ {window.display_name} - entrée en combat!")
    
    def _stop_auto_join_timer(self) -> None:
        """Arrête le timer de scan auto join"""
        if self._auto_join_timer:
            self._auto_join_timer.stop()
            self._auto_join_timer.deleteLater()
            self._auto_join_timer = None
            self._auto_join_leader_hwnd = None
    
    def _find_next_available_leader(self) -> Optional['WindowInfo']:
        """
        Trouve la prochaine instance qui n'est pas en combat
        
        Returns:
            WindowInfo de la prochaine instance disponible ou None si toutes en combat
        """
        active_windows = self._window_manager.active_windows
        current_leader = self._window_manager.leader
        
        if not active_windows or not current_leader:
            return None
        
        # Trouve l'index du leader actuel
        try:
            current_idx = active_windows.index(current_leader)
        except ValueError:
            current_idx = 0
        
        # Parcourt les fenêtres en commençant après le leader actuel
        for i in range(1, len(active_windows)):
            idx = (current_idx + i) % len(active_windows)
            window = active_windows[idx]
            
            # Vérifie si cette fenêtre n'est pas en combat
            status = self._map_detector._statuses.get(window.hwnd)
            
            if status not in (GameStatus.IN_COMBAT, GameStatus.IN_COMBAT_PREPARATION, GameStatus.IN_COMBAT_ACTIVE):
                return window
        
        # Aucune fenêtre disponible (toutes en combat)
        return None
    
    def _are_all_in_combat(self) -> bool:
        """Vérifie si toutes les instances actives sont en combat"""
        active_windows = self._window_manager.active_windows
        
        if not active_windows:
            return False
        
        for window in active_windows:
            status = self._map_detector._statuses.get(window.hwnd)
            if status not in (GameStatus.IN_COMBAT, GameStatus.IN_COMBAT_PREPARATION, GameStatus.IN_COMBAT_ACTIVE):
                return False
        
        return True
    
    def is_any_in_combat_active(self) -> bool:
        """Vérifie si au moins une fenêtre est en combat actif"""
        active_windows = self._window_manager.active_windows
        
        for window in active_windows:
            status = self._map_detector._statuses.get(window.hwnd)
            if status == GameStatus.IN_COMBAT_ACTIVE:
                return True
        
        return False
    
    def reset(self) -> None:
        """Réinitialise l'état (à appeler quand les combats sont terminés)"""
        self._already_switched_leaders.clear()
        self._already_auto_joined.clear()
        self._current_initiative_turn = 0
        self._combat_active_windows.clear()
        self._stop_auto_join_timer()
        print("[CombatLeaderManager] État réinitialisé")
    
    def _on_fin_combat_detected(self, hwnd: int) -> None:
        """
        Appelé quand la fin de combat est détectée sur une fenêtre
        Remet le focus sur le leader original
        """
        if not self._enabled:
            return
        
        print(f"[CombatLeaderManager] Fin de combat détectée (hwnd={hwnd})")
        
        # Remet le focus sur le leader original
        if self._original_leader_hwnd:
            original_window = self._window_manager.get_window(self._original_leader_hwnd)
            if original_window:
                current_leader = self._window_manager.leader
                if current_leader and current_leader.hwnd != self._original_leader_hwnd:
                    old_hwnd = current_leader.hwnd
                    self._window_manager.set_leader(original_window)
                    self._window_manager.bring_to_front(original_window)
                    
                    print(f"[CombatLeaderManager] Retour au leader original: {original_window.display_name}")
                    self.leader_switched.emit(old_hwnd, original_window.hwnd)
        
        # Reset l'état pour le prochain combat
        self.reset()
