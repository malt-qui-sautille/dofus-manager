"""
Détecteur de coordonnées de carte via OCR et statut de combat
Capture les coordonnées affichées dans chaque fenêtre Dofus
Détecte également si le personnage est en combat ou en déplacement
"""

import re
import os
from pathlib import Path
from typing import Optional, Tuple, TYPE_CHECKING
from PyQt6.QtCore import QObject, QThread, pyqtSignal, QMutex, QTimer
import ctypes
from ctypes import wintypes

if TYPE_CHECKING:
    from .window_manager import WindowManager
    from ..models.window_info import WindowInfo

try:
    import cv2
    import numpy as np
    import mss
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

try:
    import pytesseract
    _PYTESSERACT_IMPORTED = True
except ImportError:
    _PYTESSERACT_IMPORTED = False

from ..models.window_info import GameStatus

TESSERACT_PATH = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
TESSERACT_OK = False

# Configuration de la zone des coordonnées (relative à la fenêtre client)
# Ces valeurs sont pour une résolution standard, à ajuster si nécessaire
MAP_COORDS_REGION = {
    "x": 730,       # Position X relative à la fenêtre
    "y": 85,        # Position Y relative à la fenêtre
    "width": 120,   # Largeur de la zone
    "height": 40    # Hauteur de la zone
}

# Seuil pour détecter le texte blanc
WHITE_THRESHOLD = 200

from ..utils.paths import get_data_dir, get_app_dir

IMAGES_PATH = get_data_dir() / "images"
COMBAT_IMAGE_NAME = "en_combat.png"
PREPARATION_IMAGE_NAME = "preparation.png"
COMBAT_LANCER_IMAGE_NAME = "combat_lancer.png"  # Image indiquant le début du tour actif
PASSE_TOUR_IMAGE_NAME = "passe_tour.png"  # Bouton pour passer le tour
FIN_COMBAT_IMAGE_NAME = "fin_combat.png"  # Image indiquant la fin du combat
CLOSE_BUTTON_IMAGE_NAME = "fermer.png"  # Bouton "Fermer" du récap de combat
COMBAT_AUTO_IMAGE_NAME = "combat_auto.png"  # Bouton pour rejoindre auto le combat
ACCEPT_GROUP_IMAGE_NAME = "Accept_group.png"  # Bouton pour accepter l'invitation de groupe

# Seuil de correspondance pour la détection d'image (0.0 à 1.0)
MATCH_THRESHOLD = 0.7
COMBAT_AUTO_THRESHOLD = 0.5  # Seuil plus bas pour le bouton d'entrée auto en combat

user32 = ctypes.windll.user32
user32.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

# Cache pour les images
_combat_template = None
_preparation_template = None
_combat_lancer_template = None
_passe_tour_template = None
_fin_combat_template = None
_close_button_template = None
_combat_auto_template = None
_accept_group_template = None

DEBUG_SAVE_CAPTURES = True
DEBUG_FOLDER = get_app_dir() / "debug_captures"


def configure_tesseract(path: str = None) -> bool:
    """
    Configure et teste Tesseract. Met a jour TESSERACT_OK.
    Retourne True si Tesseract est utilisable.
    """
    global TESSERACT_PATH, TESSERACT_OK

    if not _PYTESSERACT_IMPORTED:
        TESSERACT_OK = False
        return False

    if path:
        TESSERACT_PATH = path

    try:
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
        pytesseract.get_tesseract_version()
        TESSERACT_OK = True
        print(f"[MapDetector] Tesseract OK ({TESSERACT_PATH})")
        return True
    except Exception:
        TESSERACT_OK = False
        print(f"[MapDetector] Tesseract non trouve ({TESSERACT_PATH}) — OCR carte desactive")
        return False


def capture_window_content(hwnd: int, save_debug: bool = False, debug_name: str = "") -> Optional[np.ndarray]:
    """
    Capture le contenu RÉEL d'une fenêtre (même si en arrière-plan)
    Utilise PrintWindow de l'API Windows
    
    Args:
        hwnd: Handle de la fenêtre
        save_debug: Sauvegarde la capture pour debug
        debug_name: Nom pour le fichier de debug
        
    Returns:
        Image numpy BGR ou None
    """
    if not OCR_AVAILABLE:
        return None
    
    try:
        import win32gui
        import win32ui
        import win32con
        
        # Récupère les dimensions de la fenêtre
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width <= 0 or height <= 0:
            return None
        
        # Crée un device context pour la fenêtre
        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()
        
        # Crée un bitmap pour stocker la capture
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)
        
        # Capture la fenêtre avec PrintWindow (capture le contenu réel)
        # Le flag 2 = PW_RENDERFULLCONTENT pour capturer même les fenêtres DirectX
        result = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        
        if result == 0:
            # Fallback: essaie sans le flag
            result = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 0)
        
        # Convertit le bitmap en array numpy
        bmpinfo = bitmap.GetInfo()
        bmpstr = bitmap.GetBitmapBits(True)
        
        img = np.frombuffer(bmpstr, dtype=np.uint8)
        img = img.reshape((bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4))
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # Nettoyage (GetWindowDC -> ReleaseDC; CreateCompatibleDC -> DeleteDC)
        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)
        
        # Sauvegarde pour debug si demandé
        if save_debug and DEBUG_SAVE_CAPTURES:
            try:
                DEBUG_FOLDER.mkdir(parents=True, exist_ok=True)
                filename = f"{debug_name}_{hwnd}.png" if debug_name else f"capture_{hwnd}.png"
                filepath = DEBUG_FOLDER / filename
                cv2.imwrite(str(filepath), img_bgr)
                print(f"Debug capture sauvegardée: {filepath}")
            except Exception as e:
                print(f"Erreur sauvegarde debug: {e}")
        
        return img_bgr
        
    except Exception as e:
        print(f"Erreur capture fenêtre {hwnd}: {e}")
        import traceback
        traceback.print_exc()
        return None


