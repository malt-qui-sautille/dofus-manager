"""
Modèle de données pour les fenêtres Dofus Retro
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class WindowStatus(Enum):
    """Statut d'une fenêtre dans le système de synchronisation"""
    LEADER = auto()      # Fenêtre source des clics
    FOLLOWER = auto()    # Fenêtre qui reçoit les clics répliqués
    EXCLUDED = auto()    # Fenêtre ignorée


class GameStatus(Enum):
    """Statut du jeu (combat ou déplacement)"""
    UNKNOWN = auto()              # Statut inconnu
    IN_COMBAT = auto()            # En combat (générique)
    IN_COMBAT_PREPARATION = auto() # En combat (phase de préparation/placement)
    IN_COMBAT_ACTIVE = auto()     # En combat (phase active - tour de jeu)
    MOVING = auto()               # En déplacement (hors combat)


class WindowGroup(Enum):
    """Groupe de fenêtres pour synchronisation indépendante"""
    NONE = auto()
    GROUP_A = auto()
    GROUP_B = auto()
    GROUP_C = auto()


@dataclass
class WindowInfo:
    """
    Représente une fenêtre Dofus Retro détectée
    
    Attributes:
        hwnd: Handle Windows de la fenêtre
        title: Titre de la fenêtre
        x: Position X
        y: Position Y
        width: Largeur
        height: Hauteur
        status: Statut (Leader/Follower/Excluded)
        group: Groupe de synchronisation
        order: Ordre dans la liste (pour Z-order)
        is_valid: True si la fenêtre existe toujours
        map_coords: Coordonnées de carte (x, y) ou None
    """
    hwnd: int
    title: str
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    status: WindowStatus = WindowStatus.FOLLOWER
    group: WindowGroup = WindowGroup.NONE
    order: int = 0
    is_valid: bool = True
    map_coords: Optional[tuple[int, int]] = None
    game_status: GameStatus = GameStatus.UNKNOWN
    initiative: int = 0  # Ordre d'initiative en combat (0 = non défini, 1 = premier, etc.)
    class_name: str = ""
    soul_capture: bool = False
    
    @property
    def display_name(self) -> str:
        """Nom d'affichage court pour l'UI"""
        # Extrait le nom du personnage si présent
        if " - " in self.title:
            return self.title.split(" - ")[0]
        return self.title
    
    @property
    def map_coords_str(self) -> str:
        """Coordonnées de carte sous forme de string"""
        if self.map_coords:
            return f"[{self.map_coords[0]}, {self.map_coords[1]}]"
        return ""
    
    @property
    def game_status_str(self) -> str:
        """Statut du jeu sous forme de string"""
        status_map = {
            GameStatus.UNKNOWN: "",
            GameStatus.IN_COMBAT: "⚔️ Combat",
            GameStatus.IN_COMBAT_PREPARATION: "⚔️ Combat - Préparation",
            GameStatus.IN_COMBAT_ACTIVE: "⚔️ Combat - Tour actif",
            GameStatus.MOVING: "🚶 Déplacement"
        }
        return status_map.get(self.game_status, "")
    
    @property
    def size(self) -> tuple[int, int]:
        """Retourne (width, height)"""
        return (self.width, self.height)
    
    @property
    def position(self) -> tuple[int, int]:
        """Retourne (x, y)"""
        return (self.x, self.y)
    
    @property
    def rect(self) -> tuple[int, int, int, int]:
        """Retourne (x, y, width, height)"""
        return (self.x, self.y, self.width, self.height)
    
    @property
    def client_rect(self) -> tuple[int, int, int, int]:
        """Retourne le rectangle client (sans bordures)"""
        # Approximation des bordures Windows standard
        border_x = 8
        border_y = 31  # Titre + bordure
        return (
            self.x + border_x,
            self.y + border_y,
            self.width - (border_x * 2),
            self.height - border_y - border_x
        )
    
    def is_leader(self) -> bool:
        """Vérifie si cette fenêtre est le leader"""
        return self.status == WindowStatus.LEADER
    
    def is_follower(self) -> bool:
        """Vérifie si cette fenêtre est un follower"""
        return self.status == WindowStatus.FOLLOWER
    
    def is_excluded(self) -> bool:
        """Vérifie si cette fenêtre est exclue"""
        return self.status == WindowStatus.EXCLUDED
    
    def set_leader(self) -> None:
        """Définit cette fenêtre comme leader"""
        self.status = WindowStatus.LEADER
    
    def set_follower(self) -> None:
        """Définit cette fenêtre comme follower"""
        self.status = WindowStatus.FOLLOWER
    
    def set_excluded(self) -> None:
        """Exclut cette fenêtre de la synchronisation"""
        self.status = WindowStatus.EXCLUDED
    
    def to_dict(self) -> dict:
        """Sérialise en dictionnaire pour JSON"""
        return {
            'hwnd': self.hwnd,
            'title': self.title,
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height,
            'status': self.status.name,
            'group': self.group.name,
            'order': self.order,
            'initiative': self.initiative
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'WindowInfo':
        """Désérialise depuis un dictionnaire"""
        return cls(
            hwnd=data['hwnd'],
            title=data['title'],
            x=data.get('x', 0),
            y=data.get('y', 0),
            width=data.get('width', 0),
            height=data.get('height', 0),
            status=WindowStatus[data.get('status', 'FOLLOWER')],
            group=WindowGroup[data.get('group', 'NONE')],
            order=data.get('order', 0),
            initiative=data.get('initiative', 0)
        )
    
    def __eq__(self, other) -> bool:
        if isinstance(other, WindowInfo):
            return self.hwnd == other.hwnd
        return False
    
    def __hash__(self) -> int:
        return hash(self.hwnd)
    
    def __repr__(self) -> str:
        return f"WindowInfo(hwnd={self.hwnd}, title='{self.display_name}', status={self.status.name})"

