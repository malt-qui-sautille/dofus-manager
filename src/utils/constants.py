"""
Constantes Windows API et application
"""

# Nombre max de fenetres Dofus gerees en meme temps (overlay compact, synchro)
MAX_DO_WINDOWS = 9

# Overlay compact : rafraichissement miniatures + hauteur de ligne (pas de lignes geantes / scroll inutile)
COMPACT_THUMB_REFRESH_MS = 300
COMPACT_LIST_ROW_MIN = 36
COMPACT_LIST_ROW_MAX = 44
COMPACT_THUMB_CAPTURE_MAX_PX = 512  # plafond capture redimensionnee (perf / memoire)

# --- Colonnes overlay compact : ajuster ici largeurs fixes et poids du nom ---
# Ordre (# / couronne), icone classe, nom (stretch), apercu, statut, pierre d'ame, initiative
COMPACT_COL_ORDER_W = 30
COMPACT_COL_CLASS_W = 22
COMPACT_COL_NAME_STRETCH = 1  # plus grand = le nom absorbe plus d'espace horizontal restant
COMPACT_COL_STATUS_W = 52
COMPACT_COL_SOUL_W = 18
COMPACT_COL_INIT_SPIN_W = 44  # largeur du QSpinBox initiative

# Miniature : s'adapte a la hauteur de ligne ET a la largeur de la liste (le cote = min des deux budgets)
COMPACT_THUMB_FRAC_LIST_WIDTH = 0.16  # budget horizontal max ~ fraction de la largeur viewport liste
COMPACT_THUMB_FRAC_ROW_HEIGHT = 0.88  # budget vertical max ~ fraction de la hauteur de ligne
COMPACT_THUMB_SIDE_MIN = 22
COMPACT_THUMB_SIDE_ABS_MAX = 120  # plafond affichage (perf / lisibilite)

# ============================================================
# Constantes Windows Messages
# ============================================================

# Mouse messages
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_RBUTTONDBLCLK = 0x0206
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MBUTTONDBLCLK = 0x0209
WM_MOUSEWHEEL = 0x020A

# Mouse button virtual keys
MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MK_MBUTTON = 0x0010

# Keyboard messages
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102

# Window messages
WM_ACTIVATE = 0x0006
WM_SETFOCUS = 0x0007
WM_KILLFOCUS = 0x0008
WM_CLOSE = 0x0010

# ============================================================
# Constantes SetWindowPos
# ============================================================

HWND_TOP = 0
HWND_BOTTOM = 1
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOREDRAW = 0x0008
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
SWP_HIDEWINDOW = 0x0080
SWP_NOCOPYBITS = 0x0100
SWP_NOOWNERZORDER = 0x0200
SWP_NOSENDCHANGING = 0x0400

# ============================================================
# Constantes GetWindowLong
# ============================================================

GWL_STYLE = -16
GWL_EXSTYLE = -20

WS_VISIBLE = 0x10000000
WS_BORDER = 0x00800000
WS_CAPTION = 0x00C00000

# ============================================================
# Constantes ShowWindow
# ============================================================

SW_HIDE = 0
SW_SHOWNORMAL = 1
SW_SHOWMINIMIZED = 2
SW_SHOWMAXIMIZED = 3
SW_SHOWNOACTIVATE = 4
SW_SHOW = 5
SW_MINIMIZE = 6
SW_SHOWMINNOACTIVE = 7
SW_SHOWNA = 8
SW_RESTORE = 9
SW_SHOWDEFAULT = 10

# ============================================================
# Constantes Application
# ============================================================

APP_NAME = "Dofus Retro Manager"
APP_VERSION = "1.0.0"
APP_AUTHOR = "DofusManager"

# --- Mises a jour (GitHub Releases) ---
# Renseigne "proprietaire/nom-du-repo" apres publication sur GitHub (ex. "monuser/dofus-manager").
# Laisser vide pour desactiver la verification (dev / exe sans repo).
# Surcharge possible : variable d'environnement DOFUS_MANAGER_GITHUB_REPO
UPDATE_GITHUB_REPO = ""
# Sous-chaine pour choisir l'asset a telecharger (nom du fichier sur la release). Ex. "DofusManager" ou ".zip"
UPDATE_ASSET_NAME_CONTAINS = "DofusManager"
UPDATE_CHECK_ON_START = True

# Nom de fenêtre recherché
DOFUS_WINDOW_TITLE = "Dofus Retro"

# Délais par défaut (ms)
DEFAULT_DELAY_MIN = 10
DEFAULT_DELAY_MAX = 40
DEFAULT_SCAN_INTERVAL = 1000  # Intervalle de vérification des fenêtres

# Limites
MAX_WINDOWS = 8  # Nombre maximum de fenêtres gérées
MAX_ZONES = 50   # Nombre maximum de zones par profil
MAX_PROFILES = 20  # Nombre maximum de profils

# Dimensions par défaut fenêtre Dofus
DEFAULT_DOFUS_WIDTH = 950
DEFAULT_DOFUS_HEIGHT = 720

# ============================================================
# Constantes Chemins
# ============================================================

CONFIG_FILENAME = "config.json"
PROFILES_FOLDER = "profiles"
LOGS_FOLDER = "logs"

# ============================================================
# Touches clavier (virtual key codes)
# ============================================================

VK_CODES = {
    'F1': 0x70, 'F2': 0x71, 'F3': 0x72, 'F4': 0x73,
    'F5': 0x74, 'F6': 0x75, 'F7': 0x76, 'F8': 0x77,
    'F9': 0x78, 'F10': 0x79, 'F11': 0x7A, 'F12': 0x7B,
    'ESC': 0x1B, 'TAB': 0x09, 'SPACE': 0x20,
    'ENTER': 0x0D, 'BACKSPACE': 0x08, 'DELETE': 0x2E,
    'INSERT': 0x2D, 'HOME': 0x24, 'END': 0x23,
    'PAGEUP': 0x21, 'PAGEDOWN': 0x22,
    'LEFT': 0x25, 'UP': 0x26, 'RIGHT': 0x27, 'DOWN': 0x28,
    'CTRL': 0x11, 'ALT': 0x12, 'SHIFT': 0x10,
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    'A': 0x41, 'B': 0x42, 'C': 0x43, 'D': 0x44, 'E': 0x45,
    'F': 0x46, 'G': 0x47, 'H': 0x48, 'I': 0x49, 'J': 0x4A,
    'K': 0x4B, 'L': 0x4C, 'M': 0x4D, 'N': 0x4E, 'O': 0x4F,
    'P': 0x50, 'Q': 0x51, 'R': 0x52, 'S': 0x53, 'T': 0x54,
    'U': 0x55, 'V': 0x56, 'W': 0x57, 'X': 0x58, 'Y': 0x59,
    'Z': 0x5A
}

# Mapping inverse
KEY_NAMES = {v: k for k, v in VK_CODES.items()}

