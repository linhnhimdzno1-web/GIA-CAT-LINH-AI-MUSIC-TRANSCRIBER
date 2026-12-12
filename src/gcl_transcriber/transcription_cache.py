"""Versioned local cache for completed per-model transcription evidence."""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from .pianist import EvidenceContribution, NoteEvidence

CACHE_SCHEMA = 2
MODEL_DISTRIBUTIONS = {
    "yourmt3": ("mt3-infer", "torch"),
    "basic_pitch": ("basic-pitch",),
    "transkun": ("transkun", "torch"),
}


def _cache_root() -> Path:
    configured = os.getenv("GCL_TRANSCRIPTION_CACHE_DIR")
    if configured:
        return Path(configured).expanduser()
    if os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "GIA CAT LINH" / "transcription_cache"
    return Path.home() / ".cache" / "gia-cat-linh" / "transcription_cache"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _model_fingerprint(model: str) -> str:
    installed: dict[str, str | None] = {}
    for distribution in MODEL_DISTRIBUTIONS.get(model, ()):
        try:
            installed[distribution] = version(distribution)
        except PackageNotFoundError:
            installed[distribution] = None

    checkpoint_sha256: str | None = None
    if model == "yourmt3":
        try:
            from mt3_infer import get_model_info

            checkpoint_sha256 = str(
                get_model_info("yourmt3")["checkpoint"]["download"].get("sha256") or ""
            ) or None
        except Exception:  # noqa: BLE001 - cache identity must never block transcription
            checkpoint_sha256 = None
    elif model == "transkun":
        try:
            import transkun

            checkpoint = Path(transkun.__file__).parent / "pretrained" / "2.0.pt"
            if checkpoint.is_file():
                checkpoint_sha256 = _sha256(checkpoint)
        except Exception:  # noqa: BLE001 - cache identity must never block transcription
            checkpoint_sha256 = None

    fingerprint = {
        "distributions": installed,
        "checkpoint_sha256": checkpoint_sha256,
        "cache_schema": CACHE_SCHEMA,
    }
    payload = json.dumps(fingerprint, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def cache_path(audio_path: str | Path, model: str) -> Path:
    """Return cache path keyed by source bytes, model and installed model versions."""
    source = Path(audio_path)
    source_hash = _sha256(source)
    filename = f"{model}-{_model_fingerprint(model)}.json"
    return _cache_root() / source_hash / filename


def _note_to_dict(note: NoteEvidence) -> dict[str, Any]:
    return {
        "pitch": note.pitch,
        "start": note.start,
        "end": note.end,
        "confidence": note.confidence,
        "velocity": note.velocity,
        "salience": note.salience,
        "role": note.role,
        "provenance": [
            {
                "source": item.source,
                "pitch": item.pitch,
                "start": item.start,
                "end": item.end,
                "confidence": item.confidence,
                "salience": item.salience,
                "velocity": item.velocity,
            }
            for item in note.provenance
        ],
    }


def _note_from_dict(payload: dict[str, Any]) -> NoteEvidence:
    provenance = tuple(
        EvidenceContribution(
            source=str(item["source"]),
            pitch=int(item["pitch"]),
            start=float(item["start"]),
            end=float(item["end"]),
            confidence=float(item["confidence"]),
            salience=float(item["salience"]),
            velocity=int(item["velocity"]),
        )
        for item in payload.get("provenance", [])
    )
    note = NoteEvidence(
        pitch=int(payload["pitch"]),
        start=float(payload["start"]),
        end=float(payload["end"]),
        confidence=float(payload["confidence"]),
        velocity=int(payload["velocity"]),
        salience=float(payload["salience"]),
        provenance=provenance,
        role=str(payload.get("role", "unknown")),
    )
    if (
        not 0 <= note.pitch <= 127
        or not math.isfinite(note.start)
        or not math.isfinite(note.end)
        or note.start < 0
        or note.end <= note.start
    ):
        raise ValueError("Cached note has an invalid pitch or interval.")
    if (
        not 0.0 <= note.confidence <= 1.0
        or not 0.0 <= note.salience <= 1.0
        or not 1 <= note.velocity <= 127
    ):
        raise ValueError("Cached note has invalid confidence, salience or velocity.")
    for item in provenance:
        if (
            not 0 <= item.pitch <= 127
            or not math.isfinite(item.start)
            or not math.isfinite(item.end)
            or item.start < 0
            or item.end <= item.start
            or not 0.0 <= item.confidence <= 1.0
            or not 0.0 <= item.salience <= 1.0
            or not 1 <= item.velocity <= 127
        ):
            raise ValueError("Cached note provenance contains invalid evidence.")
    return note


def load_model_output(
    audio_path: str | Path,
    model: str,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str] | None:
    """Load a complete model result; incomplete/corrupt cache entries are ignored."""
    source = Path(audio_path)
    try:
        destination = cache_path(source, model)
        if not destination.is_file():
            return None
        payload = json.loads(destination.read_text(encoding="utf-8"))
        if payload.get("schema_version") != CACHE_SCHEMA:
            return None
        if payload.get("source_sha256") != _sha256(source):
            return None
        if payload.get("model") != model:
            return None
        if payload.get("model_fingerprint") != _model_fingerprint(model):
            return None
        notes = [_note_from_dict(item) for item in payload["notes"]]
        pedals = [
            {"start": float(item["start"]), "end": float(item["end"])}
            for item in payload.get("pedals", [])
        ]
        if any(item["start"] < 0 or item["end"] <= item["start"] for item in pedals):
            return None
        backend = str(payload["backend"])
        if not notes or not backend:
            return None
        return notes, pedals, backend
    except (OSError, ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return None


def save_model_output(
    audio_path: str | Path,
    model: str,
    notes: list[NoteEvidence],
    pedals: list[dict[str, float]],
    backend: str,
) -> Path:
    """Atomically persist a fully successful model result for safe retry/reuse."""
    source = Path(audio_path)
    if not notes or not backend:
        raise ValueError("Only a complete non-empty model result can be cached.")
    for note in notes:
        if (
            not 0 <= note.pitch <= 127
            or not math.isfinite(note.start)
            or not math.isfinite(note.end)
            or not 0.0 <= note.confidence <= 1.0
            or not 0.0 <= note.salience <= 1.0
            or not 1 <= note.velocity <= 127
            or note.start < 0
            or note.end <= note.start
        ):
            raise ValueError("Cannot cache invalid model note evidence.")
    for pedal in pedals:
        start, end = float(pedal["start"]), float(pedal["end"])
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError("Cannot cache invalid sustain-pedal interval.")

    destination = cache_path(source, model)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": CACHE_SCHEMA,
        "model": model,
        "source_sha256": _sha256(source),
        "model_fingerprint": _model_fingerprint(model),
        "backend": backend,
        "notes": [_note_to_dict(note) for note in notes],
        "pedals": pedals,
    }
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=destination.name + ".",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
    return destination
