"""
Gestionnaire des zones de clic (exclues/autorisées)
"""

from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal

from ..models.zone import Zone, ZoneType


class ZoneManager(QObject):
    """
    Gère les zones de clic pour le filtrage
    
    Signals:
        zones_changed: Émis quand les zones sont modifiées
    """
    
    zones_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._zones: list[Zone] = []
        self._combat_mode: bool = False
        self._whitelist_mode: bool = False
    
    @property
    def zones(self) -> list[Zone]:
        """Liste des zones"""
        return self._zones.copy()
    
    @property
    def combat_mode(self) -> bool:
        """Mode combat actif"""
        return self._combat_mode
    
    @combat_mode.setter
    def combat_mode(self, value: bool) -> None:
        self._combat_mode = value
        self.zones_changed.emit()
    
    @property
    def whitelist_mode(self) -> bool:
        """Mode liste blanche (seules zones autorisées)"""
        return self._whitelist_mode
    
    @whitelist_mode.setter
    def whitelist_mode(self, value: bool) -> None:
        self._whitelist_mode = value
        self.zones_changed.emit()
    
    def set_zones(self, zones: list[Zone]) -> None:
        """Définit la liste complète des zones"""
        self._zones = zones.copy()
        self.zones_changed.emit()
    
    def add_zone(self, zone: Zone) -> None:
        """Ajoute une zone"""
        self._zones.append(zone)
        self.zones_changed.emit()
    
    def remove_zone(self, zone_name: str) -> bool:
        """Supprime une zone par son nom"""
        for i, zone in enumerate(self._zones):
            if zone.name == zone_name:
                del self._zones[i]
                self.zones_changed.emit()
                return True
        return False
    
    def get_zone(self, zone_name: str) -> Optional[Zone]:
        """Récupère une zone par son nom"""
        for zone in self._zones:
            if zone.name == zone_name:
                return zone
        return None
    
    def update_zone(self, zone_name: str, new_zone: Zone) -> bool:
        """Met à jour une zone existante"""
        for i, zone in enumerate(self._zones):
            if zone.name == zone_name:
                self._zones[i] = new_zone
                self.zones_changed.emit()
                return True
        return False
    
    def toggle_zone(self, zone_name: str) -> bool:
        """Active/désactive une zone"""
        for zone in self._zones:
            if zone.name == zone_name:
                zone.enabled = not zone.enabled
                self.zones_changed.emit()
                return zone.enabled
        return False
    
    def clear_zones(self) -> None:
        """Supprime toutes les zones"""
        self._zones.clear()
        self.zones_changed.emit()
    
    def is_click_allowed(self, x: int, y: int) -> bool:
        """
        Vérifie si un clic à la position (x, y) est autorisé.
        Les coordonnées sont relatives à la zone client de la fenêtre.
        """
        if self._combat_mode:
            combat_zones = [z for z in self._zones 
                          if z.is_combat_zone() and z.enabled]
            
            if not combat_zones:
                return False
            
            for zone in combat_zones:
                if zone.contains_point(x, y):
                    return True
            return False
        
        if self._whitelist_mode:
            allowed_zones = [z for z in self._zones 
                           if z.zone_type == ZoneType.ALLOWED and z.enabled]
            
            if not allowed_zones:
                return True
            
            for zone in allowed_zones:
                if zone.contains_point(x, y):
                    return True
            return False
        
        excluded_zones = [z for z in self._zones 
                         if z.zone_type == ZoneType.EXCLUDED and z.enabled]
        
        for zone in excluded_zones:
            if zone.contains_point(x, y):
                print(f"[ZoneManager] Clic ({x},{y}) BLOQUÉ par zone '{zone.name}' ({zone.x},{zone.y} {zone.width}x{zone.height})")
                return False
        
        return True
    
    def get_excluded_zones(self) -> list[Zone]:
        """Retourne les zones exclues actives"""
        return [z for z in self._zones 
                if z.zone_type == ZoneType.EXCLUDED and z.enabled]
    
    def get_allowed_zones(self) -> list[Zone]:
        """Retourne les zones autorisées actives"""
        return [z for z in self._zones 
                if z.zone_type == ZoneType.ALLOWED and z.enabled]
    
    def get_combat_zones(self) -> list[Zone]:
        """Retourne les zones combat actives"""
        return [z for z in self._zones 
                if z.is_combat_zone() and z.enabled]
    
    def scale_zones(self, scale_x: float, scale_y: float) -> None:
        """
        Met à l'échelle toutes les zones
        
        Utilisé pour adapter les zones à différentes résolutions
        
        Args:
            scale_x: Facteur d'échelle horizontal
            scale_y: Facteur d'échelle vertical
        """
        for zone in self._zones:
            zone.x = int(zone.x * scale_x)
            zone.y = int(zone.y * scale_y)
            zone.width = int(zone.width * scale_x)
            zone.height = int(zone.height * scale_y)
        
        self.zones_changed.emit()
    
    def to_list(self) -> list[dict]:
        """Sérialise les zones en liste de dictionnaires"""
        return [z.to_dict() for z in self._zones]
    
    def from_list(self, data: list[dict]) -> None:
        """Charge les zones depuis une liste de dictionnaires"""
        self._zones = [Zone.from_dict(d) for d in data]
        self.zones_changed.emit()

