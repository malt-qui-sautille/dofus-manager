"""Miniature fenetre Dofus pour l'overlay compact (PrintWindow via map_detector)."""

from typing import Optional

import numpy as np
from PyQt6.QtGui import QImage, QPixmap

from .constants import COMPACT_THUMB_CAPTURE_MAX_PX


def _letterbox_square_bgr(bgr: np.ndarray, side: int) -> np.ndarray:
    """Redimensionne en conservant le ratio, centre sur un carre side x side (fond sombre)."""
    import cv2 as _cv2

    h, w = bgr.shape[:2]
    if h < 1 or w < 1 or side < 8:
        return bgr
    scale = side / max(w, h)
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    interp = _cv2.INTER_AREA if scale < 1.0 else _cv2.INTER_LINEAR
    small = _cv2.resize(bgr, (nw, nh), interpolation=interp)
    out = np.zeros((side, side, 3), dtype=np.uint8)
    out[:] = (30, 24, 20)
    y0 = (side - nh) // 2
    x0 = (side - nw) // 2
    out[y0 : y0 + nh, x0 : x0 + nw] = small
    return out


def hwnd_to_thumbnail_pixmap(
    hwnd: int,
    max_edge_logical: int,
    device_pixel_ratio: float = 1.0,
) -> Optional[QPixmap]:
    """
    Capture la fenetre et retourne un QPixmap carre (taille logique max_edge_logical).
    Resolution physique x DPR + INTER_AREA pour reduire le blocage / le flou.
    """
    if hwnd <= 0 or max_edge_logical < 12:
        return None
    try:
        from ..core.map_detector import capture_window_content, OCR_AVAILABLE
    except ImportError:
        return None
    if not OCR_AVAILABLE:
        return None

    dpr = max(1.0, float(device_pixel_ratio))
    physical_side = int(round(max_edge_logical * dpr))
    physical_side = max(32, min(physical_side, COMPACT_THUMB_CAPTURE_MAX_PX))

    arr = capture_window_content(hwnd)
    if arr is None or arr.size == 0:
        return None
    h, w = arr.shape[:2]
    if h < 2 or w < 2:
        return None

    square = _letterbox_square_bgr(arr, physical_side)
    import cv2 as _cv2

    rgb = _cv2.cvtColor(square, _cv2.COLOR_BGR2RGB)
    rgb = np.ascontiguousarray(rgb)
    qh, qw, _ = rgb.shape
    qimg = QImage(rgb.data, qw, qh, 3 * qw, QImage.Format.Format_RGB888)
    pm = QPixmap.fromImage(qimg.copy())
    pm.setDevicePixelRatio(dpr)
    return pm
