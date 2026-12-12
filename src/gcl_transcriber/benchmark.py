"""Run reproducible reference-MIDI benchmarks across one or more model backends.

Manifest format:
{
  "cases": [
    {
      "name": "song-a",
      "audio": "audio/song-a.wav",
      "reference": "midi/song-a.mid",
      "offset_seconds": 12.0,
      "time_scale": 1.0
    }
  ]
}

Audio and reference paths are resolved relative to the manifest file. If either
alignment field is missing, the script estimates it from audio/reference chroma.
"""

# ruff: noqa: I001
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

from gcl_transcriber.fusion_calibration import derive_fusion_weights
from gcl_transcriber.reference_eval import (
    estimate_audio_midi_alignment,
    evaluate_midi_notes,
)
from gcl_transcriber.transcription import transcribe_audio


METRIC_KEYS = (
    "precision",
    "recall",
    "f1",
    "onset_mae_seconds",
    "offset_mae_seconds",
    "duration_mae_seconds",
    "velocity_mae",
    "predicted_notes_per_second",
    "median_note_duration_seconds",
    "long_note_ratio_over_2_seconds",
    "peak_polyphony",
    "melody_contour_similarity",
)


def _resolve(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def _macro_average(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    averages: dict[str, float | None] = {}
    for key in METRIC_KEYS:
        values = [
            float(row[key]) for row in rows
            if row.get(key) is not None
        ]
        averages[key] = mean(values) if values else None
    return averages


def run_benchmark(
    manifest_path: Path,
    output_dir: Path,
    *,
    backends: list[str],
    level: str = "balanced",
    onset_tolerance: float = 0.10,
) -> dict[str, Any]:
    manifest_path = manifest_path.expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest.get("cases") if isinstance(manifest, dict) else manifest
    if not isinstance(cases, list) or not cases:
        raise ValueError("Manifest must contain a non-empty 'cases' array.")
    output_dir.mkdir(parents=True, exist_ok=True)

    reports: dict[str, list[dict[str, Any]]] = {backend: [] for backend in backends}
    failures: list[dict[str, str]] = []
    for case_index, case in enumerate(cases):
        if not isinstance(case, dict):
            failures.append({"case": str(case_index), "error": "Case must be a JSON object."})
            continue
        name = str(case.get("name") or f"case-{case_index + 1}")
        try:
            audio_path = _resolve(manifest_path.parent, str(case["audio"]))
            reference_path = _resolve(manifest_path.parent, str(case["reference"]))
            if not audio_path.is_file() or not reference_path.is_file():
                raise FileNotFoundError("Audio or reference MIDI path does not exist.")

            offset = case.get("offset_seconds")
            scale = case.get("time_scale")
            alignment = None
            if offset is None or scale is None:
                alignment = estimate_audio_midi_alignment(audio_path, reference_path)
                if offset is None:
                    offset = alignment.offset_seconds
                if scale is None:
                    scale = alignment.time_scale

            for backend in backends:
                try:
                    predicted_path = output_dir / f"{name}_{backend}.mid"
                    result = transcribe_audio(
                        audio_path,
                        predicted_path,
                        level=level,
                        use_chords=False,
                        backend=backend,
                    )
                    evaluation = evaluate_midi_notes(
                        predicted_path,
                        reference_path,
                        reference_offset_seconds=float(offset),
                        reference_time_scale=float(scale),
                        onset_tolerance_seconds=onset_tolerance,
                    )
                    reports[backend].append({
                        "case": name,
                        "audio": str(audio_path),
                        "reference": str(reference_path),
                        "predicted_midi": str(predicted_path),
                        "sidecar": str(result.sidecar_path) if result.sidecar_path else None,
                        "alignment": {
                            "offset_seconds": float(offset),
                            "time_scale": float(scale),
                            "estimated": (
                                {
                                    "chroma_similarity": alignment.chroma_similarity,
                                    "compared_seconds": alignment.compared_seconds,
                                }
                                if alignment is not None else None
                            ),
                        },
                        "metrics": evaluation.to_dict(),
                    })
                except Exception as exc:  # noqa: BLE001 - isolate failures by backend
                    failures.append({
                        "case": name,
                        "backend": backend,
                        "error": f"{type(exc).__name__}: {exc}",
                    })
        except Exception as exc:  # noqa: BLE001 - isolate malformed/missing benchmark cases
            failures.append({"case": name, "error": f"{type(exc).__name__}: {exc}"})

    independent_f1 = {
        backend: _macro_average([
            row["metrics"] for row in reports[backend]
        ])["f1"]
        for backend in ("yourmt3", "basic_pitch", "transkun")
        if backend in reports and reports[backend]
        and _macro_average([row["metrics"] for row in reports[backend]])["f1"] is not None
    }
    calibration_recommendation = None
    if len(independent_f1) == 3 and sum(independent_f1.values()) > 0:
        calibration_recommendation = {
            "weights": derive_fusion_weights(independent_f1),
            "isolated_model_macro_f1": independent_f1,
        }

    summary = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path),
        "backends": {
            backend: {
                "completed_cases": len(rows),
                "macro_average": _macro_average([
                    row["metrics"] for row in rows
                ]),
                "cases": rows,
            }
            for backend, rows in reports.items()
        },
        "failures": failures,
        "fusion_calibration_recommendation": calibration_recommendation,
        "notice": (
            "Scores are reference-dependent. Chroma alignment is a global estimate; "
            "inspect local timing and arrangement differences before drawing conclusions."
        ),
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="JSON benchmark manifest")
    parser.add_argument("--output-dir", default="benchmark-output")
    parser.add_argument(
        "--backends",
        default="ensemble,yourmt3,basic_pitch,transkun",
        help="Comma-separated: ensemble,yourmt3,basic_pitch,transkun",
    )
    parser.add_argument("--level", choices=("simple", "balanced", "performance"), default="balanced")
    parser.add_argument("--onset-tolerance", type=float, default=0.10)
    parser.add_argument("--report", help="Optional JSON report destination")
    parser.add_argument(
        "--calibration-output",
        help="Optionally write bounded local fusion weights from isolated-model reference F1",
    )
    args = parser.parse_args()

    supported = {"ensemble", "yourmt3", "basic_pitch", "transkun"}
    backends = [value.strip() for value in args.backends.split(",") if value.strip()]
    if not backends or any(value not in supported for value in backends):
        parser.error(f"--backends must use only: {', '.join(sorted(supported))}")

    report = run_benchmark(
        Path(args.manifest),
        Path(args.output_dir),
        backends=backends,
        level=args.level,
        onset_tolerance=args.onset_tolerance,
    )
    report_path = (
        Path(args.report).expanduser().resolve()
        if args.report else Path(args.output_dir).expanduser().resolve() / "benchmark-report.json"
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    calibration_path = None
    recommendation = report.get("fusion_calibration_recommendation")
    if args.calibration_output:
        if recommendation is None:
            print(
                "Không tạo calibration: cần kết quả reference F1 cho đủ YourMT3, "
                "Basic Pitch và TransKun."
            )
        else:
            calibration_path = Path(args.calibration_output).expanduser().resolve()
            calibration_path.parent.mkdir(parents=True, exist_ok=True)
            calibration_payload = {
                "schema_version": 1,
                "weights": recommendation["weights"],
                "isolated_model_macro_f1": recommendation["isolated_model_macro_f1"],
                "source_report": str(report_path),
                "notice": (
                    "Reference-derived starting weights only. Validate the fused ensemble "
                    "on held-out songs before treating this calibration as better."
                ),
            }
            calibration_path.write_text(
                json.dumps(calibration_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    print(json.dumps({
        "report": str(report_path),
        "calibration": str(calibration_path) if calibration_path else None,
        "completed": {
            backend: item["completed_cases"]
            for backend, item in report["backends"].items()
        },
        "failures": len(report["failures"]),
    }, ensure_ascii=False, indent=2))
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