def capture_window_region(hwnd: int, x: int, y: int, width: int, height: int, 
                          save_debug: bool = False, debug_name: str = "") -> Optional[np.ndarray]:
    """
    Capture une région spécifique d'une fenêtre (contenu réel, pas l'écran)
    
    Args:
        hwnd: Handle de la fenêtre
        x, y: Position relative à la fenêtre
        width, height: Taille de la région
        save_debug: Sauvegarde avec zone marquée pour debug
        debug_name: Nom pour le fichier debug
        
    Returns:
        Image numpy BGR ou None
    """
    # Capture la fenêtre complète
    full_capture = capture_window_content(hwnd)
    
    if full_capture is None:
        return None
    
    try:
        # Extrait la région demandée
        h, w = full_capture.shape[:2]
        
        # Vérifie les limites
        x_safe = max(0, min(x, w - 1))
        y_safe = max(0, min(y, h - 1))
        x2 = min(x + width, w)
        y2 = min(y + height, h)
        
        if x2 <= x_safe or y2 <= y_safe:
            return None
        
        # Sauvegarde avec zone marquée pour debug
        if save_debug and DEBUG_SAVE_CAPTURES:
            try:
                DEBUG_FOLDER.mkdir(parents=True, exist_ok=True)
                
                # Copie de l'image avec rectangle
                debug_img = full_capture.copy()
                
                # Dessine le rectangle de la zone OCR (en vert)
                cv2.rectangle(debug_img, (x_safe, y_safe), (x2, y2), (0, 255, 0), 3)
                
                # Ajoute le texte avec les coordonnées
                text = f"Zone OCR: x={x}, y={y}, w={width}, h={height}"
                cv2.putText(debug_img, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                           0.7, (0, 255, 0), 2)
                
                filename = f"{debug_name}_zone_{hwnd}.png" if debug_name else f"ocr_zone_{hwnd}.png"
                filepath = DEBUG_FOLDER / filename
                cv2.imwrite(str(filepath), debug_img)
                print(f"Debug zone OCR sauvegardée: {filepath}")
                
                # Sauvegarde aussi la région extraite
                region_filename = f"{debug_name}_region_{hwnd}.png" if debug_name else f"ocr_region_{hwnd}.png"
                region_filepath = DEBUG_FOLDER / region_filename
                cv2.imwrite(str(region_filepath), full_capture[y_safe:y2, x_safe:x2])
                print(f"Debug région OCR sauvegardée: {region_filepath}")
                
            except Exception as e:
                print(f"Erreur sauvegarde debug zone: {e}")
        
        region = full_capture[y_safe:y2, x_safe:x2]
        return region
        
    except Exception as e:
        print(f"Erreur extraction région: {e}")
        return None


def extract_coordinates_from_image(img_bgr: np.ndarray) -> Optional[Tuple[int, int]]:
    """
    Extrait les coordonnées d'une image via OCR
    
    Args:
        img_bgr: Image en BGR
        
    Returns:
        (x, y) ou None
    """
    if not OCR_AVAILABLE:
        return None
    
    try:
        # Prétraitement pour texte blanc
        b, g, r = cv2.split(img_bgr)
        white_mask = (r > WHITE_THRESHOLD) & (g > WHITE_THRESHOLD) & (b > WHITE_THRESHOLD)
        
        # Image binaire
        binary = np.zeros_like(r)
        binary[white_mask] = 255
        
        # Dilatation légère
        kernel = np.ones((2, 2), np.uint8)
        binary = cv2.dilate(binary, kernel, iterations=1)
        
        # Inverser pour OCR (texte noir sur fond blanc)
        binary_inverted = cv2.bitwise_not(binary)
        
        # Agrandir
        scale = 3
        enlarged = cv2.resize(binary_inverted, None, fx=scale, fy=scale, 
                             interpolation=cv2.INTER_CUBIC)
        
        # OCR
        custom_config = r'--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789-,[]() '
        text = pytesseract.image_to_string(enlarged, config=custom_config)
        
        # Parse les coordonnées
        return parse_coordinates(text)
        
    except Exception as e:
        print(f"Erreur OCR: {e}")
        return None


