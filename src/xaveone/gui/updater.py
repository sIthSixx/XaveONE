# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Automatic updates from GitHub Releases (no account or server of our own).

* :class:`UpdateChecker` asks GitHub for the newest published version.
* :class:`UpdateDownloader` downloads the installer and checks its size and
  SHA-256 against what GitHub publishes.
* :func:`launch_installer` runs it silently: the installer closes XaveONE,
  updates it in place and opens it again.

A portable copy (or running from the source code) cannot update itself, so
the interface offers the download page instead.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

REPO = "sIthSixx/XaveONE"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
_API = f"https://api.github.com/repos/{REPO}/releases?per_page=20"


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text or "")[:4])


def is_newer(remote: str, local: str) -> bool:
    a, b = version_tuple(remote), version_tuple(local)
    if not a or not b:
        return False
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)) > b + (0,) * (size - len(b))


def install_dir() -> Path | None:
    """Folder of an installed copy (made by the installer), else ``None``."""
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).parent
    return folder if (folder / "unins000.exe").exists() else None


def _request(url: str, user_agent: str, timeout_ms: int) -> QNetworkRequest:
    request = QNetworkRequest(QUrl(url))
    request.setRawHeader(b"User-Agent", user_agent.encode())
    request.setTransferTimeout(timeout_ms)
    request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
    return request


def pick_release(releases: list[dict], current: str) -> dict | None:
    """The newest published release newer than ``current``, as update info."""
    best: dict | None = None
    for release in releases:
        if release.get("draft"):
            continue
        tag = release.get("tag_name", "")
        if not is_newer(tag, current):
            continue
        if best is None or is_newer(tag, best.get("tag_name", "")):
            best = release
    if best is None:
        return None
    info: dict = {
        "version": ".".join(str(n) for n in version_tuple(best.get("tag_name", ""))),
        "tag": best.get("tag_name", ""),
        "page": best.get("html_url") or RELEASES_PAGE,
        "notes": best.get("body") or "",
        "installer": None,
        "portable": None,
    }
    for asset in best.get("assets", []):
        name = asset.get("name", "")
        digest = asset.get("digest") or ""
        entry = {
            "name": name,
            "url": asset.get("browser_download_url"),
            "size": int(asset.get("size") or 0),
            "sha256": digest[7:].lower() if digest.startswith("sha256:") else "",
        }
        low = name.lower()
        if low.endswith("_installer.exe"):
            info["installer"] = entry
        elif low.endswith("_portable.zip"):
            info["portable"] = entry
    return info


class UpdateChecker(QObject):
    available = Signal(dict)  # information about the new version
    up_to_date = Signal()
    failed = Signal(str)

    def __init__(self, current_version: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.current = current_version
        self.user_agent = f"XaveONE/{current_version}"
        self.nam = QNetworkAccessManager(self)

    def check(self) -> None:
        request = _request(_API, self.user_agent, 15000)
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        reply = self.nam.get(request)
        reply.finished.connect(lambda: self._done(reply))

    def _done(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.failed.emit(reply.errorString())
            return
        try:
            releases = json.loads(bytes(reply.readAll()).decode("utf-8"))
        except ValueError as error:
            self.failed.emit(str(error))
            return
        info = pick_release(releases if isinstance(releases, list) else [], self.current)
        if info is None:
            self.up_to_date.emit()
        else:
            self.available.emit(info)


class UpdateDownloader(QObject):
    progress = Signal(int, int)  # received, total
    finished = Signal(str)  # path of the downloaded, verified file
    failed = Signal(str)

    def __init__(self, current_version: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.user_agent = f"XaveONE/{current_version}"
        self.nam = QNetworkAccessManager(self)
        self.reply: QNetworkReply | None = None
        self.handle = None

    def start(self, asset: dict, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.asset = asset
        self.final_path = folder / asset["name"]
        self.part_path = folder / (asset["name"] + ".part")
        self.hasher = hashlib.sha256()
        self.received = 0
        self.handle = open(self.part_path, "wb")
        self.reply = self.nam.get(_request(asset["url"], self.user_agent, 60000))
        self.reply.readyRead.connect(self._read)
        self.reply.downloadProgress.connect(lambda r, t: self.progress.emit(int(r), int(t)))
        self.reply.finished.connect(self._done)

    def cancel(self) -> None:
        if self.reply is not None:
            self.reply.abort()

    def _read(self) -> None:
        if self.reply is None:
            return
        data = bytes(self.reply.readAll())
        if data:
            self.handle.write(data)
            self.hasher.update(data)
            self.received += len(data)

    def _fail(self, message: str) -> None:
        try:
            self.part_path.unlink()
        except OSError:
            pass
        self.failed.emit(message)

    def _done(self) -> None:
        self._read()
        reply, self.reply = self.reply, None
        self.handle.close()
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self._fail(reply.errorString())
            return
        expected = self.asset.get("size") or 0
        if expected and self.received != expected:
            self._fail(f"{self.received} / {expected} bytes")
            return
        digest = self.asset.get("sha256")
        if digest and self.hasher.hexdigest() != digest:
            self._fail("SHA-256")
            return
        try:
            os.replace(self.part_path, self.final_path)
        except OSError as error:
            self._fail(str(error))
            return
        self.finished.emit(str(self.final_path))


def launch_installer(path: str, current_install_dir: Path | None) -> None:
    """Run the installer silently (Windows asks for permission if needed).

    Raises ``OSError`` if the user cancels the Windows prompt.
    """
    args = "/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS"
    program_files = [os.environ.get(k, "").lower() for k in ("ProgramFiles", "ProgramFiles(x86)")]
    folder = str(current_install_dir or "").lower()
    if folder and not any(pf and folder.startswith(pf) for pf in program_files):
        args += " /CURRENTUSER"
    os.startfile(path, "open", args)  # type: ignore[attr-defined]  # Windows only
