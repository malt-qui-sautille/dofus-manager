"""Lancement asynchrone de la verification de mise a jour + dialogue PyQt6."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox, QWidget

from .constants import APP_VERSION, UPDATE_CHECK_ON_START
from .update_checker import (
    ReleaseInfo,
    download_asset,
    fetch_latest_release,
    is_frozen_executable,
    should_offer_update,
)


def _skip_by_env() -> bool:
    return os.environ.get("DOFUS_MANAGER_SKIP_UPDATE", "").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


class _FetchReleaseThread(QThread):
    finished_ok = pyqtSignal(object)

    def run(self) -> None:
        self.finished_ok.emit(fetch_latest_release())


def maybe_check_updates_on_startup(parent: QWidget | None = None) -> None:
    """
    Si exe PyInstaller + verification activee + repo configure : thread API GitHub puis dialogue.
    """
    if _skip_by_env():
        return
    if not UPDATE_CHECK_ON_START:
        return
    if not is_frozen_executable():
        return

    from .update_checker import get_update_github_repo

    if not get_update_github_repo():
        return

    thread = _FetchReleaseThread(parent)

    def on_done(info: object) -> None:
        thread.deleteLater()
        if not isinstance(info, ReleaseInfo):
            return
        if not should_offer_update(info, APP_VERSION):
            return
        _show_update_dialog(parent, info)

    thread.finished_ok.connect(on_done)
    thread.start()


def _show_update_dialog(parent: QWidget | None, info: ReleaseInfo) -> None:
    title = "Mise a jour disponible"
    msg = (
        f"Une nouvelle version est disponible sur GitHub.\n\n"
        f"Version install\u00e9e : {APP_VERSION}\n"
        f"Derni\u00e8re release : {info.tag_version}\n\n"
    )
    if info.body:
        msg += f"Notes :\n{info.body}\n\n"
    msg += "Ouvrir la page de la release pour telecharger ?"

    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(msg)
    open_page = box.addButton("Ouvrir la page GitHub", QMessageBox.ButtonRole.AcceptRole)
    dl = None
    if info.download_url and info.download_name:
        dl = box.addButton("Telecharger le fichier", QMessageBox.ButtonRole.ActionRole)
    box.addButton("Plus tard", QMessageBox.ButtonRole.RejectRole)
    box.exec()

    clicked = box.clickedButton()
    if clicked == open_page:
        QDesktopServices.openUrl(QUrl(info.html_url))
    elif dl is not None and clicked == dl and info.download_url and info.download_name:
        dest_dir = Path.home() / "Downloads"
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            dest_dir = Path(tempfile.gettempdir())
        dest = dest_dir / info.download_name
        ok = download_asset(info.download_url, str(dest))
        if ok:
            QMessageBox.information(
                parent,
                "Telechargement",
                f"Fichier enregistr\u00e9 :\n{dest}\n\n"
                "Fermez l'application puis installez ou remplacez les fichiers selon les instructions de la release.",
            )
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(dest_dir)))
        else:
            QMessageBox.warning(
                parent,
                "Echec",
                "Le telechargement a echoue. Ouvrez la page GitHub pour telecharger manuellement.",
            )
            QDesktopServices.openUrl(QUrl(info.html_url))
