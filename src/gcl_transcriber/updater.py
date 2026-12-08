"""Verified GitHub Releases updater for the portable Windows build."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

APP_VERSION = "0.2.0"
OWNER = "linhnhimdzno1-web"
REPOSITORY = "GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER"
MANIFEST_NAME = "update-manifest.json"
APP_EXE = "GIA_CAT_LINH_AI_MUSIC_TRANSCRIBER.exe"


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    download_url: str
    sha256: str
    notes: str = ""


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = value.removeprefix("v").split(".")
    if not parts or any(not part.isdigit() for part in parts):
        raise ValueError(f"Phiên bản không hợp lệ: {value}")
    return tuple(int(part) for part in parts)


def _read_json(url: str, timeout: int) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "GiaCatLinh-Updater",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8-sig"))


def check_for_update(timeout: int = 12) -> UpdateInfo | None:
    """Return a validated manifest only when a newer stable GitHub release exists."""
    api = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}/releases/latest"
    release = _read_json(api, timeout)
    tag = str(release.get("tag_name", "")).removeprefix("v")
    if not tag or _version_tuple(tag) <= _version_tuple(APP_VERSION):
        return None

    assets = {
        asset.get("name"): asset.get("browser_download_url")
        for asset in release.get("assets", [])
    }
    manifest_url = assets.get(MANIFEST_NAME)
    if not manifest_url:
        raise RuntimeError("Bản phát hành mới chưa có update-manifest.json.")
    parsed_manifest = urlparse(str(manifest_url))
    if parsed_manifest.scheme != "https" or parsed_manifest.netloc != "github.com":
        raise RuntimeError("Địa chỉ manifest không thuộc GitHub Releases.")

    manifest = _read_json(str(manifest_url), timeout)
    version = str(manifest.get("version", "")).removeprefix("v")
    download_url = str(manifest.get("download_url", ""))
    digest = str(manifest.get("sha256", "")).lower()
    expected_prefix = (
        f"https://github.com/{OWNER}/{REPOSITORY}/releases/download/v{tag}/"
    )
    if (
        version != tag
        or not download_url.startswith(expected_prefix)
        or len(digest) != 64
    ):
        raise RuntimeError("Manifest cập nhật không hợp lệ hoặc không khớp phiên bản.")
    try:
        int(digest, 16)
    except ValueError as exc:
        raise RuntimeError("Mã SHA-256 trong manifest không hợp lệ.") from exc
    if download_url not in assets.values():
        raise RuntimeError("Gói cập nhật không nằm trong danh sách tài sản của Release.")
    return UpdateInfo(version, download_url, digest, str(release.get("body", "")))


def _safe_extract(archive: Path, destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            target = (destination / member.filename).resolve()
            if target != root and root not in target.parents:
                raise RuntimeError("Gói cập nhật chứa đường dẫn không an toàn.")
        bundle.extractall(destination)
    candidates = list(destination.glob(f"*/{APP_EXE}"))
    if len(candidates) != 1:
        raise RuntimeError("Cấu trúc gói cập nhật không đúng định dạng portable.")
    return candidates[0].parent


def install_update(update: UpdateInfo) -> None:
    """Download, verify and stage an update; a helper replaces files after app exit."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        raise RuntimeError(
            "Cập nhật tự động chỉ áp dụng cho bản Windows portable đã đóng gói."
        )

    app_dir = Path(sys.executable).resolve().parent
    work_dir = Path(tempfile.mkdtemp(prefix="gcl-update-"))
    archive = work_dir / "update.zip"
    digest = hashlib.sha256()
    request = urllib.request.Request(
        update.download_url, headers={"User-Agent": "GiaCatLinh-Updater"}
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response, archive.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
        if digest.hexdigest() != update.sha256:
            raise RuntimeError(
                "Mã SHA-256 không khớp. Đã hủy cập nhật để bảo vệ ứng dụng."
            )

        source_dir = _safe_extract(archive, work_dir / "staging")
        helper = work_dir / "apply-update.ps1"
        script = r"""
param(
  [int]$ParentPid, [string]$Source, [string]$Target,
  [string]$Backup, [string]$Work, [string]$ExeName
)
$ErrorActionPreference = 'Stop'
$movedOld = $false
try {
  while (Get-Process -Id $ParentPid -ErrorAction SilentlyContinue) {
    Start-Sleep -Milliseconds 400
  }
  if (Test-Path $Backup) {
    Remove-Item -LiteralPath $Backup -Recurse -Force
  }
  if (Test-Path $Target) {
    Move-Item -LiteralPath $Target -Destination $Backup
    $movedOld = $true
  }
  New-Item -ItemType Directory -Force -Path $Target | Out-Null
  Copy-Item -Path (Join-Path $Source '*') -Destination $Target -Recurse -Force
  $newExe = Join-Path $Target $ExeName
  if (-not (Test-Path $newExe)) { throw 'Không tìm thấy EXE sau khi sao chép.' }
  $process = Start-Process -FilePath $newExe -PassThru
  Start-Sleep -Seconds 8
  $process.Refresh()
  if ($process.HasExited) { throw 'Ứng dụng mới thoát ngay sau khi khởi động.' }
  if ($movedOld) {
    Remove-Item -LiteralPath $Backup -Recurse -Force
  }
} catch {
  if (Test-Path $Target) {
    Remove-Item -LiteralPath $Target -Recurse -Force
  }
  if ($movedOld -and (Test-Path $Backup)) {
    Move-Item -LiteralPath $Backup -Destination $Target
  }
  if (Test-Path $Target) {
    $oldExe = Join-Path $Target $ExeName
    if (Test-Path $oldExe) { Start-Process -FilePath $oldExe }
  }
} finally {
  Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
}
"""
        helper.write_text(script, encoding="utf-8")
        backup = app_dir.with_name(app_dir.name + ".backup")
        command = [
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(helper), "-ParentPid", str(os.getpid()),
            "-Source", str(source_dir), "-Target", str(app_dir),
            "-Backup", str(backup), "-Work", str(work_dir),
            "-ExeName", APP_EXE,
        ]
        subprocess.Popen(
            command,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    except Exception:
        import shutil

        shutil.rmtree(work_dir, ignore_errors=True)
        raise
