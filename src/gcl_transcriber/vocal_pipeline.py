"""End-to-end vocal-led analysis pipeline: Demucs separation then lead fingerprinting."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .remake import MusicFingerprint
from .remake_analysis import build_music_fingerprint_from_vocal_stem
from .vocal_separation import DemucsVocalSeparator, VocalSeparationResult


@dataclass(frozen=True)
class VocalAnalysisResult:
    separation: VocalSeparationResult
    fingerprint: MusicFingerprint


def analyze_with_vocal_separation(
    source_path: str | Path,
    workspace_dir: str | Path,
    *,
    separator: DemucsVocalSeparator | None = None,
) -> VocalAnalysisResult:
    """Separate a recording and analyze its lead-vocal melody.

    The source mix is never modified. A fingerprint is returned only after
    separation succeeds and the dry vocal stem yields usable note evidence.
    """
    source = Path(source_path).expanduser().resolve()
    workspace = Path(workspace_dir).expanduser().resolve()
    active_separator = separator or DemucsVocalSeparator()
    separated = active_separator.separate(source, workspace / "separation")
    fingerprint = build_music_fingerprint_from_vocal_stem(
        source, separated.vocals_path
    )
    return VocalAnalysisResult(separation=separated, fingerprint=fingerprint)


def result_to_dict(result: VocalAnalysisResult) -> dict:
    """Return a JSON-serializable summary for CLI and desktop integrations."""
    separation = {
        "source_path": str(result.separation.source_path),
        "vocals_path": str(result.separation.vocals_path),
        "accompaniment_path": str(result.separation.accompaniment_path),
        "manifest_path": str(result.separation.manifest_path),
        "model": result.separation.model,
        "device_used": result.separation.device_used,
        "retried_on_cpu": result.separation.retried_on_cpu,
    }
    return {"separation": separation, "fingerprint": asdict(result.fingerprint)}
