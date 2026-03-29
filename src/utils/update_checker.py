"""
Verification des mises a jour via GitHub Releases (API publique, sans token).
Compare la version locale (APP_VERSION) au tag de la derniere release.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional

import os

from .constants import APP_NAME, APP_VERSION, UPDATE_ASSET_NAME_CONTAINS, UPDATE_GITHUB_REPO


GITHUB_API_LATEST = "https://api.github.com/repos/{owner}/{repo}/releases/latest"
USER_AGENT = f"{APP_NAME.replace(' ', '-')}/{APP_VERSION}"


@dataclass
class ReleaseInfo:
    tag_version: str
    html_url: str
    body: str
    """URL directe du premier asset correspondant (zip ou exe), sinon None."""
    download_url: Optional[str]
    download_name: Optional[str]


def is_frozen_executable() -> bool:
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "executable"))


def _parse_version_tuple(s: str) -> tuple[int, ...]:
    s = (s or "").strip().lstrip("vV")
    parts: list[int] = []
    for chunk in s.split("."):
        num = "".join(c for c in chunk if c.isdigit())
        if not num:
            break
        parts.append(int(num))
    return tuple(parts) if parts else (0,)


def remote_is_newer(remote_tag: str, local_version: str) -> bool:
    r, l = _parse_version_tuple(remote_tag), _parse_version_tuple(local_version)
    n = max(len(r), len(l))
    r = r + (0,) * (n - len(r))
    l = l + (0,) * (n - len(l))
    return r > l


def _parse_repo(full: str) -> Optional[tuple[str, str]]:
    full = (full or "").strip()
    if "/" not in full:
        return None
    owner, repo = full.split("/", 1)
    owner, repo = owner.strip(), repo.strip().rstrip("/")
    if not owner or not repo:
        return None
    return owner, repo


def _pick_asset(assets: list[dict[str, Any]], name_contains: str) -> Optional[dict[str, Any]]:
    if not assets:
        return None
    needle = (name_contains or "").lower()
    if needle:
        for a in assets:
            n = (a.get("name") or "").lower()
            if needle in n:
                return a
    # Sinon : premier .zip puis premier .exe
    for a in assets:
        n = (a.get("name") or "").lower()
        if n.endswith(".zip"):
            return a
    for a in assets:
        n = (a.get("name") or "").lower()
        if n.endswith(".exe"):
            return a
    return assets[0]


def get_update_github_repo() -> str:
    return (os.environ.get("DOFUS_MANAGER_GITHUB_REPO") or "").strip() or (
        UPDATE_GITHUB_REPO or ""
    ).strip()


def fetch_latest_release() -> Optional[ReleaseInfo]:
    """
    Interroge GitHub. Retourne None si repo non configure, erreur reseau, ou pas de release.
    """
    parsed = _parse_repo(get_update_github_repo())
    if not parsed:
        return None
    owner, repo = parsed
    url = GITHUB_API_LATEST.format(owner=owner, repo=repo)
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError):
        return None

    try:
        data: dict[str, Any] = json.loads(raw)
    except json.JSONDecodeError:
        return None

    tag = data.get("tag_name") or data.get("name") or ""
    html_url = data.get("html_url") or ""
    body = (data.get("body") or "").strip()
    assets = data.get("assets") or []
    asset = _pick_asset(assets, UPDATE_ASSET_NAME_CONTAINS)
    dl_url = asset.get("browser_download_url") if asset else None
    dl_name = asset.get("name") if asset else None
    if not tag or not html_url:
        return None

    return ReleaseInfo(
        tag_version=tag,
        html_url=html_url,
        body=body[:800] + ("…" if len(body) > 800 else ""),
        download_url=dl_url,
        download_name=dl_name,
    )


def should_offer_update(info: ReleaseInfo, local_version: str = APP_VERSION) -> bool:
    return remote_is_newer(info.tag_version, local_version)


def download_asset(url: str, destination: str, timeout: int = 120) -> bool:
    """Telecharge une URL (ex. asset GitHub) vers un fichier."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        with open(destination, "wb") as f:
            f.write(data)
        return True
    except (urllib.error.URLError, OSError):
        return False
