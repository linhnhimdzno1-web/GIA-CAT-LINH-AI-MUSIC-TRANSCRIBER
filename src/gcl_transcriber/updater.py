"""Verified GitHub Releases updater for the portable Windows build."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

APP_VERSION = "0.2.0"
OWNER = "linhnhimdzno1-web"
REPOSITORY = "GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER"
MANIFEST_NAME = "update-manifest.json"


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    download_url: str
    sha256: str
    notes: str = ""


def _version_tuple(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.lstrip("v").split("."))
    except ValueError as exc:
        raise ValueError(f"Phiên bản không hợp lệ: {value}") from exc


def check_for_update(timeout: int = 12) -> UpdateInfo | None:
    """Return a validated release manifest when a newer stable release exists."""
    api = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}/releases/latest"
    request = urllib.request.Request(
        api, headers={"Accept": "application/vnd.github+json", "User-Agent": "GiaCatLinh-Updater"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        release = json.loads(response.read().decode("utf-8"))
    tag = str(release.get("tag_name", "")).lstrip("v")
    if not tag or _version_tuple(tag) <= _version_tuple(APP_VERSION):
        return None
    assets = {asset.get("name"): asset.get("browser_download_url") for asset in release.get("assets", [])}
    manifest_url = assets.get(MANIFEST_NAME)
    if not manifest_url:
        raise RuntimeError("Bản phát hành mới chưa có update-manifest.json.")
    req = urllib.request.Request(manifest_url, headers={"User-Agent": "GiaCatLinh-Updater"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        manifest = json.loads(response.read().decode("utf-8"))
    version = str(manifest.get("version", "")).lstrip("v")
    url = str(manifest.get("download_url", ""))
    digest = str(manifest.get("sha256", "")).lower()
    if version != tag or not url.startswith("https://") or len(digest) != 64:
        raise RuntimeError("Manifest cập nhật không hợp lệ hoặc không khớp phiên bản.")
    int(digest, 16)
    return UpdateInfo(version, url, digest, str(release.get("body", "")))


def install_update(update: UpdateInfo) -> None:
    """Download, hash-check and stage the release; a helper applies it after exit."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        raise RuntimeError("Cập nhật tự động chỉ áp dụng cho bản Windows portable đã đóng gói.")
    app_dir = Path(sys.executable).resolve().parent
    work_dir = Path(tempfile.mkdtemp(prefix="gcl-update-"))
    archive = work_dir / "update.zip"
    request = urllib.request.Request(
        update.download_url, headers={"User-Agent": "GiaCatLinh-Updater"}
    )
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=60) as response, archive.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
            output.write(chunk)
    if digest.hexdigest() != update.sha256:
        raise RuntimeError("Mã SHA-256 không khớp. Đã hủy cập nhật để bảo vệ ứng dụng.")
    staging = work_dir / "staging"
    staging.mkdir()
    with zipfile.ZipFile(archive) as bundle:
        root = staging.resolve()
        for member in bundle.infolist():
            destination = (staging / member.filename).resolve()
            if root not in destination.parents and destination != root:
                raise RuntimeError("Gói cập nhật chứa đường dẫn không an toàn.")
        bundle.extractall(staging)
    candidates = list(staging.glob("*/GIA_CAT_LINH_AI_MUSIC_TRANSCRIBER.exe"))
    if len(candidates) != 1:
        raise RuntimeError("Cấu trúc gói cập nhật không đúng định dạng portable.")
    source_dir = candidates[0].parent
    helper = work_dir / "apply-update.ps1"
    script = r"""
param([int]$ParentPid, [string]$Source, [string]$Target, [string]$Backup, [string]$Work)
try {
  while (Get-Process -Id $ParentPid -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 500 }
  if (Test-Path $Target) { Move-Item -LiteralPath $Target -Destination $Backup }
  New-Item -ItemType Directory -Force -Path $Target | Out-Null
  Copy-Item -Path (Join-Path $Source '*') -Destination $Target -Recurse -Force
  if (-not (Test-Path (Join-Path $Target 'GIA_CAT_LINH_AI_MUSIC_TRANSCRIBER.exe'))) { throw 'EXE missing' }
  Start-Process (Join-Path $Target 'GIA_CAT_LINH_AI_MUSIC_TRANSCRIBER.exe')
  Remove-Item -LiteralPath $Backup -Recurse -Force -ErrorAction SilentlyContinue
} catch {
  if (Test-Path $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
  if (Test-Path $Backup) { Move-Item -LiteralPath $Backup -Destination $Target }
  exit 1
} finally {
  Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
}
"""
    helper.write_text(script, encoding="utf-8")
    backup = app_dir.with_name(app_dir.name + ".backup")
    command = [
        "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(helper),
        "-ParentPid", str(os.getpid()), "-Source", str(source_dir), "-Target", str(app_dir),
        "-Backup", str(backup), "-Work", str(work_dir),
    ]
    subprocess.Popen(command, creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
