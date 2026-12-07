# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Choice of the update offered to the user (no network)."""
import pytest

pytest.importorskip("PySide6.QtNetwork")

from xaveone.gui.updater import is_newer, pick_release, version_tuple  # noqa: E402


def _release(tag, draft=False, prerelease=False, assets=()):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://example.invalid/{tag}", "body": f"notes {tag}",
            "assets": list(assets)}


def test_versions():
    assert version_tuple("v0.7.0") == (0, 7, 0)
    assert is_newer("v0.7.1", "0.7.0")
    assert is_newer("1.0", "0.9.9")
    assert not is_newer("v0.7.0", "0.7.0")
    assert not is_newer("v0.7", "0.7.0")
    assert not is_newer("v0.1.0", "0.7.0")
    assert not is_newer("", "0.7.0")


def test_pick_newest_published():
    asset_i = {"name": "XaveONE_v0.9.0_Installer.exe", "browser_download_url": "u1", "size": 10,
               "digest": "sha256:ABC"}
    asset_p = {"name": "XaveONE_v0.9.0_Portable.zip", "browser_download_url": "u2", "size": 20}
    releases = [_release("v1.0.0", draft=True), _release("v0.9.0", assets=[asset_i, asset_p]),
                _release("v0.8.0", prerelease=True), _release("v0.1.0")]
    info = pick_release(releases, "0.7.0")
    assert info["version"] == "0.9.0"
    assert info["installer"] == {"name": asset_i["name"], "url": "u1", "size": 10, "sha256": "abc"}
    assert info["portable"]["sha256"] == ""


def test_nothing_newer():
    assert pick_release([_release("v0.7.0"), _release("v0.1.0")], "0.7.0") is None
    assert pick_release([], "0.7.0") is None
