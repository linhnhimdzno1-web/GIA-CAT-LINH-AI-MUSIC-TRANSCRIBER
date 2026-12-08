"""Portable GIA CAT LINH project bundles.

A .gclproj is a ZIP container with a versioned JSON manifest and copies of the
source audio and generated MIDI. No absolute paths are required to reopen it.
"""
from __future__ import annotations

import json
import os
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FORMAT_VERSION = 1
MANIFEST_NAME = "project.json"
MAX_MANIFEST_BYTES = 1024 * 1024


@dataclass(frozen=True)
class ProjectSession:
    project_path: Path
    audio_path: Path
    midi_path: Path | None
    settings: dict[str, Any]


def save_project(
    destination: str | Path,
    *,
    audio_path: str | Path,
    midi_path: str | Path | None = None,
    settings: dict[str, Any] | None = None,
) -> Path:
    """Write a self-contained project atomically; inputs remain untouched."""
    target = Path(destination).expanduser()
    audio = Path(audio_path).expanduser()
    midi = Path(midi_path).expanduser() if midi_path else None
    if not audio.is_file():
        raise FileNotFoundError(f"Audio source does not exist: {audio}")
    if midi is not None and not midi.is_file():
        raise FileNotFoundError(f"MIDI result does not exist: {midi}")
    if target.suffix.lower() != ".gclproj":
        target = target.with_suffix(".gclproj")
    target.parent.mkdir(parents=True, exist_ok=True)

    manifest = {
        "format": "gia-cat-linh-project",
        "format_version": FORMAT_VERSION,
        "audio_entry": f"audio/source{audio.suffix.lower()}",
        "midi_entry": "midi/arrangement.mid" if midi else None,
        "settings": settings or {},
    }
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.stem}.", suffix=".tmp", dir=target.parent
    )
    os.close(fd)
    temporary = Path(temp_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
            archive.write(audio, manifest["audio_entry"])
            if midi is not None:
                archive.write(midi, manifest["midi_entry"])
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return target


def open_project(path: str | Path) -> ProjectSession:
    """Validate a project and safely materialize its two known payload entries."""
    project = Path(path).expanduser()
    if not project.is_file():
        raise FileNotFoundError(f"Project does not exist: {project}")
    try:
        with zipfile.ZipFile(project, "r") as archive:
            names = set(archive.namelist())
            if MANIFEST_NAME not in names:
                raise ValueError("Project is missing project.json")
            info = archive.getinfo(MANIFEST_NAME)
            if info.file_size > MAX_MANIFEST_BYTES:
                raise ValueError("Project manifest is unexpectedly large")
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
            if manifest.get("format") != "gia-cat-linh-project":
                raise ValueError("This is not a GIA CAT LINH project")
            if manifest.get("format_version") != FORMAT_VERSION:
                raise ValueError(f"Unsupported project version: {manifest.get('format_version')}")
            audio_entry = manifest.get("audio_entry")
            midi_entry = manifest.get("midi_entry")
            if not isinstance(audio_entry, str) or not audio_entry.startswith("audio/source"):
                raise ValueError("Invalid audio entry in project manifest")
            if midi_entry not in (None, "midi/arrangement.mid"):
                raise ValueError("Invalid MIDI entry in project manifest")
            required = [audio_entry] + ([midi_entry] if midi_entry else [])
            if any(entry not in names for entry in required):
                raise ValueError("Project payload is incomplete")
            audio_suffix = Path(audio_entry).suffix.lower()
            if not audio_suffix or len(audio_suffix) > 8 or not audio_suffix[1:].isalnum():
                raise ValueError("Invalid audio file extension in project")
            cache = project.with_name(project.stem + "_files")
            cache.mkdir(parents=True, exist_ok=True)
            audio_path = cache / ("source" + audio_suffix)
            audio_path.write_bytes(archive.read(audio_entry))
            midi_path = None
            if midi_entry:
                midi_path = cache / "arrangement.mid"
                midi_path.write_bytes(archive.read(midi_entry))
            settings = manifest.get("settings", {})
            if not isinstance(settings, dict):
                raise ValueError("Project settings must be an object")
            return ProjectSession(project, audio_path, midi_path, settings)
    except zipfile.BadZipFile as exc:
        raise ValueError("Project file is damaged or is not a valid .gclproj archive") from exc
