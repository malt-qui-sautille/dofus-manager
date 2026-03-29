"""
Widget de monitoring en temps réel
"""

from datetime import datetime
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QTextEdit, QGroupBox, QGridLayout
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QTextCursor

from .styles import StyleManager


class StatCard(QFrame):
    """Carte de statistique individuelle"""
    
    def __init__(self, title: str, value: str = "0", icon: str = "", parent=None):
        super().__init__(parent)
        self._setup_ui(title, value, icon)
    
    def _setup_ui(self, title: str, value: str, icon: str) -> None:
        self.setObjectName("statCard")
        self.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: {StyleManager.COLORS['bg_light']};
                border-radius: 12px;
                padding: 16px;
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)
        
        # Header avec icône et titre
        header = QHBoxLayout()
        
        if icon:
            icon_label = QLabel(icon)
            icon_label.setStyleSheet("font-size: 20px;")
            header.addWidget(icon_label)
        
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {StyleManager.COLORS['text_secondary']}; font-size: 12px;")
        header.addWidget(title_label)
        header.addStretch()
        
        layout.addLayout(header)
        
        # Valeur
        self._value_label = QLabel(value)
        self._value_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(self._value_label)
    
    def set_value(self, value: str) -> None:
        """Met à jour la valeur affichée"""
        self._value_label.setText(value)
    
    def set_color(self, color: str) -> None:
        """Change la couleur de la valeur"""
        self._value_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")


class MonitoringWidget(QWidget):
    """
    Widget de monitoring en temps réel
    
    Affiche:
    - Leader actuel
    - Nombre de fenêtres
    - Clics propagés
    - Statut synchronisation
    - Logs en temps réel
    """
    
    MAX_LOG_LINES = 100
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        
        # Titre
        title = QLabel("Monitoring")
        title.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(title)
        
        # Cartes de stats
        stats_layout = QGridLayout()
        stats_layout.setSpacing(12)
        
        # Leader
        self._leader_card = StatCard("Leader", "Aucun", "👑")
        stats_layout.addWidget(self._leader_card, 0, 0)
        
        # Fenêtres
        self._windows_card = StatCard("Fenêtres", "0", "🪟")
        stats_layout.addWidget(self._windows_card, 0, 1)
        
        # Clics
        self._clicks_card = StatCard("Clics propagés", "0", "🖱")
        stats_layout.addWidget(self._clicks_card, 1, 0)
        
        # Statut
        self._status_card = StatCard("Synchronisation", "Inactive", "⚡")
        self._status_card.set_color(StyleManager.COLORS['text_muted'])
        stats_layout.addWidget(self._status_card, 1, 1)
        
        layout.addLayout(stats_layout)
        
        # Logs en temps réel
        logs_group = QGroupBox("Logs")
        logs_layout = QVBoxLayout(logs_group)
        
        self._logs = QTextEdit()
        self._logs.setReadOnly(True)
        self._logs.setMaximumHeight(200)
        self._logs.setStyleSheet(f"""
            QTextEdit {{
                background-color: {StyleManager.COLORS['bg_darkest']};
                color: {StyleManager.COLORS['text_secondary']};
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 12px;
                border: none;
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        logs_layout.addWidget(self._logs)
        
        # Bouton clear logs
        clear_btn_layout = QHBoxLayout()
        clear_btn_layout.addStretch()
        
        from PyQt6.QtWidgets import QPushButton
        clear_btn = QPushButton("Effacer les logs")
        clear_btn.clicked.connect(self._clear_logs)
        clear_btn_layout.addWidget(clear_btn)
        
        logs_layout.addLayout(clear_btn_layout)
        
        layout.addWidget(logs_group, 1)
    
    def set_leader(self, name: str) -> None:
        """Met à jour le leader affiché"""
        self._leader_card.set_value(name if name else "Aucun")
        if name and name != "Aucun":
            self.add_log(f"Leader: {name}")
    
    def set_window_count(self, count: int) -> None:
        """Met à jour le nombre de fenêtres"""
        self._windows_card.set_value(str(count))
    
    def set_click_count(self, count: int) -> None:
        """Met à jour le compteur de clics"""
        self._clicks_card.set_value(str(count))
    
    def set_sync_status(self, active: bool) -> None:
        """Met à jour le statut de synchronisation"""
        if active:
            self._status_card.set_value("Active")
            self._status_card.set_color(StyleManager.COLORS['success'])
            self.add_log("Synchronisation démarrée", "success")
        else:
            self._status_card.set_value("Inactive")
            self._status_card.set_color(StyleManager.COLORS['text_muted'])
            self.add_log("Synchronisation arrêtée", "warning")
    
    def add_log(self, message: str, level: str = "info") -> None:
        """
        Ajoute une entrée dans les logs
        
        Args:
            message: Message à afficher
            level: Niveau (info, success, warning, error)
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        colors = {
            'info': StyleManager.COLORS['text_secondary'],
            'success': StyleManager.COLORS['success'],
            'warning': StyleManager.COLORS['warning'],
            'error': StyleManager.COLORS['error']
        }
        color = colors.get(level, colors['info'])
        
        icons = {
            'info': 'ℹ',
            'success': '✓',
            'warning': '⚠',
            'error': '✗'
        }
        icon = icons.get(level, 'ℹ')
        
        html = f'<span style="color: #6e6e7e;">[{timestamp}]</span> '
        html += f'<span style="color: {color};">{icon} {message}</span>'
        
        self._logs.append(html)
        
        # Limite le nombre de lignes
        doc = self._logs.document()
        if doc.blockCount() > self.MAX_LOG_LINES:
            cursor = QTextCursor(doc)
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            cursor.movePosition(QTextCursor.MoveOperation.Down, 
                              QTextCursor.MoveMode.KeepAnchor,
                              doc.blockCount() - self.MAX_LOG_LINES)
            cursor.removeSelectedText()
        
        # Scroll vers le bas
        scrollbar = self._logs.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def _clear_logs(self) -> None:
        """Efface les logs"""
        self._logs.clear()
        self.add_log("Logs effacés")
    
    def log_click(self, x: int, y: int, button: str, targets: int) -> None:
        """Log un clic propagé"""
        self.add_log(f"Clic {button} ({x}, {y}) → {targets} fenêtre(s)")
    
    def log_error(self, message: str) -> None:
        """Log une erreur"""
        self.add_log(message, "error")
    
    def log_warning(self, message: str) -> None:
        """Log un avertissement"""
        self.add_log(message, "warning")