def parse_coordinates(text: str) -> Optional[Tuple[int, int]]:
    """
    Parse le texte OCR pour extraire les coordonnées (x, y)
    
    Supporte plusieurs formats:
    - "4, -19"
    - "[4, -19]"
    - "(4, -19)"
    - "4 -19"
    """
    text = text.strip().replace('\n', ' ')
    
    patterns = [
        r'\[?\(?\s*(-?\d+)\s*[,\s]\s*(-?\d+)\s*\)?\]?',
        r'(-?\d+)\s+(-?\d+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            try:
                x = int(match.group(1))
                y = int(match.group(2))
                # Plage réaliste Dofus (évite erreurs OCR type 112 au lieu de 12)
                if -150 <= x <= 150 and -150 <= y <= 150:
                    return (x, y)
            except ValueError:
                continue
    
    return None


def get_map_coordinates(hwnd: int, region: dict = None, save_debug: bool = False) -> Optional[Tuple[int, int]]:
    """
    Récupère les coordonnées de carte d'une fenêtre Dofus
    
    Args:
        hwnd: Handle de la fenêtre
        region: Région personnalisée ou None pour utiliser la région par défaut
        save_debug: Sauvegarde les captures avec zone OCR marquée pour debug
        
    Returns:
        (x, y) ou None
    """
    if not OCR_AVAILABLE:
        return None
    
    if region is None:
        region = MAP_COORDS_REGION
    
    # Capture la région avec debug si demandé
    img = capture_window_region(
        hwnd, 
        region["x"], region["y"], 
        region["width"], region["height"],
        save_debug=save_debug,
        debug_name="map_coords"
    )
    
    if img is None:
        return None
    
    # Sauvegarde aussi l'image prétraitée pour OCR si debug actif
    if save_debug and DEBUG_SAVE_CAPTURES:
        try:
            DEBUG_FOLDER.mkdir(parents=True, exist_ok=True)
            
            # Prétraitement identique à extract_coordinates_from_image
            b, g, r = cv2.split(img)
            white_mask = (r > WHITE_THRESHOLD) & (g > WHITE_THRESHOLD) & (b > WHITE_THRESHOLD)
            binary = np.zeros_like(r)
            binary[white_mask] = 255
            kernel = np.ones((2, 2), np.uint8)
            binary = cv2.dilate(binary, kernel, iterations=1)
            binary_inverted = cv2.bitwise_not(binary)
            scale = 3
            enlarged = cv2.resize(binary_inverted, None, fx=scale, fy=scale, 
                                 interpolation=cv2.INTER_CUBIC)
            
            # Sauvegarde l'image prétraitée
            preprocessed_filepath = DEBUG_FOLDER / f"map_coords_preprocessed_{hwnd}.png"
            cv2.imwrite(str(preprocessed_filepath), enlarged)
            print(f"Debug image prétraitée OCR sauvegardée: {preprocessed_filepath}")
            
        except Exception as e:
            print(f"Erreur sauvegarde debug prétraitement: {e}")
    
    # Extrait les coordonnées
    return extract_coordinates_from_image(img)


def load_combat_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour la détection de combat
    
    Returns:
        Image template ou None si non trouvée
    """
    global _combat_template
    
    if _combat_template is not None:
        return _combat_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / COMBAT_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image de combat non trouvée: {template_path}")
        return None
    
    try:
        _combat_template = cv2.imread(str(template_path))
        if _combat_template is not None:
            print(f"Image de combat chargée: {template_path}")
        return _combat_template
    except Exception as e:
        print(f"Erreur chargement image combat: {e}")
        return None


def load_preparation_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour la détection de phase de préparation
    
    Returns:
        Image template ou None si non trouvée
    """
    global _preparation_template
    
    if _preparation_template is not None:
        return _preparation_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / PREPARATION_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image de préparation non trouvée: {template_path}")
        return None
    
    try:
        _preparation_template = cv2.imread(str(template_path))
        if _preparation_template is not None:
            print(f"Image de préparation chargée: {template_path}")
        return _preparation_template
    except Exception as e:
        print(f"Erreur chargement image préparation: {e}")
        return None


def load_combat_lancer_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour la détection du combat lancé (tour actif)
    
    Returns:
        Image template ou None si non trouvée
    """
    global _combat_lancer_template
    
    if _combat_lancer_template is not None:
        return _combat_lancer_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / COMBAT_LANCER_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image combat_lancer non trouvée: {template_path}")
        return None
    
    try:
        _combat_lancer_template = cv2.imread(str(template_path))
        if _combat_lancer_template is not None:
            print(f"Image combat_lancer chargée: {template_path}")
        return _combat_lancer_template
    except Exception as e:
        print(f"Erreur chargement image combat_lancer: {e}")
        return None


def load_passe_tour_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour la détection du bouton passe tour
    
    Returns:
        Image template ou None si non trouvée
    """
    global _passe_tour_template
    
    if _passe_tour_template is not None:
        return _passe_tour_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / PASSE_TOUR_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image passe_tour non trouvée: {template_path}")
        return None
    
    try:
        _passe_tour_template = cv2.imread(str(template_path))
        if _passe_tour_template is not None:
            print(f"Image passe_tour chargée: {template_path}")
        return _passe_tour_template
    except Exception as e:
        print(f"Erreur chargement image passe_tour: {e}")
        return None


def load_fin_combat_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour la détection de fin de combat
    
    Returns:
        Image template ou None si non trouvée
    """
    global _fin_combat_template
    
    if _fin_combat_template is not None:
        return _fin_combat_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / FIN_COMBAT_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image fin_combat non trouvée: {template_path}")
        return None
    
    try:
        _fin_combat_template = cv2.imread(str(template_path))
        if _fin_combat_template is not None:
            print(f"Image fin_combat chargée: {template_path}")
        return _fin_combat_template
    except Exception as e:
        print(f"Erreur chargement image fin_combat: {e}")
        return None


def load_close_button_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour le bouton "Fermer" du récap de combat
    
    Returns:
        Image template ou None si non trouvée
    """
    global _close_button_template
    
    if _close_button_template is not None:
        return _close_button_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / CLOSE_BUTTON_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image bouton fermer non trouvée: {template_path}")
        return None
    
    try:
        _close_button_template = cv2.imread(str(template_path))
        if _close_button_template is not None:
            print(f"Image bouton fermer chargée: {template_path}")
        return _close_button_template
    except Exception as e:
        print(f"Erreur chargement image bouton fermer: {e}")
        return None


def load_combat_auto_template() -> Optional[np.ndarray]:
    """
    Charge l'image de référence pour le bouton d'entrée auto en combat
    
    Returns:
        Image template ou None si non trouvée
    """
    global _combat_auto_template
    
    if _combat_auto_template is not None:
        return _combat_auto_template
    
    if not OCR_AVAILABLE:
        return None
    
    template_path = IMAGES_PATH / COMBAT_AUTO_IMAGE_NAME
    
    if not template_path.exists():
        print(f"Image combat auto non trouvée: {template_path}")
        return None
    
    try:
        _combat_auto_template = cv2.imread(str(template_path))
        if _combat_auto_template is not None:
            print(f"Image combat auto chargée: {template_path}")
        return _combat_auto_template
    except Exception as e:
        print(f"Erreur chargement image combat auto: {e}")
        return None


def find_combat_auto_button(hwnd: int, verbose: bool = True) -> Optional[Tuple[int, int]]:
    """
    Cherche le bouton d'entrée auto en combat dans une fenêtre
    
    Args:
        hwnd: Handle de la fenêtre à scanner
        verbose: Affiche les détails de la détection
        
    Returns:
        (x, y) position du centre du bouton en coordonnées client, ou None si non trouvé
    """
    template = load_combat_auto_template()
    if template is None:
        if verbose:
            print(f"[AUTO JOIN] Image combat_auto.png non chargée!")
        return None
    
    screenshot = capture_window_content(hwnd)
    if screenshot is None:
        if verbose:
            print(f"[AUTO JOIN] [{hwnd}] Impossible de capturer la fenêtre")
        return None
    
    try:
        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        
        # Récupère les dimensions du template
        template_h, template_w = template.shape[:2]
        
        # Toujours afficher la précision pour le debug
        if verbose:
            status = "✅ TROUVÉ" if max_val >= COMBAT_AUTO_THRESHOLD else "❌ NON TROUVÉ"
            print(f"[AUTO JOIN] [{hwnd}] Précision: {max_val*100:.1f}% (seuil: {COMBAT_AUTO_THRESHOLD*100:.0f}%) - {status}")
            print(f"[AUTO JOIN] [{hwnd}] Template size: {template_w}x{template_h}, found at: {max_loc}")
        
        if max_val >= COMBAT_AUTO_THRESHOLD:
            # Calcule le centre du bouton
            center_x = max_loc[0] + template_w // 2
            center_y = max_loc[1] + template_h // 2
            
            if verbose:
                print(f"[AUTO JOIN] [{hwnd}] Position du clic: ({center_x}, {center_y})")
            return (center_x, center_y)
        
        return None
    except Exception as e:
        print(f"[AUTO JOIN] [{hwnd}] Erreur recherche: {e}")
        return None


def click_combat_auto_on_window(hwnd: int) -> bool:
    """
    Cherche et clique DROIT sur le bouton d'entrée auto en combat dans une fenêtre
    Injection en arrière-plan avec PostMessage (pas de changement de focus)
    
    Args:
        hwnd: Handle de la fenêtre
        
    Returns:
        True si le clic a été effectué, False sinon
    """
    import win32gui
    import win32api
    import win32con
    
    position = find_combat_auto_button(hwnd, verbose=True)
    if position is None:
        return False
    
    capture_x, capture_y = position
    
    try:
        # Récupère les rectangles pour convertir les coordonnées
        window_rect = win32gui.GetWindowRect(hwnd)
        client_origin = win32gui.ClientToScreen(hwnd, (0, 0))
        
        # Décalage entre le coin de la fenêtre et la zone client
        offset_x = client_origin[0] - window_rect[0]
        offset_y = client_origin[1] - window_rect[1]
        
        # Coordonnées client = coordonnées capture - offset
        client_x = capture_x - offset_x
        client_y = capture_y - offset_y
        
        print(f"[AUTO JOIN] [{hwnd}] Capture: ({capture_x}, {capture_y}) -> Client: ({client_x}, {client_y}) [offset: {offset_x}, {offset_y}]")
        
        lParam = win32api.MAKELONG(client_x, client_y)
        
        # Envoie WM_MOUSEMOVE d'abord pour simuler le survol
        win32gui.PostMessage(hwnd, win32con.WM_MOUSEMOVE, 0, lParam)
        
        # Petit délai
        import time as time_module
        time_module.sleep(0.05)
        
        # Premier clic DROIT
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONDOWN, win32con.MK_RBUTTON, lParam)
        time_module.sleep(0.02)
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONUP, 0, lParam)
        
        time_module.sleep(0.05)
        
        # Deuxième clic DROIT (double clic)
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONDOWN, win32con.MK_RBUTTON, lParam)
        time_module.sleep(0.02)
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONUP, 0, lParam)
        
        print(f"[AUTO JOIN] [{hwnd}] ✅ CLIC DROIT (PostMessage) à client ({client_x}, {client_y})")
        return True
    except Exception as e:
        print(f"[AUTO JOIN] [{hwnd}] ❌ Erreur clic PostMessage: {e}")
        return False


