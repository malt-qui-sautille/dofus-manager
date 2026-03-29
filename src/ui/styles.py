"""
Thème sombre moderne inspiré Discord/Spotify pour PyQt6
"""

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor, QFont
from PyQt6.QtCore import Qt


class StyleManager:
    """Gestionnaire de thème pour l'application"""
    
    # Couleurs principales
    COLORS = {
        # Fonds
        'bg_darkest': '#121218',
        'bg_dark': '#1a1a24',
        'bg_main': '#1e1e2e',
        'bg_light': '#2d2d3d',
        'bg_lighter': '#3d3d4d',
        'bg_hover': '#404050',
        
        # Texte
        'text_primary': '#ffffff',
        'text_secondary': '#b4b4c4',
        'text_muted': '#6e6e7e',
        'text_disabled': '#4e4e5e',
        
        # Accents
        'accent_primary': '#7c3aed',      # Violet
        'accent_primary_hover': '#8b5cf6',
        'accent_primary_pressed': '#6d28d9',
        'accent_secondary': '#22c55e',    # Vert (statut actif)
        'accent_warning': '#f59e0b',      # Orange (warning)
        'accent_danger': '#ef4444',       # Rouge (erreur/stop)
        'accent_info': '#3b82f6',         # Bleu (info)
        
        # États
        'success': '#22c55e',
        'warning': '#f59e0b',
        'error': '#ef4444',
        'info': '#3b82f6',
        
        # Bordures
        'border': '#3d3d4d',
        'border_light': '#4d4d5d',
        'border_focus': '#7c3aed',
        
        # Groupes
        'group_a': '#22c55e',
        'group_b': '#3b82f6',
        'group_c': '#f59e0b',
    }
    
    @classmethod
    def get_stylesheet(cls) -> str:
        """Retourne la feuille de style complète"""
        c = cls.COLORS
        
        return f"""
        /* ============================================ */
        /* GLOBAL                                       */
        /* ============================================ */
        
        QWidget {{
            background-color: {c['bg_main']};
            color: {c['text_primary']};
            font-family: 'Segoe UI', 'Inter', sans-serif;
            font-size: 13px;
        }}
        
        QMainWindow {{
            background-color: {c['bg_dark']};
        }}
        
        /* ============================================ */
        /* BOUTONS                                      */
        /* ============================================ */
        
        QPushButton {{
            background-color: {c['bg_light']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 8px 16px;
            font-weight: 500;
            min-height: 20px;
        }}
        
        QPushButton:hover {{
            background-color: {c['bg_hover']};
            border-color: {c['border_light']};
        }}
        
        QPushButton:pressed {{
            background-color: {c['bg_lighter']};
        }}
        
        QPushButton:disabled {{
            background-color: {c['bg_dark']};
            color: {c['text_disabled']};
            border-color: {c['bg_light']};
        }}
        
        /* Bouton primaire (accent) */
        QPushButton[class="primary"] {{
            background-color: {c['accent_primary']};
            border-color: {c['accent_primary']};
            color: white;
        }}
        
        QPushButton[class="primary"]:hover {{
            background-color: {c['accent_primary_hover']};
            border-color: {c['accent_primary_hover']};
        }}
        
        QPushButton[class="primary"]:pressed {{
            background-color: {c['accent_primary_pressed']};
        }}
        
        /* Bouton danger */
        QPushButton[class="danger"] {{
            background-color: {c['accent_danger']};
            border-color: {c['accent_danger']};
            color: white;
        }}
        
        QPushButton[class="danger"]:hover {{
            background-color: #dc2626;
        }}
        
        /* Bouton succès */
        QPushButton[class="success"] {{
            background-color: {c['accent_secondary']};
            border-color: {c['accent_secondary']};
            color: white;
        }}
        
        /* ============================================ */
        /* INPUTS                                       */
        /* ============================================ */
        
        QLineEdit, QSpinBox, QDoubleSpinBox {{
            background-color: {c['bg_dark']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 8px 12px;
            selection-background-color: {c['accent_primary']};
        }}
        
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
            border-color: {c['accent_primary']};
        }}
        
        QLineEdit:disabled {{
            background-color: {c['bg_main']};
            color: {c['text_disabled']};
        }}
        
        /* ============================================ */
        /* COMBOBOX                                     */
        /* ============================================ */
        
        QComboBox {{
            background-color: {c['bg_dark']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 8px 12px;
            min-width: 100px;
        }}
        
        QComboBox:hover {{
            border-color: {c['border_light']};
        }}
        
        QComboBox:focus {{
            border-color: {c['accent_primary']};
        }}
        
        QComboBox::drop-down {{
            border: none;
            width: 30px;
        }}
        
        QComboBox::down-arrow {{
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid {c['text_secondary']};
            margin-right: 10px;
        }}
        
        QComboBox QAbstractItemView {{
            background-color: {c['bg_light']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            selection-background-color: {c['accent_primary']};
            padding: 4px;
        }}
        
        /* ============================================ */
        /* CHECKBOX & RADIO                             */
        /* ============================================ */
        
        QCheckBox, QRadioButton {{
            color: {c['text_primary']};
            spacing: 8px;
        }}
        
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 18px;
            height: 18px;
            border: 2px solid {c['border']};
            border-radius: 4px;
            background-color: {c['bg_dark']};
        }}
        
        QRadioButton::indicator {{
            border-radius: 9px;
        }}
        
        QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
            border-color: {c['accent_primary']};
        }}
        
        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
            background-color: {c['accent_primary']};
            border-color: {c['accent_primary']};
        }}
        
        /* ============================================ */
        /* LISTES & TABLES                              */
        /* ============================================ */
        
        QListWidget, QListView {{
            background-color: {c['bg_dark']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 4px;
            outline: none;
        }}
        
        QListWidget::item {{
            background-color: transparent;
            color: {c['text_primary']};
            border-radius: 6px;
            padding: 10px 12px;
            margin: 2px 4px;
        }}
        
        QListWidget::item:hover {{
            background-color: {c['bg_light']};
        }}
        
        QListWidget::item:selected {{
            background-color: {c['accent_primary']};
            color: white;
        }}
        
        QTableWidget {{
            background-color: {c['bg_dark']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            gridline-color: {c['border']};
        }}
        
        QTableWidget::item {{
            padding: 8px;
        }}
        
        QTableWidget::item:selected {{
            background-color: {c['accent_primary']};
        }}
        
        QHeaderView::section {{
            background-color: {c['bg_light']};
            color: {c['text_secondary']};
            border: none;
            border-bottom: 1px solid {c['border']};
            padding: 10px;
            font-weight: 600;
        }}
        
        /* ============================================ */
        /* SCROLLBARS                                   */
        /* ============================================ */
        
        QScrollBar:vertical {{
            background-color: {c['bg_dark']};
            width: 12px;
            border-radius: 6px;
            margin: 0;
        }}
        
        QScrollBar::handle:vertical {{
            background-color: {c['bg_lighter']};
            border-radius: 6px;
            min-height: 30px;
            margin: 2px;
        }}
        
        QScrollBar::handle:vertical:hover {{
            background-color: {c['bg_hover']};
        }}
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        
        QScrollBar:horizontal {{
            background-color: {c['bg_dark']};
            height: 12px;
            border-radius: 6px;
        }}
        
        QScrollBar::handle:horizontal {{
            background-color: {c['bg_lighter']};
            border-radius: 6px;
            min-width: 30px;
            margin: 2px;
        }}
        
        /* ============================================ */
        /* TABS                                         */
        /* ============================================ */
        
        QTabWidget::pane {{
            background-color: {c['bg_main']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            border-top-left-radius: 0;
        }}
        
        QTabBar::tab {{
            background-color: {c['bg_dark']};
            color: {c['text_secondary']};
            border: 1px solid {c['border']};
            border-bottom: none;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            padding: 10px 20px;
            margin-right: 2px;
        }}
        
        QTabBar::tab:selected {{
            background-color: {c['bg_main']};
            color: {c['text_primary']};
            border-bottom: 2px solid {c['accent_primary']};
        }}
        
        QTabBar::tab:hover:!selected {{
            background-color: {c['bg_light']};
        }}
        
        /* ============================================ */
        /* GROUPBOX                                     */
        /* ============================================ */
        
        QGroupBox {{
            background-color: {c['bg_light']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            margin-top: 16px;
            padding: 16px;
            padding-top: 24px;
            font-weight: 600;
        }}
        
        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 16px;
            padding: 0 8px;
            color: {c['text_primary']};
            background-color: {c['bg_light']};
        }}
        
        /* ============================================ */
        /* LABELS                                       */
        /* ============================================ */
        
        QLabel {{
            color: {c['text_primary']};
            background-color: transparent;
        }}
        
        QLabel[class="title"] {{
            font-size: 18px;
            font-weight: 700;
            color: {c['text_primary']};
        }}
        
        QLabel[class="subtitle"] {{
            font-size: 14px;
            color: {c['text_secondary']};
        }}
        
        QLabel[class="muted"] {{
            color: {c['text_muted']};
        }}
        
        QLabel[class="success"] {{
            color: {c['success']};
        }}
        
        QLabel[class="warning"] {{
            color: {c['warning']};
        }}
        
        QLabel[class="error"] {{
            color: {c['error']};
        }}
        
        /* ============================================ */
        /* PROGRESS BAR                                 */
        /* ============================================ */
        
        QProgressBar {{
            background-color: {c['bg_dark']};
            border: none;
            border-radius: 4px;
            height: 8px;
            text-align: center;
        }}
        
        QProgressBar::chunk {{
            background-color: {c['accent_primary']};
            border-radius: 4px;
        }}
        
        /* ============================================ */
        /* SLIDER                                       */
        /* ============================================ */
        
        QSlider::groove:horizontal {{
            background-color: {c['bg_dark']};
            height: 6px;
            border-radius: 3px;
        }}
        
        QSlider::handle:horizontal {{
            background-color: {c['accent_primary']};
            width: 16px;
            height: 16px;
            margin: -5px 0;
            border-radius: 8px;
        }}
        
        QSlider::handle:horizontal:hover {{
            background-color: {c['accent_primary_hover']};
        }}
        
        QSlider::sub-page:horizontal {{
            background-color: {c['accent_primary']};
            border-radius: 3px;
        }}
        
        /* ============================================ */
        /* TOOLTIPS                                     */
        /* ============================================ */
        
        QToolTip {{
            background-color: {c['bg_light']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 8px 12px;
        }}
        
        /* ============================================ */
        /* MENU                                         */
        /* ============================================ */
        
        QMenu {{
            background-color: {c['bg_light']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 4px;
        }}
        
        QMenu::item {{
            padding: 8px 24px;
            border-radius: 4px;
        }}
        
        QMenu::item:selected {{
            background-color: {c['accent_primary']};
        }}
        
        QMenu::separator {{
            height: 1px;
            background-color: {c['border']};
            margin: 4px 8px;
        }}
        
        /* ============================================ */
        /* DIALOGS                                      */
        /* ============================================ */
        
        QDialog {{
            background-color: {c['bg_main']};
        }}
        
        QMessageBox {{
            background-color: {c['bg_main']};
        }}
        
        /* ============================================ */
        /* SPLITTER                                     */
        /* ============================================ */
        
        QSplitter::handle {{
            background-color: {c['border']};
        }}
        
        QSplitter::handle:hover {{
            background-color: {c['accent_primary']};
        }}
        
        /* ============================================ */
        /* TEXT EDIT                                    */
        /* ============================================ */
        
        QTextEdit, QPlainTextEdit {{
            background-color: {c['bg_dark']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 8px;
            selection-background-color: {c['accent_primary']};
        }}
        
        QTextEdit:focus, QPlainTextEdit:focus {{
            border-color: {c['accent_primary']};
        }}
        
        /* ============================================ */
        /* STATUS INDICATORS                            */
        /* ============================================ */
        
        QLabel[status="leader"] {{
            color: {c['accent_primary']};
            font-weight: 600;
        }}
        
        QLabel[status="follower"] {{
            color: {c['accent_secondary']};
        }}
        
        QLabel[status="excluded"] {{
            color: {c['text_muted']};
        }}
        
        QLabel[status="active"] {{
            color: {c['success']};
        }}
        
        QLabel[status="inactive"] {{
            color: {c['text_muted']};
        }}
        
        QLabel[status="warning"] {{
            color: {c['warning']};
        }}
        
        QLabel[status="error"] {{
            color: {c['error']};
        }}
        """
    
    @classmethod
    def apply(cls, app: QApplication) -> None:
        """Applique le thème à l'application"""
        app.setStyleSheet(cls.get_stylesheet())
        
        # Définit une police par défaut
        font = QFont("Segoe UI", 10)
        app.setFont(font)
    
    @classmethod
    def get_color(cls, name: str) -> str:
        """Récupère une couleur par son nom"""
        return cls.COLORS.get(name, '#ffffff')
    
    @classmethod
    def get_qcolor(cls, name: str) -> QColor:
        """Récupère une QColor par son nom"""
        return QColor(cls.get_color(name))

