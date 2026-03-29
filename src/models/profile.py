"""
Modèle de données pour les profils utilisateur
"""

from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path
import json
import os

from .zone import Zone, ZoneType, DEFAULT_COMBAT_ZONES, DEFAULT_EXCLUDED_ZONES


DOFUS_CLASSES = [
    "Iop", "Cra", "Ecaflip", "Eniripsa", "Osamodas",
    "Sacrieur", "Sadida", "Sram", "Xélor", "Féca",
    "Pandawa", "Enutrof",
]


@dataclass
class TeamMember:
    """Un membre de la team (personnage) avec sa config sauvegardée"""
    name: str
    initiative: int = 0
    class_name: str = ""
    group: str = "NONE"
    
    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'initiative': self.initiative,
            'class_name': self.class_name,
            'group': self.group,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'TeamMember':
        return cls(
            name=data.get('name', ''),
            initiative=data.get('initiative', 0),
            class_name=data.get('class_name', ''),
            group=data.get('group', 'NONE'),
        )


@dataclass
class HotkeyConfig:
    """Configuration des raccourcis clavier"""
    toggle_sync: str = "F9"
    next_window: str = "F10"
    change_leader: str = "F11"
    panic_stop: str = "F12"
    
    def to_dict(self) -> dict:
        return {
            'toggle_sync': self.toggle_sync,
            'next_window': self.next_window,
            'change_leader': self.change_leader,
            'panic_stop': self.panic_stop
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'HotkeyConfig':
        return cls(
            toggle_sync=data.get('toggle_sync', 'F9'),
            next_window=data.get('next_window', 'F10'),
            change_leader=data.get('change_leader', 'F11'),
            panic_stop=data.get('panic_stop', 'F12')
        )


@dataclass
class SyncConfig:
    """Configuration de la synchronisation"""
    delay_min: int = 10        # Délai minimum entre injections (ms)
    delay_max: int = 40        # Délai maximum entre injections (ms)
    use_random_delay: bool = True
    sync_left_click: bool = True
    sync_right_click: bool = True
    combat_mode: bool = False
    whitelist_mode: bool = False  # True = seules zones autorisées, False = tout sauf exclues
    show_window_thumbnails: bool = True  # Miniatures fenetre dans l'overlay compact
    
    def to_dict(self) -> dict:
        return {
            'delay_min': self.delay_min,
            'delay_max': self.delay_max,
            'use_random_delay': self.use_random_delay,
            'sync_left_click': self.sync_left_click,
            'sync_right_click': self.sync_right_click,
            'combat_mode': self.combat_mode,
            'whitelist_mode': self.whitelist_mode,
            'show_window_thumbnails': self.show_window_thumbnails,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'SyncConfig':
        return cls(
            delay_min=data.get('delay_min', 10),
            delay_max=data.get('delay_max', 40),
            use_random_delay=data.get('use_random_delay', True),
            sync_left_click=data.get('sync_left_click', True),
            sync_right_click=data.get('sync_right_click', True),
            combat_mode=data.get('combat_mode', False),
            whitelist_mode=data.get('whitelist_mode', False),
            show_window_thumbnails=data.get('show_window_thumbnails', True),
        )


@dataclass
class Profile:
    """
    Profil utilisateur complet
    
    Contient toutes les configurations : zones, raccourcis, paramètres de synchro,
    et la composition de la team (personnages avec initiative et classe).
    """
    name: str
    description: str = ""
    zones: list[Zone] = field(default_factory=list)
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    sync_config: SyncConfig = field(default_factory=SyncConfig)
    window_positions: dict = field(default_factory=dict)
    team_members: list[TeamMember] = field(default_factory=list)
    
    def add_zone(self, zone: Zone) -> None:
        """Ajoute une zone au profil"""
        self.zones.append(zone)
    
    def remove_zone(self, zone_name: str) -> bool:
        """Supprime une zone par son nom"""
        for i, zone in enumerate(self.zones):
            if zone.name == zone_name:
                del self.zones[i]
                return True
        return False
    
    def get_excluded_zones(self) -> list[Zone]:
        """Retourne les zones exclues actives"""
        return [z for z in self.zones if z.is_excluded() and z.enabled]
    
    def get_allowed_zones(self) -> list[Zone]:
        """Retourne les zones autorisées actives"""
        return [z for z in self.zones if z.is_allowed() and z.enabled]
    
    def get_combat_zones(self) -> list[Zone]:
        """Retourne les zones de combat actives"""
        return [z for z in self.zones if z.is_combat_zone() and z.enabled]
    
    def get_team_member(self, char_name: str) -> Optional[TeamMember]:
        """Trouve un membre de la team par nom (insensible à la casse)"""
        lower = char_name.lower()
        for m in self.team_members:
            if m.name.lower() == lower:
                return m
        return None
    
    def to_dict(self) -> dict:
        """Sérialise en dictionnaire pour JSON"""
        return {
            'name': self.name,
            'description': self.description,
            'zones': [z.to_dict() for z in self.zones],
            'hotkeys': self.hotkeys.to_dict(),
            'sync_config': self.sync_config.to_dict(),
            'window_positions': self.window_positions,
            'team_members': [m.to_dict() for m in self.team_members],
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Profile':
        """Désérialise depuis un dictionnaire"""
        zones = [Zone.from_dict(z) for z in data.get('zones', [])]
        team = [TeamMember.from_dict(m) for m in data.get('team_members', [])]
        return cls(
            name=data['name'],
            description=data.get('description', ''),
            zones=zones,
            hotkeys=HotkeyConfig.from_dict(data.get('hotkeys', {})),
            sync_config=SyncConfig.from_dict(data.get('sync_config', {})),
            window_positions=data.get('window_positions', {}),
            team_members=team,
        )
    
    def save(self, filepath: Path) -> None:
        """Sauvegarde le profil dans un fichier JSON"""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
    
    @classmethod
    def load(cls, filepath: Path) -> 'Profile':
        """Charge un profil depuis un fichier JSON"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.from_dict(data)
    
    def __repr__(self) -> str:
        return f"Profile(name='{self.name}', zones={len(self.zones)})"


# Profils prédéfinis

def create_default_profile() -> Profile:
    """Crée le profil par défaut"""
    return Profile(
        name="Défaut",
        description="Profil par défaut avec zones standard",
        zones=DEFAULT_EXCLUDED_ZONES.copy()
    )


def create_pvm_profile() -> Profile:
    """Crée le profil PvM (farming)"""
    return Profile(
        name="PvM",
        description="Profil optimisé pour le farming PvM",
        zones=DEFAULT_EXCLUDED_ZONES.copy(),
        sync_config=SyncConfig(
            delay_min=15,
            delay_max=50,
            use_random_delay=True
        )
    )


def create_combat_profile() -> Profile:
    """Crée le profil Combat"""
    profile = Profile(
        name="Combat",
        description="Profil pour les combats - synchronise uniquement barre de sorts et fin de tour",
        zones=DEFAULT_COMBAT_ZONES.copy(),
        sync_config=SyncConfig(
            combat_mode=True,
            whitelist_mode=True,
            delay_min=20,
            delay_max=60
        )
    )
    return profile


def create_bank_profile() -> Profile:
    """Crée le profil Banque"""
    return Profile(
        name="Banque",
        description="Profil pour les opérations bancaires",
        zones=[
            Zone(
                name="Zone banque",
                x=100,
                y=100,
                width=600,
                height=400,
                zone_type=ZoneType.ALLOWED,
                color="#00ff00"
            )
        ],
        sync_config=SyncConfig(
            whitelist_mode=True,
            delay_min=30,
            delay_max=80
        )
    )


class ProfileManager:
    """Gestionnaire de profils"""
    
    def __init__(self, profiles_dir: Path):
        self.profiles_dir = profiles_dir
        self.profiles: dict[str, Profile] = {}
        self.current_profile: Optional[Profile] = None
        
    def initialize(self) -> None:
        """Initialise le gestionnaire et crée les profils par défaut si nécessaire"""
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        
        # Crée les profils par défaut s'ils n'existent pas
        default_profiles = {
            'default': create_default_profile(),
            'pvm': create_pvm_profile(),
            'combat': create_combat_profile(),
            'bank': create_bank_profile()
        }
        
        for filename, profile in default_profiles.items():
            filepath = self.profiles_dir / f"{filename}.json"
            if not filepath.exists():
                profile.save(filepath)
        
        # Charge tous les profils
        self.load_all()
        
        # Sélectionne le profil par défaut
        if 'Défaut' in self.profiles:
            self.current_profile = self.profiles['Défaut']
    
    def load_all(self) -> None:
        """Charge tous les profils depuis le dossier"""
        self.profiles.clear()
        for filepath in self.profiles_dir.glob("*.json"):
            try:
                profile = Profile.load(filepath)
                self.profiles[profile.name] = profile
            except Exception as e:
                print(f"Erreur chargement profil {filepath}: {e}")
    
    def save_profile(self, profile: Profile) -> None:
        """Sauvegarde un profil"""
        # Nom de fichier sécurisé
        safe_name = "".join(c for c in profile.name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.lower().replace(' ', '_')
        filepath = self.profiles_dir / f"{safe_name}.json"
        profile.save(filepath)
        self.profiles[profile.name] = profile
    
    def delete_profile(self, profile_name: str) -> bool:
        """Supprime un profil"""
        if profile_name not in self.profiles:
            return False
        
        # Ne pas supprimer les profils par défaut
        if profile_name in ('Défaut', 'PvM', 'Combat', 'Banque'):
            return False
        
        profile = self.profiles[profile_name]
        safe_name = "".join(c for c in profile.name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.lower().replace(' ', '_')
        filepath = self.profiles_dir / f"{safe_name}.json"
        
        try:
            filepath.unlink()
            del self.profiles[profile_name]
            return True
        except Exception:
            return False
    
    def set_current(self, profile_name: str) -> bool:
        """Définit le profil courant"""
        if profile_name in self.profiles:
            self.current_profile = self.profiles[profile_name]
            return True
        return False
    
    def get_profile_names(self) -> list[str]:
        """Retourne la liste des noms de profils"""
        return list(self.profiles.keys())

