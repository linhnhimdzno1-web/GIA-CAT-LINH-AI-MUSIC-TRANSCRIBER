"""Generate, assess and rank controlled ACE-Step remake candidates."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable, Literal

from .remake import MusicFingerprint, RemakeAssessment, RemakeProfile, assess_remake
from .remake_provider import ACECoverRequest, ACEStepCoverProvider, RemakeProviderError


@dataclass(frozen=True)
class RemakeCandidateEvaluation:
    output_path: str
    cover_strength: float
    accepted: bool
    score: float | None
    reasons: tuple[str, ...]
    assessment: RemakeAssessment | None
    error: str | None = None


@dataclass(frozen=True)
class AdaptiveRemakeResult:
    selected_path: str | None
    report_path: str
    evaluations: tuple[RemakeCandidateEvaluation, ...]


def generate_ranked_remakes(
    source_audio: str | Path,
    output_directory: str | Path,
    settings: ACECoverRequest,
    source_fingerprint: MusicFingerprint,
    analyze_audio: Callable[[Path], MusicFingerprint],
    *,
    provider: ACEStepCoverProvider | None = None,
    cover_strengths: tuple[float, ...] = (1.0, 0.9, 0.8),
    profile: RemakeProfile = "faithful",
) -> AdaptiveRemakeResult:
    """Generate a small controlled strength sweep and select only gated candidates.

    All candidates use the same model and seed; only cover strength changes.
    The source is never overwritten. Failed candidates remain in the report.
    """
    source = Path(source_audio)
    if not source.is_file():
        raise FileNotFoundError(source)
    if not cover_strengths:
        raise ValueError("cover_strengths must not be empty")
    if len(set(cover_strengths)) != len(cover_strengths):
        raise ValueError("cover_strengths must be unique")
    if any(not 0.0 <= strength <= 1.0 for strength in cover_strengths):
        raise ValueError("cover_strengths must be between 0 and 1")

    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    active_provider = provider or ACEStepCoverProvider()
    evaluations: list[RemakeCandidateEvaluation] = []

    for strength in cover_strengths:
        suffix = f"{strength:.2f}".replace(".", "_")
        candidate_path = destination / f"{source.stem}.remake.s{suffix}.wav"
        candidate_settings = replace(settings, cover_strength=strength)
        try:
            active_provider.create_cover(source, candidate_path, candidate_settings)
            candidate_fingerprint = analyze_audio(candidate_path)
            assessment = assess_remake(source_fingerprint, candidate_fingerprint, profile)
            evaluations.append(RemakeCandidateEvaluation(
                output_path=str(candidate_path),
                cover_strength=strength,
                accepted=assessment.accepted,
                score=assessment.score,
                reasons=assessment.reasons,
                assessment=assessment,
            ))
        except (RemakeProviderError, OSError, ValueError) as exc:
            evaluations.append(RemakeCandidateEvaluation(
                output_path=str(candidate_path),
                cover_strength=strength,
                accepted=False,
                score=None,
                reasons=("candidate generation or analysis failed",),
                assessment=None,
                error=str(exc),
            ))

    accepted = [item for item in evaluations if item.accepted and item.score is not None]
    selected = max(accepted, key=lambda item: item.score) if accepted else None
    report_path = destination / f"{source.stem}.adaptive-remake-report.json"
    report = {
        "source_path": str(source),
        "profile": profile,
        "model": settings.model,
        "seed": settings.seed,
        "selection_rule": "highest musical identity score among accepted candidates",
        "selected_path": selected.output_path if selected else None,
        "evaluations": [
            {
                "output_path": item.output_path,
                "cover_strength": item.cover_strength,
                "accepted": item.accepted,
                "score": item.score,
                "reasons": list(item.reasons),
                "error": item.error,
                "assessment": asdict(item.assessment) if item.assessment else None,
            }
            for item in evaluations
        ],
        "warning": (
            "Selection is based on automated identity evidence only. Listen to the "
            "selected candidate and verify the extracted lead melody before MIDI conversion."
        ),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return AdaptiveRemakeResult(
        selected_path=selected.output_path if selected else None,
        report_path=str(report_path),
        evaluations=tuple(evaluations),
    )
