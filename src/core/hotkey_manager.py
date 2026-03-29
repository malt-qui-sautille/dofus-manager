"""
Gestionnaire de raccourcis clavier globaux
"""

from typing import Optional, Callable, Dict
from PyQt6.QtCore import QObject, pyqtSignal, QThread

try:
    from pynput import keyboard
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False


class KeyboardListenerThread(QThread):
    """Thread séparé pour l'écoute du clavier"""
    
    key_pressed = pyqtSignal(str)  # Nom de la touche
    listener_error = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._listener: Optional[keyboard.Listener] = None
        self._running = False
    
    def run(self) -> None:
        """Démarre l'écoute du clavier"""
        if not PYNPUT_AVAILABLE:
            self.listener_error.emit("pynput n'est pas installé")
            return
        
        self._running = True
        
        try:
            self._listener = keyboard.Listener(
                on_press=self._on_press
            )
            self._listener.start()
            self._listener.join()
        except Exception as e:
            self.listener_error.emit(str(e))
    
    def _on_press(self, key) -> None:
        """Callback pour les touches pressées"""
        if not self._running:
            return
        
        try:
            # Convertit la touche en string
            if hasattr(key, 'char') and key.char:
                key_name = key.char.upper()
            elif hasattr(key, 'name'):
                key_name = key.name.upper()
            else:
                key_name = str(key).upper()
            
            # Normalise les noms
            key_name = key_name.replace('KEY.', '')
            
            self.key_pressed.emit(key_name)
            
        except Exception:
            pass
    
    def stop(self) -> None:
        """Arrête l'écoute"""
        self._running = False
        if self._listener:
            self._listener.stop()
        self.quit()
        self.wait(1000)


