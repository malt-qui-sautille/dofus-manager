"""
Invitation automatique de groupe Dofus Retro.

Le leader tape /invite NomPerso pour chaque membre du groupe,
puis les followers detectent et cliquent sur accepte_groupe.png.

Tout passe par PostMessage (injection arriere-plan, pas besoin de focus).
"""

import time
from typing import Optional, TYPE_CHECKING

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

import ctypes
import ctypes.wintypes as wt
import win32gui
import win32api
import win32con

if TYPE_CHECKING:
    from .window_manager import WindowManager

from ..models.window_info import WindowGroup, WindowStatus

# Coordonnees client de la zone de saisie du chat Dofus (resolution 1920x1009)
CHAT_INPUT_X = 142
CHAT_INPUT_Y = 1005

INVITE_DELAY_MS = 400
POLL_INTERVAL_MS = 250
POLL_TIMEOUT_MS = 30_000

VK_RETURN = 0x0D


# ── Injection helpers (PostMessage, arriere-plan) ─────────────────────

def _post_rclick(hwnd: int, x: int, y: int) -> None:
    """Injecte un clic droit a (x, y) client via PostMessage."""
    try:
        lp = win32api.MAKELONG(x, y)
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONDOWN, win32con.MK_RBUTTON, lp)
        time.sleep(0.02)
        win32gui.PostMessage(hwnd, win32con.WM_RBUTTONUP, 0, lp)
    except Exception as e:
        print(f"[GroupInviter] rclick error: {e}")


INPUT_KEYBOARD = 1
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_KEYUP = 0x0002


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [
            ("ki", KEYBDINPUT),
            ("mi", MOUSEINPUT),
            ("hi", HARDWAREINPUT),
        ]
    _anonymous_ = ("ii",)
    _fields_ = [("type", wt.DWORD), ("ii", _INPUT)]


def _send_key(vk: int = 0, scan: int = 0, flags: int = 0) -> int:
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=None)
    ret = ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))
    return ret


def _press_enter() -> None:
    _send_key(vk=VK_RETURN)
    _send_key(vk=VK_RETURN, flags=KEYEVENTF_KEYUP)


def _type_text(text: str) -> None:
    """Tape du texte via SendInput KEYEVENTF_UNICODE (requiert foreground)."""
    for char in text:
        _send_key(scan=ord(char), flags=KEYEVENTF_UNICODE)
        _send_key(scan=ord(char), flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
        time.sleep(0.015)


def _send_invite_command(hwnd: int, name: str) -> None:
    """
    Sequence complete d'envoi d'une commande /invite sur une fenetre :
    1. Clic droit sur la zone chat pour placer le curseur
    2. Tape /invite NomPerso
    3. Appuie sur Entree
    """
    _post_rclick(hwnd, CHAT_INPUT_X, CHAT_INPUT_Y)
    time.sleep(0.8)
    _press_enter()
    time.sleep(0.3)
    _type_text(f"/invite {name}")
    time.sleep(0.05)
    _press_enter()


# ── GroupInviter ──────────────────────────────────────────────────────


class GroupInviter(QObject):
    """
    Envoie /invite pour chaque membre du groupe puis attend
    que chaque follower clique sur accepte_groupe.png.

    Signals:
        invite_started:   Emis au debut du processus
        invite_completed: Emis quand tous ont accepte ou timeout
        invite_progress:  (accepted_count, total_count) progression
    """

    invite_started = pyqtSignal()
    invite_completed = pyqtSignal(bool)
    invite_progress = pyqtSignal(int, int)

    def __init__(
        self,
        window_manager: "WindowManager",
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._wm = window_manager

        self._poll_timer: Optional[QTimer] = None
        self._pending_hwnds: list[int] = []
        self._total_followers = 0
        self._accepted_count = 0
        self._elapsed_ms = 0
        self._busy = False

    @property
    def is_busy(self) -> bool:
        return self._busy

    # ── Public API ────────────────────────────────────────────────────

    def invite_group(self, group: WindowGroup = WindowGroup.NONE) -> bool:
        """
        Lance le processus d'invitation par injection arriere-plan.

        Si *group* est NONE, invite tous les followers.
        Sinon, invite uniquement les followers du meme groupe.
        """
        if self._busy:
            print("[GroupInviter] Deja en cours d'execution")
            return False

        leader = self._wm.leader
        if not leader:
            print("[GroupInviter] Aucun leader defini")
            return False

        if group != WindowGroup.NONE:
            followers = [
                w for w in self._wm.windows
                if w.status == WindowStatus.FOLLOWER and w.group == group
            ]
        else:
            followers = self._wm.followers

        if not followers:
            print("[GroupInviter] Aucun follower a inviter")
            return False

        self._busy = True
        self.invite_started.emit()

        follower_names = [f.display_name for f in followers]
        print(f"[GroupInviter] Invitation de {follower_names} via leader '{leader.display_name}' (hwnd={leader.hwnd})")

        # Phase 1 : bring_to_front + envoi des /invite
        self._wm.bring_to_front(leader)
        time.sleep(0.3)

        for name in follower_names:
            _send_invite_command(leader.hwnd, name)
            time.sleep(INVITE_DELAY_MS / 1000)
            print(f"[GroupInviter] /invite {name} injecte")

        # Phase 2 : polling acceptation sur les followers
        self._pending_hwnds = [f.hwnd for f in followers]
        self._total_followers = len(followers)
        self._accepted_count = 0
        self._elapsed_ms = 0

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(POLL_INTERVAL_MS)
        self._poll_timer.timeout.connect(self._poll_accept)
        self._poll_timer.start()

        print(f"[GroupInviter] Polling acceptation demarre ({self._total_followers} followers)")
        return True

    # ── Polling interne ───────────────────────────────────────────────

    def _poll_accept(self) -> None:
        from .map_detector import click_accept_group_on_window

        self._elapsed_ms += POLL_INTERVAL_MS

        still_pending: list[int] = []
        for hwnd in self._pending_hwnds:
            if click_accept_group_on_window(hwnd):
                self._accepted_count += 1
                print(f"[GroupInviter] [{hwnd}] Invitation acceptee ({self._accepted_count}/{self._total_followers})")
                self.invite_progress.emit(self._accepted_count, self._total_followers)
            else:
                still_pending.append(hwnd)

        self._pending_hwnds = still_pending

        if not self._pending_hwnds:
            self._finish(True)
        elif self._elapsed_ms >= POLL_TIMEOUT_MS:
            print(f"[GroupInviter] Timeout apres {POLL_TIMEOUT_MS/1000:.0f}s — {self._accepted_count}/{self._total_followers} acceptes")
            self._finish(False)

    def _finish(self, success: bool) -> None:
        if self._poll_timer:
            self._poll_timer.stop()
            self._poll_timer.deleteLater()
            self._poll_timer = None
        self._busy = False
        self.invite_completed.emit(success)
        print(f"[GroupInviter] Termine — succes={success}")

    def cancel(self) -> None:
        """Annule le processus en cours."""
        if self._busy:
            self._finish(False)
