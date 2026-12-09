"""Rhythm and meter analysis with explicit uncertainty.

Beat and meter outputs are hypotheses. Meter is not inferred from tempo alone:
the analyzer compares beat-level accent patterns and may return unknown.
"""
from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np


@dataclass(frozen=True)
class MeterCandidate:
    numerator: int
    denominator: int
    score: float

    @property
    def label(self) -> str:
        return f"{self.numerator}/{self.denominator}"


@dataclass(frozen=True)
class RhythmReport:
    tempo_bpm: float | None
    tempo_hypotheses: tuple[float, ...]
    beat_times: tuple[float, ...]
    beat_confidence: float
    meter: str | None
    meter_score: float
    meter_margin: float
    meter_alternatives: tuple[str, ...]
    warnings: tuple[str, ...]


def rank_meter_hypotheses(beat_strength: np.ndarray) -> tuple[MeterCandidate, ...]:
    """Rank 3/4, 4/4 and 6/8 accent cycles from beat-aligned strengths.

    beat_strength must contain one non-negative accent value per tracked beat.
    The score is a normalized accent contrast, not a probability.
    """
    values = np.asarray(beat_strength, dtype=np.float32).reshape(-1)
    if values.size < 8 or not np.all(np.isfinite(values)):
        return ()
    values = np.maximum(values, 0.0)
    if float(np.std(values)) < 1e-5:
        return ()
    candidates: list[MeterCandidate] = []
    for numerator, denominator in ((3, 4), (4, 4), (6, 8)):
        complete_bars = values[: values.size // numerator * numerator].reshape(-1, numerator)
        if complete_bars.shape[0] < 2:
            continue
        downbeats = complete_bars[:, 0]
        remaining = complete_bars[:, 1:].reshape(-1)
        contrast = float(np.mean(downbeats) - np.mean(remaining))
        scale = float(np.std(values)) + 1e-6
        # Reward repeatable bar starts, but penalize inconsistent downbeat accents.
        consistency = 1.0 / (1.0 + float(np.std(downbeats)) / scale)
        score = contrast / scale + 0.15 * consistency
        candidates.append(MeterCandidate(numerator, denominator, score))
    return tuple(sorted(candidates, key=lambda item: item.score, reverse=True))


def analyze_rhythm(
    samples: np.ndarray,
    sample_rate: int,
    *,
    minimum_duration_seconds: float = 4.0,
) -> RhythmReport:
    """Track a beat grid and rank plausible meters without forcing a time signature."""
    audio = np.asarray(samples, dtype=np.float32)
    if audio.ndim != 1:
        raise ValueError("samples must be mono")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if audio.size < int(sample_rate * minimum_duration_seconds):
        return RhythmReport(None, (), (), 0.0, None, 0.0, 0.0, (), (
            "Đoạn âm thanh quá ngắn để xác định nhịp đáng tin cậy.",
        ))
    if float(np.max(np.abs(audio), initial=0.0)) < 1e-7:
        return RhythmReport(None, (), (), 0.0, None, 0.0, 0.0, (), (
            "Không có tín hiệu đủ mạnh để theo dõi nhịp.",
        ))

    onset = librosa.onset.onset_strength(y=audio, sr=sample_rate, hop_length=512)
    if onset.size < 8 or float(np.max(onset, initial=0.0)) < 1e-6:
        return RhythmReport(None, (), (), 0.0, None, 0.0, 0.0, (), (
            "Không tìm thấy xung nhịp đủ rõ.",
        ))
    tempo, beat_times = librosa.beat.beat_track(
        onset_envelope=onset,
        sr=sample_rate,
        hop_length=512,
        units="time",
        trim=False,
    )
    tempo_values = np.asarray(tempo, dtype=np.float64).reshape(-1)
    raw_bpm = float(tempo_values[0]) if tempo_values.size else 0.0
    beats = np.asarray(beat_times, dtype=np.float64)
    beats = beats[np.isfinite(beats)]
    beats = beats[(beats >= 0.0) & (beats < audio.size / sample_rate)]
    if raw_bpm <= 0.0 or beats.size < 8:
        return RhythmReport(None, (), tuple(float(x) for x in beats), 0.0, None, 0.0, 0.0, (), (
            "Beat tracker không tìm thấy đủ phách ổn định; chưa kết luận BPM hoặc nhịp.",
        ))

    hop_seconds = 512.0 / sample_rate
    frame_indices = np.clip(np.rint(beats / hop_seconds).astype(int), 0, onset.size - 1)
    accents = onset[frame_indices]
    ranked = rank_meter_hypotheses(accents)
    intervals = np.diff(beats)
    median_interval = float(np.median(intervals)) if intervals.size else 0.0
    interval_cv = (
        float(np.std(intervals) / (np.mean(intervals) + 1e-9))
        if intervals.size else 1.0
    )
    beat_confidence = float(np.clip(1.0 - interval_cv, 0.0, 1.0))
    # Preserve a sensible musical pulse while exposing octave ambiguity separately.
    bpm = float(np.clip(60.0 / median_interval, 40.0, 220.0)) if median_interval > 0 else raw_bpm
    # Beat trackers commonly lock to tactus, half-time or double-time. Keep
    # plausible octave-related interpretations visible instead of silently
    # choosing one from a single global estimate.
    tempo_hypotheses = tuple(sorted({
        round(value, 1)
        for value in (bpm, bpm * 0.5, bpm * 2.0, raw_bpm)
        if 40.0 <= value <= 220.0
    }))

    meter = None
    meter_score = 0.0
    margin = 0.0
    alternatives: tuple[str, ...] = ()
    warnings: list[str] = []
    if ranked:
        meter_score = ranked[0].score
        margin = meter_score - ranked[1].score if len(ranked) > 1 else 0.0
        alternatives = tuple(item.label for item in ranked[1:3])
        # Meter scores are heuristic contrasts. Require a clear winner.
        if meter_score >= 0.12 and margin >= 0.08 and beat_confidence >= 0.25:
            meter = ranked[0].label
        else:
            warnings.append("Có nhiều giả thuyết nhịp cạnh tranh; chưa đủ bằng chứng để chốt số chỉ nhịp.")
    else:
        warnings.append("Chưa đủ phách có điểm nhấn để suy luận số chỉ nhịp.")
    if beat_confidence < 0.25:
        warnings.append("Nhịp không đều hoặc có rubato; lưới phách chỉ mang tính tham khảo.")
    if raw_bpm < 40.0 or raw_bpm > 220.0:
        warnings.append("Tempo tracker nằm ngoài dải hiển thị; cần nghe và xác nhận thủ công.")
    return RhythmReport(
        tempo_bpm=bpm,
        tempo_hypotheses=tempo_hypotheses,
        beat_times=tuple(float(value) for value in beats),
        beat_confidence=beat_confidence,
        meter=meter,
        meter_score=float(meter_score),
        meter_margin=float(max(0.0, margin)),
        meter_alternatives=alternatives,
        warnings=tuple(warnings),
    )
