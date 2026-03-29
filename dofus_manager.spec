# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec pour Dofus Manager.
Build : pyinstaller dofus_manager.spec
"""

import os
import sys

block_cipher = None
ROOT = os.path.abspath(".")


def _resolve_app_icon():
    """
    Icône de l'exe : priorité .ico, sinon conversion depuis .png (Windows).
    Fichiers attendus : resources/icons/icon.ico ou icon.png, ou icon.ico / icon.png à la racine.
    """
    ico_candidates = [
        os.path.join(ROOT, "resources", "icons", "icon.ico"),
        os.path.join(ROOT, "icon.ico"),
    ]
    png_candidates = [
        os.path.join(ROOT, "resources", "icons", "icon.png"),
        os.path.join(ROOT, "resources", "icons", "Icon.png"),
        os.path.join(ROOT, "icon.png"),
        os.path.join(ROOT, "Icon.png"),
    ]
    for p in ico_candidates:
        if os.path.isfile(p):
            return p
    for p in png_candidates:
        if not os.path.isfile(p):
            continue
        try:
            from PIL import Image

            cache_dir = os.path.join(ROOT, "build")
            os.makedirs(cache_dir, exist_ok=True)
            cache_ico = os.path.join(cache_dir, "_app_icon_from_png.ico")
            src = Image.open(p).convert("RGBA")
            try:
                _resample = Image.Resampling.LANCZOS
            except AttributeError:
                _resample = Image.LANCZOS
            sizes_px = (256, 64, 48, 32, 16)
            frames = [src.resize((s, s), _resample) for s in sizes_px]
            frames[0].save(
                cache_ico,
                format="ICO",
                append_images=frames[1:],
            )
            return cache_ico
        except Exception:
            break
    return None


APP_ICON = _resolve_app_icon()

a = Analysis(
    ["main_compact.py"],
    pathex=[ROOT],
    binaries=[],
    datas=[
        # Images de detection (combat, groupe, etc.)
        ("images", "images"),
        # Table mapId -> coordonnees
        (os.path.join("src", "experimental", "map_positions.json"),
         os.path.join("src", "experimental")),
    ],
    hiddenimports=[
        # PyQt6
        "PyQt6.QtWidgets",
        "PyQt6.QtCore",
        "PyQt6.QtGui",
        # pywin32
        "win32gui",
        "win32api",
        "win32con",
        "win32ui",
        "pywintypes",
        # pynput
        "pynput",
        "pynput.mouse",
        "pynput.mouse._win32",
        "pynput.keyboard",
        "pynput.keyboard._win32",
        # OCR / vision
        "pytesseract",
        "cv2",
        "numpy",
        "mss",
        "mss.windows",
        # crypto (pour TLS MITM)
        "cryptography",
        # Pillow
        "PIL",
        "PIL.Image",
        # Modules internes
        "src",
        "src.core",
        "src.core.window_manager",
        "src.core.click_replicator",
        "src.core.input_listener",
        "src.core.map_detector",
        "src.core.combat_leader_manager",
        "src.core.zone_manager",
        "src.core.layout_manager",
        "src.core.hotkey_manager",
        "src.core.group_inviter",
        "src.models",
        "src.models.window_info",
        "src.models.zone",
        "src.models.profile",
        "src.ui",
        "src.ui.compact_overlay",
        "src.ui.zone_editor",
        "src.ui.manager_panel",
        "src.utils",
        "src.utils.config",
        "src.utils.constants",
        "src.utils.paths",
        "src.utils.window_thumb",
        "src.utils.update_checker",
        "src.utils.update_runner_qt",
        "src.experimental",
        "src.experimental.protocol_parser",
        "src.experimental.fritm_map_proxy",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Qt concurrents (Anaconda)
        "PyQt5", "PySide2", "PySide6",
        # Pas utilise (ne pas exclure email/http : requis par urllib — MAJ GitHub)
        "tkinter", "unittest",
        "frida", "fritm",
        # Gros packages Anaconda inutiles
        "torch", "tensorflow", "keras",
        "matplotlib", "scipy", "pandas",
        "sphinx", "docutils", "babel",
        "IPython", "jupyter", "notebook", "nbformat", "nbconvert",
        "pytest", "black", "jedi", "parso",
        "lxml", "zmq", "tornado", "pygments",
        "lib2to3", "chardet", "charset_normalizer",
        "nacl", "bcrypt",
        "pygame", "sklearn", "skimage",
    ],
    noarchive=False,
    optimize=0,
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DofusManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,       # pas de console noire
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=APP_ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DofusManager",
)