def load_accept_group_template() -> Optional[np.ndarray]:
    """Charge l'image de reference pour le bouton d'acceptation de groupe"""
    global _accept_group_template

    if _accept_group_template is not None:
        return _accept_group_template

    if not OCR_AVAILABLE:
        return None

    template_path = IMAGES_PATH / ACCEPT_GROUP_IMAGE_NAME

    if not template_path.exists():
        print(f"Image accepte_groupe non trouvee: {template_path}")
        return None

    try:
        _accept_group_template = cv2.imread(str(template_path))
        if _accept_group_template is not None:
            print(f"Image accepte_groupe chargee: {template_path}")
        return _accept_group_template
    except Exception as e:
        print(f"Erreur chargement image accepte_groupe: {e}")
        return None


def find_accept_group_button(hwnd: int, verbose: bool = True) -> Optional[Tuple[int, int]]:
    """
    Cherche le bouton d'acceptation de groupe dans une fenetre

    Returns:
        (x, y) position du centre du bouton en coordonnees capture, ou None
    """
    template = load_accept_group_template()
    if template is None:
        if verbose:
            print(f"[GROUP ACCEPT] Image accepte_groupe.png non chargee!")
        return None

    screenshot = capture_window_content(hwnd)
    if screenshot is None:
        if verbose:
            print(f"[GROUP ACCEPT] [{hwnd}] Impossible de capturer la fenetre")
        return None

    try:
        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        template_h, template_w = template.shape[:2]

        if verbose:
            status = "TROUVE" if max_val >= MATCH_THRESHOLD else "NON TROUVE"
            print(f"[GROUP ACCEPT] [{hwnd}] Precision: {max_val*100:.1f}% (seuil: {MATCH_THRESHOLD*100:.0f}%) - {status}")

        if max_val >= MATCH_THRESHOLD:
            center_x = max_loc[0] + template_w // 2
            center_y = max_loc[1] + template_h // 2
            if verbose:
                print(f"[GROUP ACCEPT] [{hwnd}] Position du clic: ({center_x}, {center_y})")
            return (center_x, center_y)

        return None
    except Exception as e:
        print(f"[GROUP ACCEPT] [{hwnd}] Erreur recherche: {e}")
        return None


def click_accept_group_on_window(hwnd: int) -> bool:
    """
    Cherche et clique GAUCHE sur le bouton d'acceptation de groupe.
    Meme pattern d'injection que ClickReplicator (PostMessageW 64-bit).
    """
    import win32gui

    position = find_accept_group_button(hwnd, verbose=True)
    if position is None:
        return False

    capture_x, capture_y = position

    try:
        window_rect = win32gui.GetWindowRect(hwnd)
        client_origin = win32gui.ClientToScreen(hwnd, (0, 0))

        offset_x = client_origin[0] - window_rect[0]
        offset_y = client_origin[1] - window_rect[1]

        client_x = capture_x - offset_x
        client_y = capture_y - offset_y

        lparam = (client_y << 16) | (client_x & 0xFFFF)

        WM_MOUSEMOVE = 0x0200
        WM_LBUTTONDOWN = 0x0201
        WM_LBUTTONUP = 0x0202
        MK_LBUTTON = 0x0001

        import time as time_module

        user32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lparam)
        time_module.sleep(0.05)

        r1 = user32.PostMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam)
        time_module.sleep(0.02)
        r2 = user32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lparam)

        print(f"[GROUP ACCEPT] [{hwnd}] Clic GAUCHE (PostMessageW) a client ({client_x}, {client_y}) -> r1={r1}, r2={r2}")
        return True
    except Exception as e:
        print(f"[GROUP ACCEPT] [{hwnd}] Erreur clic PostMessage: {e}")
        return False


def capture_full_window(hwnd: int) -> Optional[np.ndarray]:
    """
    Capture une fenêtre complète (contenu réel, pas l'écran)
    
    Args:
        hwnd: Handle de la fenêtre
        
    Returns:
        Image numpy BGR ou None
    """
    # Utilise la nouvelle fonction qui capture le contenu réel
    return capture_window_content(hwnd)


