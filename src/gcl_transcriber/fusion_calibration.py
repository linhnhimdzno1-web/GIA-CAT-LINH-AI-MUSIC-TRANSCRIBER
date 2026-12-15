"""Reference-benchmark-derived fusion weights with conservative safeguards."""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_FUSION_WEIGHTS = {
    "yourmt3": 1.0,
    "basic_pitch": 0.90,
    "transkun": 0.85,
}
VOCAL_LEAD_WEIGHT = 0.72
MIN_RELATIVE_ADJUSTMENT = 0.75
MAX_RELATIVE_ADJUSTMENT = 1.25


def fusion_weights_path() -> Path:
    """Resolve the optional per-user calibration file without editing the install."""
    configured = os.environ.get("GCL_FUSION_WEIGHTS_PATH")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".gcl" / "fusion_weights.json"


def load_fusion_weights(path: str | Path | None = None) -> dict[str, float]:
    """Load validated weights; absent/invalid config safely uses conservative defaults."""
    destination = Path(path).expanduser() if path is not None else fusion_weights_path()
    weights = dict(DEFAULT_FUSION_WEIGHTS)
    if not destination.is_file():
        return weights
    try:
        payload = json.loads(destination.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            return weights
        configured = payload.get("weights", payload)
        if not isinstance(configured, dict):
            return weights
        for source in DEFAULT_FUSION_WEIGHTS:
            value = configured.get(source)
            if (
                not isinstance(value, bool)
                and isinstance(value, (int, float))
                and 0.25 <= float(value) <= 2.0
            ):
                weights[source] = float(value)
    except (OSError, ValueError, TypeError, AttributeError):
        return dict(DEFAULT_FUSION_WEIGHTS)
    return weights


def derive_fusion_weights(f1_scores: dict[str, float]) -> dict[str, float]:
    """Derive bounded suggestions from reference F1 for the three isolated models.

    This deliberately makes small adjustments only. It is a starting calibration,
    not a statistical guarantee; validate the fused ensemble on held-out songs.
    """
    missing = set(DEFAULT_FUSION_WEIGHTS) - set(f1_scores)
    if missing:
        raise ValueError("Missing reference F1 scores for: " + ", ".join(sorted(missing)))
    scores = {name: float(f1_scores[name]) for name in DEFAULT_FUSION_WEIGHTS}
    if any(not 0.0 <= score <= 1.0 for score in scores.values()):
        raise ValueError("F1 scores must be between 0 and 1.")
    average = sum(scores.values()) / len(scores)
    if average <= 0:
        raise ValueError("At least one isolated-model F1 score must be positive.")
    result = {}
    for name, base in DEFAULT_FUSION_WEIGHTS.items():
        relative = scores[name] / average
        bounded = min(MAX_RELATIVE_ADJUSTMENT, max(MIN_RELATIVE_ADJUSTMENT, relative))
        result[name] = round(base * bounded, 4)
    return result
