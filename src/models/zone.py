"""
Modèle de données pour les zones de clic (exclues/autorisées)
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional
import json


class ZoneType(Enum):
    """Type de zone pour le filtrage des clics"""
    EXCLUDED = auto()      # Zone où les clics sont ignorés
    ALLOWED = auto()       # Zone où les clics sont autorisés (mode whitelist)
    COMBAT_SPELLS = auto() # Zone de barre de sorts (mode combat)
    COMBAT_END_TURN = auto() # Bouton fin de tour (mode combat)


@dataclass
class Zone:
    """
    Représente une zone rectangulaire dans une fenêtre
    
    Les coordonnées sont relatives à la zone client de la fenêtre (0,0 = coin supérieur gauche)
    
    Attributes:
        name: Nom descriptif de la zone
        x: Position X relative
        y: Position Y relative  
        width: Largeur de la zone
        height: Hauteur de la zone
        zone_type: Type de zone (exclue, autorisée, combat)
        enabled: Si la zone est active
        color: Couleur d'affichage (hex) pour l'éditeur
    """
    name: str
    x: int
    y: int
    width: int
    height: int
    zone_type: ZoneType = ZoneType.EXCLUDED
    enabled: bool = True
    color: str = "#ff0000"
    
    @property
    def rect(self) -> tuple[int, int, int, int]:
        """Retourne (x, y, width, height)"""
        return (self.x, self.y, self.width, self.height)
    
    @property
    def bounds(self) -> tuple[int, int, int, int]:
        """Retourne (x1, y1, x2, y2) - coins opposés"""
        return (self.x, self.y, self.x + self.width, self.y + self.height)
    
    def contains_point(self, px: int, py: int) -> bool:
        """Vérifie si un point est dans la zone"""
        return (self.x <= px < self.x + self.width and 
                self.y <= py < self.y + self.height)
    
    def is_excluded(self) -> bool:
        """Vérifie si c'est une zone d'exclusion"""
        return self.zone_type == ZoneType.EXCLUDED
    
    def is_allowed(self) -> bool:
        """Vérifie si c'est une zone autorisée"""
        return self.zone_type == ZoneType.ALLOWED
    
    def is_combat_zone(self) -> bool:
        """Vérifie si c'est une zone de combat"""
        return self.zone_type in (ZoneType.COMBAT_SPELLS, ZoneType.COMBAT_END_TURN)
    
    def to_dict(self) -> dict:
        """Sérialise en dictionnaire pour JSON"""
        return {
            'name': self.name,
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height,
            'zone_type': self.zone_type.name,
            'enabled': self.enabled,
            'color': self.color
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Zone':
        """Désérialise depuis un dictionnaire"""
        return cls(
            name=data['name'],
            x=data['x'],
            y=data['y'],
            width=data['width'],
            height=data['height'],
            zone_type=ZoneType[data.get('zone_type', 'EXCLUDED')],
            enabled=data.get('enabled', True),
            color=data.get('color', '#ff0000')
        )
    
    def __repr__(self) -> str:
        return f"Zone(name='{self.name}', rect={self.rect}, type={self.zone_type.name})"


# Zones prédéfinies pour le mode combat (coordonnées approximatives)
# Ces valeurs devront être ajustées selon la résolution réelle du jeu

DEFAULT_COMBAT_ZONES = [
    Zone(
        name="Barre de sorts",
        x=0,
        y=520,
        width=800,
        height=80,
        zone_type=ZoneType.COMBAT_SPELLS,
        color="#00ff00"
    ),
    Zone(
        name="Fin de tour",
        x=700,
        y=450,
        width=90,
        height=60,
        zone_type=ZoneType.COMBAT_END_TURN,
        color="#0000ff"
    )
]

DEFAULT_EXCLUDED_ZONES = [
    Zone(
        name="Chat",
        x=0,
        y=400,
        width=300,
        height=200,
        zone_type=ZoneType.EXCLUDED,
        color="#ff0000"
    ),
    Zone(
        name="Inventaire",
        x=600,
        y=0,
        width=200,
        height=400,
        zone_type=ZoneType.EXCLUDED,
        color="#ff6600"
    )
]