def detect_combat_status(hwnd: int, save_debug: bool = False) -> dict:
    """
    Détecte le statut de combat : déplacement, préparation, combat actif ou fin de combat
    
    Utilise le template matching pour trouver les images
    
    Args:
        hwnd: Handle de la fenêtre
        save_debug: Sauvegarde les captures pour debug
        
    Returns:
        dict avec:
        - status: GameStatus
        - preparation_rect: (x, y, w, h) si en préparation, None sinon
        - passe_tour_rect: (x, y, w, h) si en combat actif, None sinon
        - fin_combat: True si fin de combat détectée, False sinon
        - close_button_rect: (x, y, w, h) si bouton fermer détecté, None sinon
    """
    result = {
        "status": GameStatus.UNKNOWN,
        "preparation_rect": None,
        "passe_tour_rect": None,
        "fin_combat": False,
        "close_button_rect": None
    }
    
    if not OCR_AVAILABLE:
        print(f"[{hwnd}] OCR non disponible")
        return result
    
    # Charge les templates
    combat_template = load_combat_template()
    preparation_template = load_preparation_template()
    combat_lancer_template = load_combat_lancer_template()
    passe_tour_template = load_passe_tour_template()
    fin_combat_template = load_fin_combat_template()
    close_button_template = load_close_button_template()
    
    if combat_template is None:
        print(f"[{hwnd}] Template combat non chargé")
        return result
    
    # Capture la fenêtre (avec debug)
    screenshot = capture_window_content(hwnd, save_debug=save_debug, debug_name="combat_check")
    if screenshot is None:
        print(f"[{hwnd}] Capture échouée")
        return result
    
    try:
        # Template matching pour le combat
        combat_result = cv2.matchTemplate(screenshot, combat_template, cv2.TM_CCOEFF_NORMED)
        _, combat_score, _, _ = cv2.minMaxLoc(combat_result)
        
        print(f"[{hwnd}] Score combat: {combat_score:.3f} (seuil: {MATCH_THRESHOLD})")
        
        # Vérifie d'abord si fin de combat (priorité haute)
        if fin_combat_template is not None:
            try:
                fin_result = cv2.matchTemplate(screenshot, fin_combat_template, cv2.TM_CCOEFF_NORMED)
                _, fin_score, _, _ = cv2.minMaxLoc(fin_result)
                
                print(f"[{hwnd}] Score fin_combat: {fin_score:.3f} (seuil: {MATCH_THRESHOLD})")
                
                if fin_score >= MATCH_THRESHOLD:
                    print(f"[{hwnd}] -> FIN DE COMBAT DETECTEE!")
                    result["status"] = GameStatus.MOVING
                    result["fin_combat"] = True
                    
                    # Cherche le bouton "Fermer" pour pouvoir cliquer dessus
                    if close_button_template is not None:
                        try:
                            close_result = cv2.matchTemplate(screenshot, close_button_template, cv2.TM_CCOEFF_NORMED)
                            _, close_score, _, close_loc = cv2.minMaxLoc(close_result)
                            
                            print(f"[{hwnd}] Score bouton fermer: {close_score:.3f} (seuil: {MATCH_THRESHOLD})")
                            
                            if close_score >= MATCH_THRESHOLD:
                                close_h, close_w = close_button_template.shape[:2]
                                close_rect = (close_loc[0], close_loc[1], close_w, close_h)
                                result["close_button_rect"] = close_rect
                                print(f"[{hwnd}] -> BOUTON FERMER DETECTE! Position: {close_rect}")
                        except Exception as e:
                            print(f"[{hwnd}] Erreur détection bouton fermer: {e}")
                    
                    return result
            except Exception as e:
                print(f"[{hwnd}] Erreur détection fin_combat: {e}")
        
        # Si pas en combat, on est en déplacement
        if combat_score < MATCH_THRESHOLD:
            print(f"[{hwnd}] -> DEPLACEMENT")
            result["status"] = GameStatus.MOVING
            return result
        
        # En combat - vérifie si phase de préparation
        if preparation_template is not None:
            try:
                prep_result = cv2.matchTemplate(screenshot, preparation_template, cv2.TM_CCOEFF_NORMED)
                _, prep_score, _, prep_loc = cv2.minMaxLoc(prep_result)
                
                print(f"[{hwnd}] Score préparation: {prep_score:.3f} (seuil: {MATCH_THRESHOLD})")
                
                if prep_score >= MATCH_THRESHOLD:
                    # Calcule le rectangle de la zone de préparation
                    prep_h, prep_w = preparation_template.shape[:2]
                    prep_rect = (prep_loc[0], prep_loc[1], prep_w, prep_h)
                    print(f"[{hwnd}] -> EN COMBAT - PREPARATION (zone: {prep_rect})")
                    result["status"] = GameStatus.IN_COMBAT_PREPARATION
                    result["preparation_rect"] = prep_rect
                    return result
            except Exception as e:
                print(f"[{hwnd}] Erreur détection préparation: {e}")
        
        # Vérifie si combat lancé (tour actif)
        if combat_lancer_template is not None:
            try:
                lancer_result = cv2.matchTemplate(screenshot, combat_lancer_template, cv2.TM_CCOEFF_NORMED)
                _, lancer_score, _, _ = cv2.minMaxLoc(lancer_result)
                
                print(f"[{hwnd}] Score combat_lancer: {lancer_score:.3f} (seuil: {MATCH_THRESHOLD})")
                
                if lancer_score >= MATCH_THRESHOLD:
                    # Combat actif - cherche aussi le bouton passe tour
                    if passe_tour_template is not None:
                        try:
                            passe_result = cv2.matchTemplate(screenshot, passe_tour_template, cv2.TM_CCOEFF_NORMED)
                            _, passe_score, _, passe_loc = cv2.minMaxLoc(passe_result)
                            
                            print(f"[{hwnd}] Score passe_tour: {passe_score:.3f} (seuil: {MATCH_THRESHOLD})")
                            
                            if passe_score >= MATCH_THRESHOLD:
                                passe_h, passe_w = passe_tour_template.shape[:2]
                                passe_rect = (passe_loc[0], passe_loc[1], passe_w, passe_h)
                                result["passe_tour_rect"] = passe_rect
                                print(f"[{hwnd}] -> EN COMBAT ACTIF (passe_tour: {passe_rect})")
                        except Exception as e:
                            print(f"[{hwnd}] Erreur détection passe_tour: {e}")
                    
                    result["status"] = GameStatus.IN_COMBAT_ACTIVE
                    return result
            except Exception as e:
                print(f"[{hwnd}] Erreur détection combat_lancer: {e}")
        
        # En combat (générique, pas de phase spécifique détectée)
        print(f"[{hwnd}] -> EN COMBAT (générique)")
        result["status"] = GameStatus.IN_COMBAT
        return result
            
    except Exception as e:
        print(f"Erreur détection combat {hwnd}: {e}")
        import traceback
        traceback.print_exc()
        return result