class HotkeyManager(QObject):
    """
    Gestionnaire de raccourcis clavier globaux
    
    Permet d'enregistrer des callbacks pour des touches spécifiques.
    
    Signals:
        hotkey_triggered: Émis quand un raccourci est activé (action_name)
        listener_started: Émis quand l'écoute démarre
        listener_stopped: Émis quand l'écoute s'arrête
        recording_key: Émis pendant l'enregistrement d'une touche (key_name)
    """
    
    hotkey_triggered = pyqtSignal(str)  # action_name
    listener_started = pyqtSignal()
    listener_stopped = pyqtSignal()
    recording_key = pyqtSignal(str)
    
    # Actions prédéfinies
    ACTION_TOGGLE_SYNC = 'toggle_sync'
    ACTION_NEXT_WINDOW = 'next_window'
    ACTION_CHANGE_LEADER = 'change_leader'
    ACTION_PANIC_STOP = 'panic_stop'
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._listener_thread: Optional[KeyboardListenerThread] = None
        self._enabled = False
        
        # Mapping touche -> action
        self._hotkeys: Dict[str, str] = {
            'F9': self.ACTION_TOGGLE_SYNC,
            'F10': self.ACTION_NEXT_WINDOW,
            'F11': self.ACTION_CHANGE_LEADER,
            'F12': self.ACTION_PANIC_STOP
        }
        
        # Callbacks pour les actions
        self._callbacks: Dict[str, Callable] = {}
        
        # Mode enregistrement
        self._recording = False
        self._recording_action: Optional[str] = None
    
    @property
    def is_listening(self) -> bool:
        """L'écoute est-elle active"""
        return self._enabled
    
    @property
    def hotkeys(self) -> Dict[str, str]:
        """Mapping actuel touche -> action"""
        return self._hotkeys.copy()
    
    def start(self) -> bool:
        """
        Démarre l'écoute des raccourcis
        
        Returns:
            True si démarré avec succès
        """
        if not PYNPUT_AVAILABLE:
            return False
        
        if self._enabled:
            return True
        
        self._listener_thread = KeyboardListenerThread(self)
        self._listener_thread.key_pressed.connect(self._on_key_pressed)
        self._listener_thread.listener_error.connect(self._on_error)
        self._listener_thread.start()
        
        self._enabled = True
        self.listener_started.emit()
        return True
    
    def stop(self) -> None:
        """Arrête l'écoute des raccourcis"""
        if not self._enabled:
            return
        
        self._enabled = False
        self._recording = False
        
        if self._listener_thread:
            self._listener_thread.stop()
            self._listener_thread = None
        
        self.listener_stopped.emit()
    
    def set_hotkey(self, key: str, action: str) -> None:
        """
        Définit un raccourci pour une action
        
        Args:
            key: Nom de la touche (ex: 'F9', 'A', 'CTRL')
            action: Nom de l'action
        """
        # Retire l'ancien mapping pour cette action
        old_keys = [k for k, v in self._hotkeys.items() if v == action]
        for old_key in old_keys:
            del self._hotkeys[old_key]
        
        # Ajoute le nouveau
        self._hotkeys[key.upper()] = action
    
    def get_key_for_action(self, action: str) -> Optional[str]:
        """Récupère la touche assignée à une action"""
        for key, act in self._hotkeys.items():
            if act == action:
                return key
        return None
    
    def register_callback(self, action: str, callback: Callable) -> None:
        """
        Enregistre un callback pour une action
        
        Args:
            action: Nom de l'action
            callback: Fonction à appeler (sans arguments)
        """
        self._callbacks[action] = callback
    
    def unregister_callback(self, action: str) -> None:
        """Supprime le callback d'une action"""
        if action in self._callbacks:
            del self._callbacks[action]
    
    def start_recording(self, action: str) -> None:
        """
        Démarre l'enregistrement d'une nouvelle touche pour une action
        
        La prochaine touche pressée sera assignée à cette action
        """
        self._recording = True
        self._recording_action = action
    
    def stop_recording(self) -> None:
        """Arrête l'enregistrement"""
        self._recording = False
        self._recording_action = None
    
    def _on_key_pressed(self, key_name: str) -> None:
        """Callback quand une touche est pressée"""
        if not self._enabled:
            return
        
        # Mode enregistrement
        if self._recording and self._recording_action:
            self.set_hotkey(key_name, self._recording_action)
            self._recording = False
            self._recording_action = None
            self.recording_key.emit(key_name)
            return
        
        # Mode normal - vérifie si c'est un raccourci
        if key_name in self._hotkeys:
            action = self._hotkeys[key_name]
            print(f"Hotkey détecté: {key_name} -> {action}")
            
            # Appelle le callback si défini
            if action in self._callbacks:
                try:
                    print(f"Exécution callback pour: {action}")
                    self._callbacks[action]()
                except Exception as e:
                    print(f"Hotkey callback error: {e}")
            else:
                print(f"Pas de callback pour: {action}")
            
            # Émet le signal
            self.hotkey_triggered.emit(action)
    
    def _on_error(self, error: str) -> None:
        """Callback en cas d'erreur"""
        self._enabled = False
        self.listener_stopped.emit()
    
    def load_config(self, hotkeys_dict: Dict[str, str]) -> None:
        """
        Charge la configuration depuis un dictionnaire
        
        Args:
            hotkeys_dict: Dict action -> touche
        """
        self._hotkeys.clear()
        for action, key in hotkeys_dict.items():
            self._hotkeys[key.upper()] = action
    
    def save_config(self) -> Dict[str, str]:
        """
        Sauvegarde la configuration
        
        Returns:
            Dict action -> touche
        """
        result = {}
        for key, action in self._hotkeys.items():
            result[action] = key
        return result
    
    def get_all_actions(self) -> list[str]:
        """Retourne la liste de toutes les actions configurables"""
        return [
            self.ACTION_TOGGLE_SYNC,
            self.ACTION_NEXT_WINDOW,
            self.ACTION_CHANGE_LEADER,
            self.ACTION_PANIC_STOP
        ]

