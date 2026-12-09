"""Acoustically gated, review-only hypotheses for missing melodic notes.

This layer never inserts notes into MIDI. It requires an independent audio
onset, a stable pitched CQT component, phrase-contour support, and tonal or
chord evidence before surfacing a candidate.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import librosa
import numpy as np

from .pianist import NoteEvidence, select_melodic_line


@dataclass(frozen=True)
class AcousticPitch:
    pitch: int
    salience: float
    sustain: float


@dataclass(frozen=True)
class AcousticOnset:
    time: float
    strength: float
    pitches: tuple[AcousticPitch, ...]


@dataclass(frozen=True)
class MissingNoteHypothesis:
    start: float
    pitch: int
    score: float
    onset_strength: float
    pitch_salience: float
    contour_fit: float
    reasons: tuple[str, ...]
    applied: bool = False


@dataclass(frozen=True)
class MissingNoteReport:
    hypotheses: tuple[MissingNoteHypothesis, ...] = ()
    examined_onsets: int = 0
    rejected_candidates: int = 0
    warnings: tuple[str, ...] = ()


_MAJOR = (0, 2, 4, 5, 7, 9, 11)
_MINOR = (0, 2, 3, 5, 7, 8, 10)
_TONICS = {
    "C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5,
    "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11,
}
_CHORD_INTERVALS = {
    "major": (0, 4, 7), "minor": (0, 3, 7),
    "diminished": (0, 3, 6), "augmented": (0, 4, 8),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7),
    "dominant7": (0, 4, 7, 10), "major7": (0, 4, 7, 11),
    "minor7": (0, 3, 7, 10),
}


def _scale_pitch_classes(key: str | None, confidence: float) -> set[int] | None:
    if not key or confidence < 0.68:
        return None
    parts = key.strip().split()
    if len(parts) != 2 or parts[0] not in _TONICS:
        return None
    if parts[1].lower() == "major":
        intervals = _MAJOR
    elif parts[1].lower() == "minor":
        intervals = _MINOR
    else:
        return None
    tonic = _TONICS[parts[0]]
    return {(tonic + interval) % 12 for interval in intervals}


def _supported_by_chord(pitch: int, time: float, chords: Sequence) -> bool:
    for chord in chords:
        if not (
            float(chord.start) <= time < float(chord.end)
            and float(getattr(chord, "confidence", 0.0)) >= 0.68
            and float(getattr(chord, "margin", 0.0)) >= 0.02
        ):
            continue
        intervals = _CHORD_INTERVALS.get(str(chord.quality), ())
        if intervals and (pitch - int(chord.root)) % 12 in intervals:
            return True
    return False


def rank_missing_note_hypotheses(
    note_evidence: Iterable[NoteEvidence],
    acoustic_onsets: Iterable[AcousticOnset],
    *,
    key: str | None = None,
    key_confidence: float = 0.0,
    chord_segments: Iterable = (),
    maximum_anchor_gap_seconds: float = 1.5,
    maximum_hypotheses: int = 24,
) -> MissingNoteReport:
    """Rank candidates without editing MIDI or filling unsupported rests."""
    if not 0.0 <= key_confidence <= 1.0:
        raise ValueError("key_confidence must be between 0 and 1")
    if maximum_anchor_gap_seconds <= 0 or maximum_hypotheses < 1:
        raise ValueError("Invalid missing-note analysis limits")

    notes = tuple(note_evidence)
    onsets = tuple(sorted(acoustic_onsets, key=lambda item: item.time))
    chords = tuple(chord_segments)
    anchors = select_melodic_line(notes, minimum_pitch=55, maximum_pitch=88)
    scale = _scale_pitch_classes(key, key_confidence)
    if len(anchors) < 2:
        return MissingNoteReport(
            examined_onsets=len(onsets),
            warnings=("Chưa đủ hai nốt giai điệu đáng tin cậy; không đề xuất nốt thiếu.",),
        )

    hypotheses: list[MissingNoteHypothesis] = []
    rejected = 0
    for onset in onsets:
        if not 0.0 <= onset.time or not 0.0 <= onset.strength <= 1.0:
            rejected += 1
            continue
        if onset.strength < 0.60:
            rejected += 1
            continue

        previous = next(
            (note for note in reversed(anchors) if note.start < onset.time),
            None,
        )
        following = next(
            (note for note in anchors if note.start > onset.time),
            None,
        )
        if previous is None or following is None:
            rejected += 1
            continue
        if (
            onset.time - previous.start < 0.075
            or following.start - onset.time < 0.075
            or following.start - previous.start > maximum_anchor_gap_seconds
        ):
            rejected += 1
            continue

        expected = previous.pitch + (
            (following.pitch - previous.pitch)
            * (onset.time - previous.start)
            / max(1e-6, following.start - previous.start)
        )
        best: MissingNoteHypothesis | None = None
        for pitch_evidence in onset.pitches:
            pitch = int(pitch_evidence.pitch)
            if not 48 <= pitch <= 88:
                continue
            if not 0.0 <= pitch_evidence.salience <= 1.0:
                continue
            if not 0.0 <= pitch_evidence.sustain <= 1.0:
                continue
            if pitch_evidence.salience < 0.38 or pitch_evidence.sustain < 0.42:
                continue

            if any(
                note.pitch == pitch
                and abs(note.start - onset.time) <= 0.12
                for note in notes
            ):
                continue
            # Reject likely octave/compound harmonics of an already represented
            # lower note; this is a conservative safeguard, not source separation.
            if any(
                note.start <= onset.time < note.end
                and pitch - note.pitch in (12, 19, 24)
                for note in notes
            ):
                continue

            contour_distance = abs(pitch - expected)
            if contour_distance > 3.0:
                continue
            contour_fit = max(0.0, 1.0 - contour_distance / 4.0)
            chord_supported = _supported_by_chord(pitch, onset.time, chords)
            scale_supported = scale is not None and pitch % 12 in scale
            if not (chord_supported or scale_supported):
                continue

            tonal_fit = 1.0 if chord_supported else 0.78
            score = (
                0.28 * onset.strength
                + 0.27 * pitch_evidence.salience
                + 0.25 * contour_fit
                + 0.20 * tonal_fit
            )
            if score < 0.70:
                continue
            reasons = [
                "có đỉnh onset độc lập trong âm thanh",
                "cao độ có năng lượng ổn định qua nhiều khung CQT",
                "nối hợp lý đường nét giữa hai nốt giai điệu",
            ]
            if chord_supported:
                reasons.append("được hợp âm có độ tin cậy cao hỗ trợ")
            elif scale_supported:
                reasons.append("phù hợp giọng nhạc có độ tin cậy cao")
            candidate = MissingNoteHypothesis(
                start=float(onset.time),
                pitch=pitch,
                score=float(min(1.0, score)),
                onset_strength=float(onset.strength),
                pitch_salience=float(pitch_evidence.salience),
                contour_fit=float(contour_fit),
                reasons=tuple(reasons),
            )
            if best is None or candidate.score > best.score:
                best = candidate

        if best is None:
            rejected += 1
        else:
            hypotheses.append(best)

    hypotheses.sort(key=lambda item: (-item.score, item.start))
    # Keep at most one candidate in a 90 ms window to avoid duplicate attacks.
    deduplicated: list[MissingNoteHypothesis] = []
    for candidate in hypotheses:
        if any(abs(candidate.start - old.start) <= 0.09 for old in deduplicated):
            continue
        deduplicated.append(candidate)
        if len(deduplicated) >= maximum_hypotheses:
            break

    warnings = (
        ("Đây là gợi ý cần người nghe xác nhận; không có nốt nào được tự chèn vào MIDI.",)
        if deduplicated else
        ("Không có nốt thiếu nào vượt qua đồng thời các ngưỡng onset, cao độ, câu nhạc và hòa âm.",)
    )
    return MissingNoteReport(
        hypotheses=tuple(deduplicated),
        examined_onsets=len(onsets),
        rejected_candidates=rejected,
        warnings=warnings,
    )


def analyze_missing_note_hypotheses(
    samples: np.ndarray,
    sample_rate: int,
    note_evidence: Iterable[NoteEvidence],
    *,
    key: str | None = None,
    key_confidence: float = 0.0,
    chord_segments: Iterable = (),
) -> MissingNoteReport:
    """Extract independent onset/CQT evidence, then rank review-only candidates."""
    y = np.asarray(samples, dtype=np.float32).reshape(-1)
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if y.size < int(sample_rate * 1.0) or not np.any(np.abs(y) > 1e-7):
        return MissingNoteReport(warnings=("Âm thanh quá ngắn hoặc im lặng; bỏ qua dò nốt thiếu.",))

    hop = 512
    onset_envelope = librosa.onset.onset_strength(y=y, sr=sample_rate, hop_length=hop)
    if onset_envelope.size == 0 or float(np.max(onset_envelope)) <= 1e-8:
        return MissingNoteReport(warnings=("Không phát hiện được onset âm thanh rõ ràng.",))
    frames = librosa.onset.onset_detect(
        onset_envelope=onset_envelope,
        sr=sample_rate,
        hop_length=hop,
        backtrack=False,
        units="frames",
    )
    if len(frames) == 0:
        return MissingNoteReport(warnings=("Không có onset đủ rõ để kiểm tra nốt thiếu.",))

    cqt = np.abs(
        librosa.cqt(
            y,
            sr=sample_rate,
            hop_length=hop,
            fmin=librosa.note_to_hz("C2"),
            n_bins=60,
            bins_per_octave=12,
        )
    )
    p95 = max(float(np.percentile(onset_envelope, 95)), 1e-8)
    acoustic_events: list[AcousticOnset] = []
    for frame in frames:
        frame = int(frame)
        if frame >= cqt.shape[1]:
            continue
        strength = min(1.0, float(onset_envelope[min(frame, onset_envelope.size - 1)]) / p95)
        segment = cqt[:, frame:min(cqt.shape[1], frame + 4)]
        if segment.size == 0:
            continue
        energy = np.mean(segment, axis=1)
        maximum = max(float(np.max(energy)), 1e-8)
        pitches: list[AcousticPitch] = []
        for index in range(1, len(energy) - 1):
            if energy[index] < energy[index - 1] or energy[index] < energy[index + 1]:
                continue
            salience = float(energy[index] / maximum)
            attack_energy = float(cqt[index, frame])
            tail = cqt[index, frame + 1:min(cqt.shape[1], frame + 4)]
            sustain_energy = float(np.mean(tail)) if tail.size else 0.0
            sustain = min(1.0, sustain_energy / max(attack_energy, 1e-8))
            if salience >= 0.38:
                pitches.append(AcousticPitch(36 + index, salience, sustain))
        pitches.sort(key=lambda item: item.salience, reverse=True)
        acoustic_events.append(
            AcousticOnset(frame * hop / sample_rate, strength, tuple(pitches[:8]))
        )

    return rank_missing_note_hypotheses(
        note_evidence,
        acoustic_events,
        key=key,
        key_confidence=key_confidence,
        chord_segments=chord_segments,
    )