def click_at_position(hwnd: int, x: int, y: int) -> bool:
    """
    Envoie un clic à une position dans une fenêtre
    
    Args:
        hwnd: Handle de la fenêtre
        x, y: Position relative à la fenêtre (en coordonnées client)
        
    Returns:
        True si le clic a été envoyé
    """
    try:
        import win32gui
        import win32api
        import win32con
        
        # Décalage pour les bordures Windows
        border_x = 8
        border_y = 31
        
        # Convertit les coordonnées de capture en coordonnées client
        client_x = x - border_x
        client_y = y - border_y
        
        # Construit le paramètre lParam (position)
        lParam = win32api.MAKELONG(client_x, client_y)
        
        # Envoie le clic (WM_LBUTTONDOWN puis WM_LBUTTONUP)
        win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lParam)
        win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lParam)
        
        print(f"[AutoClick] Clic envoyé à hwnd={hwnd} position=({client_x}, {client_y})")
        return True
        
    except Exception as e:
        print(f"[AutoClick] Erreur clic: {e}")
        return False


class MapDetectorWorker(QThread):
    """
    Worker thread pour la détection des coordonnées de carte et du statut de combat
    Met à jour périodiquement les coordonnées de toutes les fenêtres
    """
    
    coordinates_updated = pyqtSignal(int, object)  # hwnd, (x, y) ou None
    status_updated = pyqtSignal(int, object)  # hwnd, GameStatus
    preparation_zone_updated = pyqtSignal(int, object)  # hwnd, (x, y, w, h) ou None
    passe_tour_zone_updated = pyqtSignal(int, object)  # hwnd, (x, y, w, h) ou None
    fin_combat_detected = pyqtSignal(int)  # hwnd - émis quand fin de combat détectée
    close_button_clicked = pyqtSignal(int)  # hwnd - émis quand le bouton fermer est cliqué
    error_occurred = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._windows: list = []  # Liste des (hwnd, WindowInfo)
        self._mutex = QMutex()
        self._interval_normal = 3000  # Intervalle hors combat (ms)
        self._interval_combat = 200   # Intervalle en combat (ms) - scan rapide
        self._interval = self._interval_normal
        self._region = MAP_COORDS_REGION.copy()
        self._detect_combat = True  # Détecter le statut de combat
        self._any_in_combat = False  # Au moins une fenêtre en combat
        self._auto_close_combat = True  # Clic auto sur bouton Fermer en fin de combat
    
    def set_windows(self, windows: list) -> None:
        """Met à jour la liste des fenêtres à scanner"""
        self._mutex.lock()
        self._windows = [(w.hwnd, w) for w in windows]
        self._mutex.unlock()
    
    def set_region(self, region: dict) -> None:
        """Configure la région de capture"""
        self._mutex.lock()
        self._region = region.copy()
        self._mutex.unlock()
    
    def set_interval(self, ms: int) -> None:
        """Configure l'intervalle de scan hors combat"""
        self._interval_normal = max(1000, ms)
        if not self._any_in_combat:
            self._interval = self._interval_normal
    
    def set_combat_interval(self, ms: int) -> None:
        """Configure l'intervalle de scan en combat (plus rapide)"""
        self._interval_combat = max(100, ms)
        if self._any_in_combat:
            self._interval = self._interval_combat
    
    def set_detect_combat(self, enabled: bool) -> None:
        """Active/désactive la détection de combat"""
        self._detect_combat = enabled
    
    def set_auto_close_combat(self, enabled: bool) -> None:
        """Active/désactive le clic automatique sur le bouton Fermer en fin de combat"""
        self._auto_close_combat = enabled
    
    def run(self) -> None:
        """Boucle principale"""
        if not OCR_AVAILABLE:
            self.error_occurred.emit("OpenCV/numpy non disponible — detection impossible")
            return

        configure_tesseract()

        load_combat_template()
        load_preparation_template()
        load_combat_lancer_template()
        load_passe_tour_template()
        load_combat_auto_template()
        load_fin_combat_template()
        load_close_button_template()
        load_accept_group_template()
        
        self._running = True
        first_run = True  # Pour sauvegarder les captures au premier tour
        
        while self._running:
            self._mutex.lock()
            windows = self._windows.copy()
            region = self._region.copy()
            detect_combat = self._detect_combat
            self._mutex.unlock()
            
            # Reset du flag combat pour ce cycle
            any_in_combat = False
            
            for hwnd, window_info in windows:
                if not self._running:
                    break
                
                try:
                    if TESSERACT_OK:
                        coords = get_map_coordinates(hwnd, region, save_debug=first_run)
                        self.coordinates_updated.emit(hwnd, coords)
                    
                    # Détection du statut de combat (avec debug au premier tour)
                    if detect_combat:
                        combat_result = detect_combat_status(hwnd, save_debug=first_run)
                        status = combat_result["status"]
                        prep_rect = combat_result["preparation_rect"]
                        passe_tour_rect = combat_result["passe_tour_rect"]
                        fin_combat = combat_result["fin_combat"]
                        close_button_rect = combat_result["close_button_rect"]
                        
                        self.status_updated.emit(hwnd, status)
                        self.preparation_zone_updated.emit(hwnd, prep_rect)
                        self.passe_tour_zone_updated.emit(hwnd, passe_tour_rect)
                        
                        # Émet le signal de fin de combat si détecté
                        if fin_combat:
                            self.fin_combat_detected.emit(hwnd)
                            
                            # Clic automatique sur le bouton "Fermer" si activé et détecté
                            if self._auto_close_combat and close_button_rect:
                                # Calcule le centre du bouton pour le clic
                                btn_x = close_button_rect[0] + close_button_rect[2] // 2
                                btn_y = close_button_rect[1] + close_button_rect[3] // 2
                                
                                print(f"[{hwnd}] Auto-clic sur bouton Fermer à ({btn_x}, {btn_y})")
                                if click_at_position(hwnd, btn_x, btn_y):
                                    self.close_button_clicked.emit(hwnd)
                                    # Petit délai pour éviter les clics multiples
                                    self.msleep(500)
                        
                        # Vérifie si cette fenêtre est en combat
                        if status in (GameStatus.IN_COMBAT, GameStatus.IN_COMBAT_PREPARATION, GameStatus.IN_COMBAT_ACTIVE):
                            any_in_combat = True
                        
                except Exception as e:
                    print(f"Erreur détection {hwnd}: {e}")
                    import traceback
                    traceback.print_exc()
            
            first_run = False  # Ne sauvegarde plus après le premier tour
            
            # Ajuste l'intervalle selon le statut de combat
            if any_in_combat != self._any_in_combat:
                self._any_in_combat = any_in_combat
                if any_in_combat:
                    self._interval = self._interval_combat
                    print(f"[MapDetector] Combat détecté - intervalle: {self._interval}ms")
                else:
                    self._interval = self._interval_normal
                    print(f"[MapDetector] Hors combat - intervalle: {self._interval}ms")
            
            # Attend avant le prochain scan
            self.msleep(self._interval)
    
    def stop(self) -> None:
        """Arrête le worker"""
        self._running = False
        self.quit()
        self.wait(2000)


