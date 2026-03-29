"""
Gestionnaire de configuration de l'application
"""

import json
import os
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field

from .constants import (
    APP_NAME, CONFIG_FILENAME, PROFILES_FOLDER, 
    DEFAULT_DELAY_MIN, DEFAULT_DELAY_MAX
)


@dataclass
class AppConfig:
    """Configuration globale de l'application"""
    version: str = "1.0"
    portable_mode: bool = False
    language: str = "fr"
    
    # Synchronisation
    sync_delay_min: int = DEFAULT_DELAY_MIN
    sync_delay_max: int = DEFAULT_DELAY_MAX
    
    # Raccourcis
    hotkeys: dict = field(default_factory=lambda: {
        'toggle_sync': 'F9',
        'next_window': 'F10',
        'change_leader': 'F11',
        'panic_stop': 'F12'
    })
    
    # État
    last_profile: str = "default"
    auto_scan: bool = True
    show_overlay: bool = False
    minimize_to_tray: bool = True
    
    # Interface
    window_width: int = 900
    window_height: int = 700
    window_x: int = -1  # -1 = centré
    window_y: int = -1

    # Expérimental - Détection carte via MITM
    use_mitm_map: bool = False
    mitm_port: int = 5555

    # Détection Frida (fritm) - intercepte le trafic Dofus au niveau socket
    use_fritm_map: bool = False
    fritm_port: int = 5555
    dofus_path: str = ""  # Chemin Dofus.exe pour mode spawn
    fritm_mode: str = "attach"  # "attach" | "spawn"

    def to_dict(self) -> dict:
        """Convertit en dictionnaire"""
        return {
            'version': self.version,
            'portable_mode': self.portable_mode,
            'language': self.language,
            'sync_delay_min': self.sync_delay_min,
            'sync_delay_max': self.sync_delay_max,
            'hotkeys': self.hotkeys,
            'last_profile': self.last_profile,
            'auto_scan': self.auto_scan,
            'show_overlay': self.show_overlay,
            'minimize_to_tray': self.minimize_to_tray,
            'window_width': self.window_width,
            'window_height': self.window_height,
            'window_x': self.window_x,
            'window_y': self.window_y,
            'use_mitm_map': self.use_mitm_map,
            'mitm_port': self.mitm_port,
            'use_fritm_map': self.use_fritm_map,
            'fritm_port': self.fritm_port,
            'dofus_path': self.dofus_path,
            'fritm_mode': self.fritm_mode
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AppConfig':
        """Crée depuis un dictionnaire"""
        return cls(
            version=data.get('version', '1.0'),
            portable_mode=data.get('portable_mode', False),
            language=data.get('language', 'fr'),
            sync_delay_min=data.get('sync_delay_min', DEFAULT_DELAY_MIN),
            sync_delay_max=data.get('sync_delay_max', DEFAULT_DELAY_MAX),
            hotkeys=data.get('hotkeys', {
                'toggle_sync': 'F9',
                'next_window': 'F10', 
                'change_leader': 'F11',
                'panic_stop': 'F12'
            }),
            last_profile=data.get('last_profile', 'default'),
            auto_scan=data.get('auto_scan', True),
            show_overlay=data.get('show_overlay', False),
            minimize_to_tray=data.get('minimize_to_tray', True),
            window_width=data.get('window_width', 900),
            window_height=data.get('window_height', 700),
            window_x=data.get('window_x', -1),
            window_y=data.get('window_y', -1),
            use_mitm_map=data.get('use_mitm_map', False),
            mitm_port=data.get('mitm_port', 5555),
            use_fritm_map=data.get('use_fritm_map', False),
            fritm_port=data.get('fritm_port', 5555),
            dofus_path=data.get('dofus_path', ''),
            fritm_mode=data.get('fritm_mode', 'attach')
        )


class ConfigManager:
    """
    Gestionnaire de configuration
    
    Gère le chargement/sauvegarde de la configuration et
    détermine le mode (portable ou AppData)
    """
    
    _instance: Optional['ConfigManager'] = None
    
    def __new__(cls):
        """Singleton pattern"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.config = AppConfig()
        self._config_path: Optional[Path] = None
        self._base_path: Optional[Path] = None
        
    def initialize(self, app_dir: Optional[Path] = None) -> None:
        """
        Initialise le gestionnaire de configuration
        
        Args:
            app_dir: Répertoire de l'application (pour mode portable)
        """
        if app_dir is None:
            from .paths import get_app_dir
            app_dir = get_app_dir()
        
        # Vérifie si on est en mode portable (config à côté de l'exe)
        portable_config = app_dir / "config" / CONFIG_FILENAME
        
        if portable_config.exists():
            # Mode portable
            self._base_path = app_dir / "config"
            self.config.portable_mode = True
        else:
            # Mode standard (AppData)
            appdata = Path(os.environ.get('APPDATA', ''))
            if appdata.exists():
                self._base_path = appdata / "DofusManager"
            else:
                # Fallback au répertoire de l'application
                self._base_path = app_dir / "config"
        
        # Crée le dossier si nécessaire
        self._base_path.mkdir(parents=True, exist_ok=True)
        self._config_path = self._base_path / CONFIG_FILENAME
        
        # Charge la configuration
        self.load()
    
    @property
    def base_path(self) -> Path:
        """Chemin de base pour les fichiers de config"""
        if self._base_path is None:
            self.initialize()
        return self._base_path
    
    @property
    def profiles_path(self) -> Path:
        """Chemin du dossier des profils"""
        return self.base_path / PROFILES_FOLDER
    
    @property
    def config_path(self) -> Path:
        """Chemin du fichier de configuration"""
        if self._config_path is None:
            self.initialize()
        return self._config_path
    
    def load(self) -> bool:
        """
        Charge la configuration depuis le fichier
        
        Returns:
            True si chargé avec succès, False sinon
        """
        try:
            if self._config_path and self._config_path.exists():
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.config = AppConfig.from_dict(data)
                return True
        except Exception as e:
            print(f"Erreur chargement config: {e}")
        
        # Configuration par défaut
        self.config = AppConfig()
        return False
    
    def save(self) -> bool:
        """
        Sauvegarde la configuration dans le fichier
        
        Returns:
            True si sauvegardé avec succès, False sinon
        """
        try:
            self._base_path.mkdir(parents=True, exist_ok=True)
            with open(self._config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config.to_dict(), f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"Erreur sauvegarde config: {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de configuration"""
        return getattr(self.config, key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Définit une valeur de configuration"""
        if hasattr(self.config, key):
            setattr(self.config, key, value)
    
    def set_portable_mode(self, enabled: bool, app_dir: Path) -> None:
        """
        Change le mode portable/standard
        
        Args:
            enabled: True pour mode portable
            app_dir: Répertoire de l'application
        """
        old_path = self._base_path
        
        if enabled:
            self._base_path = app_dir / "config"
        else:
            appdata = Path(os.environ.get('APPDATA', ''))
            self._base_path = appdata / "DofusManager"
        
        self._base_path.mkdir(parents=True, exist_ok=True)
        self._config_path = self._base_path / CONFIG_FILENAME
        self.config.portable_mode = enabled
        
        # Sauvegarde dans le nouveau chemin
        self.save()
    
    def reset(self) -> None:
        """Réinitialise la configuration par défaut"""
        self.config = AppConfig()
        self.save()


# Instance globale
config_manager = ConfigManager()