class MapDetector(QObject):
    """
    Gestionnaire de détection des coordonnées de carte et du statut de combat
    
    Signals:
        map_updated: Émis quand les coordonnées d'une fenêtre sont mises à jour (hwnd, coords_str)
        status_updated: Émis quand le statut de combat change (hwnd, status_str)
        preparation_zone_updated: Émis quand la zone de préparation change (hwnd, rect ou None)
        passe_tour_zone_updated: Émis quand la zone passe tour change (hwnd, rect ou None)
        detection_started: Émis quand la détection démarre
        detection_stopped: Émis quand la détection s'arrête
    """
    
    map_updated = pyqtSignal(int, str)  # hwnd, "x, y" ou "?"
    status_updated = pyqtSignal(int, str)  # hwnd, "⚔️ Combat" ou "🚶 Déplacement"
    preparation_zone_updated = pyqtSignal(int, object)  # hwnd, (x, y, w, h) ou None
    passe_tour_zone_updated = pyqtSignal(int, object)  # hwnd, (x, y, w, h) ou None
    fin_combat_detected = pyqtSignal(int)  # hwnd - émis quand fin de combat détectée
    close_button_clicked = pyqtSignal(int)  # hwnd - émis quand le bouton fermer est cliqué auto
    detection_started = pyqtSignal()
    detection_stopped = pyqtSignal()
    
    def __init__(self, window_manager: 'WindowManager', parent=None):
        super().__init__(parent)
        self._window_manager = window_manager
        self._worker: Optional[MapDetectorWorker] = None
        self._enabled = False
        self._coordinates: dict[int, Tuple[int, int]] = {}  # hwnd -> (x, y)
        self._statuses: dict[int, GameStatus] = {}  # hwnd -> GameStatus
        self._preparation_zones: dict[int, Optional[Tuple[int, int, int, int]]] = {}  # hwnd -> (x, y, w, h)
        self._passe_tour_zones: dict[int, Optional[Tuple[int, int, int, int]]] = {}  # hwnd -> (x, y, w, h)
        self._last_known_passe_tour_zone: dict[int, Tuple[int, int, int, int]] = {}  # fallback quand None
        self._region = MAP_COORDS_REGION.copy()
    
    @property
    def is_available(self) -> bool:
        """L'OCR est-il disponible"""
        return OCR_AVAILABLE
    
    @property
    def is_running(self) -> bool:
        """La détection est-elle active"""
        return self._enabled
    
    def set_region(self, x: int, y: int, width: int, height: int) -> None:
        """Configure la région de capture des coordonnées"""
        self._region = {
            "x": x,
            "y": y,
            "width": width,
            "height": height
        }
        if self._worker:
            self._worker.set_region(self._region)
    
    def start(self, interval_ms: int = 1000) -> bool:
        """
        Démarre la détection automatique
        
        Args:
            interval_ms: Intervalle entre les mises à jour
            
        Returns:
            True si démarré
        """
        if not OCR_AVAILABLE:
            print("OCR non disponible")
            return False
        
        if self._enabled:
            return True
        
        self._worker = MapDetectorWorker(self)
        self._worker.coordinates_updated.connect(self._on_coordinates_updated)
        self._worker.status_updated.connect(self._on_status_updated)
        self._worker.preparation_zone_updated.connect(self._on_preparation_zone_updated)
        self._worker.passe_tour_zone_updated.connect(self._on_passe_tour_zone_updated)
        self._worker.fin_combat_detected.connect(self._on_fin_combat_detected)
        self._worker.close_button_clicked.connect(self._on_close_button_clicked)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.set_windows(self._window_manager.windows)
        self._worker.set_region(self._region)
        self._worker.set_interval(interval_ms)
        self._worker.start()
        
        self._enabled = True
        self.detection_started.emit()
        
        # Met à jour les fenêtres quand la liste change
        self._window_manager.windows_changed.connect(self._update_windows)
        
        return True
    
    def stop(self) -> None:
        """Arrête la détection"""
        if not self._enabled:
            return
        
        self._enabled = False
        
        if self._worker:
            self._worker.stop()
            self._worker = None
        
        try:
            self._window_manager.windows_changed.disconnect(self._update_windows)
        except Exception:
            pass
        
        self.detection_stopped.emit()
    
    def _update_windows(self) -> None:
        """Met à jour la liste des fenêtres dans le worker"""
        if self._worker:
            self._worker.set_windows(self._window_manager.windows)
    
    def _on_coordinates_updated(self, hwnd: int, coords: Optional[Tuple[int, int]]) -> None:
        """Callback quand des coordonnées sont détectées"""
        if coords:
            self._coordinates[hwnd] = coords
            coords_str = f"[{coords[0]}, {coords[1]}]"
        else:
            coords_str = "?"
        
        self.map_updated.emit(hwnd, coords_str)
    
    def _on_status_updated(self, hwnd: int, status: GameStatus) -> None:
        """Callback quand le statut de combat change"""
        self._statuses[hwnd] = status
        
        status_map = {
            GameStatus.UNKNOWN: "",
            GameStatus.IN_COMBAT: "⚔️ Combat",
            GameStatus.IN_COMBAT_PREPARATION: "⚔️ Combat - Préparation",
            GameStatus.IN_COMBAT_ACTIVE: "⚔️ Combat - Tour actif",
            GameStatus.MOVING: "🚶 Déplacement"
        }
        status_str = status_map.get(status, "")
        
        self.status_updated.emit(hwnd, status_str)
    
    def _on_preparation_zone_updated(self, hwnd: int, rect: Optional[Tuple[int, int, int, int]]) -> None:
        """Callback quand la zone de préparation change"""
        self._preparation_zones[hwnd] = rect
        self.preparation_zone_updated.emit(hwnd, rect)
    
    def _on_passe_tour_zone_updated(self, hwnd: int, rect: Optional[Tuple[int, int, int, int]]) -> None:
        """Callback quand la zone passe tour change"""
        self._passe_tour_zones[hwnd] = rect
        if rect is not None:
            self._last_known_passe_tour_zone[hwnd] = rect
        self.passe_tour_zone_updated.emit(hwnd, rect)
    
    def _on_fin_combat_detected(self, hwnd: int) -> None:
        """Callback quand la fin de combat est détectée"""
        print(f"[MapDetector] Fin de combat détectée pour hwnd={hwnd}")
        self.fin_combat_detected.emit(hwnd)
    
    def _on_close_button_clicked(self, hwnd: int) -> None:
        """Callback quand le bouton fermer est cliqué automatiquement"""
        print(f"[MapDetector] Bouton Fermer cliqué automatiquement pour hwnd={hwnd}")
        self.close_button_clicked.emit(hwnd)
    
    def _on_error(self, error: str) -> None:
        """Callback en cas d'erreur"""
        print(f"MapDetector error: {error}")
    
    def get_preparation_zone(self, hwnd: int) -> Optional[Tuple[int, int, int, int]]:
        """Récupère la zone de préparation d'une fenêtre (x, y, w, h)"""
        return self._preparation_zones.get(hwnd)
    
    def get_passe_tour_zone(self, hwnd: int) -> Optional[Tuple[int, int, int, int]]:
        """Récupère la zone du bouton passe tour d'une fenêtre (x, y, w, h)"""
        return self._passe_tour_zones.get(hwnd)
    
    def is_point_in_preparation_zone(self, hwnd: int, x: int, y: int) -> bool:
        """Vérifie si un point est dans la zone de préparation d'une fenêtre
        
        Note: Compense le décalage dû aux bordures de fenêtre Windows.
        La zone détectée est en coordonnées de capture (avec bordures),
        mais le clic est en coordonnées client (sans bordures).
        """
        zone = self._preparation_zones.get(hwnd)
        if not zone:
            return False
        
        zx, zy, zw, zh = zone
        
        # Décalage pour les bordures Windows (environ 8px horizontal, 31px vertical pour la barre de titre)
        border_x = 8
        border_y = 31
        
        # Ajuste la zone en soustrayant les bordures
        adjusted_x = zx - border_x
        adjusted_y = zy - border_y
        
        # Marge de tolérance réduite (20 pixels)
        margin = 20
        
        in_zone = (adjusted_x - margin <= x <= adjusted_x + zw + margin and 
                   adjusted_y - margin <= y <= adjusted_y + zh + margin)
        
        if in_zone:
            print(f"[MapDetector] Clic dans zone préparation: clic({x},{y}) zone_ajustée({adjusted_x},{adjusted_y},{zw},{zh})")
        
        return in_zone
    
    def is_point_in_passe_tour_zone(self, hwnd: int, x: int, y: int) -> bool:
        """Vérifie si un point est dans la zone du bouton passe tour d'une fenêtre
        
        Note: Compense le décalage dû aux bordures de fenêtre Windows.
        La zone détectée est en coordonnées de capture (avec bordures),
        mais le clic est en coordonnées client (sans bordures).
        """
        zone = self._passe_tour_zones.get(hwnd)
        if not zone:
            zone = self._last_known_passe_tour_zone.get(hwnd)
        if not zone:
            return False
        
        zx, zy, zw, zh = zone
        
        border_x = 8
        border_y = 31
        
        adjusted_x = zx - border_x
        adjusted_y = zy - border_y
        
        margin = 20
        
        in_zone = (adjusted_x - margin <= x <= adjusted_x + zw + margin and 
                   adjusted_y - margin <= y <= adjusted_y + zh + margin)
        
        if in_zone:
            print(f"[MapDetector] Clic dans zone passe_tour: clic({x},{y}) zone_ajustée({adjusted_x},{adjusted_y},{zw},{zh}) margin={margin}")
        
        return in_zone
    
    def are_all_in_combat(self) -> bool:
        """Vérifie si toutes les fenêtres actives sont en combat (combat, préparation ou actif)"""
        active_windows = self._window_manager.active_windows
        if not active_windows:
            return False
        
        for window in active_windows:
            status = self._statuses.get(window.hwnd)
            if status not in (GameStatus.IN_COMBAT, GameStatus.IN_COMBAT_PREPARATION, GameStatus.IN_COMBAT_ACTIVE):
                return False
        return True
    
    def are_all_in_preparation(self) -> bool:
        """Vérifie si toutes les fenêtres actives sont en phase de préparation"""
        active_windows = self._window_manager.active_windows
        if not active_windows:
            return False
        
        for window in active_windows:
            status = self._statuses.get(window.hwnd)
            if status != GameStatus.IN_COMBAT_PREPARATION:
                return False
        return True
    
    def get_coordinates(self, hwnd: int) -> Optional[Tuple[int, int]]:
        """Récupère les dernières coordonnées connues d'une fenêtre"""
        return self._coordinates.get(hwnd)
    
    def get_coordinates_str(self, hwnd: int) -> str:
        """Récupère les coordonnées sous forme de string"""
        coords = self._coordinates.get(hwnd)
        if coords:
            return f"[{coords[0]}, {coords[1]}]"
        return "?"
    
    def detect_single(self, hwnd: int) -> Optional[Tuple[int, int]]:
        """
        Détecte les coordonnées d'une seule fenêtre (synchrone)
        
        Utile pour un test ponctuel
        """
        return get_map_coordinates(hwnd, self._region)

