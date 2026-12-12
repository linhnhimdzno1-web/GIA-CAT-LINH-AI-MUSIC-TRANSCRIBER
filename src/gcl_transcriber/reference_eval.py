"""Alignment-aware evaluation of a predicted MIDI against a piano reference.

The reference MIDI is mapped onto the source-audio timeline using
audio_time = offset_seconds + scale * reference_time. This is diagnostic
benchmarking, not automatic rewriting of either MIDI file.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path
from statistics import median

import librosa
import numpy as np
import pretty_midi
from scipy.optimize import linear_sum_assignment


@dataclass(frozen=True)
class AlignmentEstimate:
    offset_seconds: float
    time_scale: float
    chroma_similarity: float
    compared_seconds: float


@dataclass(frozen=True)
class MidiEvaluation:
    reference_notes: int
    predicted_notes: int
    matched_notes: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float
    onset_mae_seconds: float | None
    offset_mae_seconds: float | None
    duration_mae_seconds: float | None
    velocity_mae: float | None
    predicted_duration_seconds: float = 0.0
    predicted_notes_per_second: float = 0.0
    median_note_duration_seconds: float | None = None
    long_note_ratio_over_2_seconds: float = 0.0
    peak_polyphony: int = 0
    melody_contour_similarity: float | None = None

    def to_dict(self) -> dict[str, int | float | None]:
        return asdict(self)


def _notes(midi: pretty_midi.PrettyMIDI) -> list[pretty_midi.Note]:
    return sorted(
        (note for track in midi.instruments for note in track.notes),
        key=lambda note: (note.start, note.pitch, note.end),
    )


def estimate_audio_midi_alignment(
    audio_path: str | Path,
    reference_midi_path: str | Path,
    *,
    min_offset_seconds: float = 0.0,
    max_offset_seconds: float = 40.0,
    offset_step_seconds: float = 0.5,
    min_time_scale: float = 0.85,
    max_time_scale: float = 1.20,
    time_scale_step: float = 0.01,
    sample_rate: int = 11025,
    hop_seconds: float = 0.2,
) -> AlignmentEstimate:
    """Estimate global offset and tempo scale using audio and MIDI chroma.

    The comparison uses absolute note event times parsed from the MIDI, not
    its tempo-map labels. A global scale cannot repair local timing corruption.
    """
    if max_offset_seconds < min_offset_seconds or offset_step_seconds <= 0:
        raise ValueError("invalid offset search range")
    if max_time_scale < min_time_scale or time_scale_step <= 0:
        raise ValueError("invalid time-scale search range")
    if hop_seconds <= 0:
        raise ValueError("hop_seconds must be positive")

    audio, _ = librosa.load(str(audio_path), sr=sample_rate, mono=True)
    if audio.size == 0:
        raise ValueError("audio contains no samples")
    hop_length = max(1, round(sample_rate * hop_seconds))
    chroma_audio = librosa.feature.chroma_stft(
        y=audio, sr=sample_rate, n_fft=4096, hop_length=hop_length
    ).astype(np.float32)
    audio_norm = chroma_audio / (
        np.linalg.norm(chroma_audio, axis=0, keepdims=True) + 1e-8
    )

    reference = pretty_midi.PrettyMIDI(str(reference_midi_path))
    reference_notes = _notes(reference)
    if not reference_notes:
        raise ValueError("reference MIDI contains no note events")
    dt = hop_length / sample_rate
    reference_frames = max(1, int(np.ceil(reference.get_end_time() / dt)) + 1)
    midi_chroma = np.zeros((12, reference_frames), dtype=np.float32)
    for note in reference_notes:
        begin = max(0, int(note.start / dt))
        finish = min(reference_frames, int(np.ceil(note.end / dt)) + 1)
        if finish > begin:
            midi_chroma[note.pitch % 12, begin:finish] += 1.0

    active = np.flatnonzero(np.linalg.norm(midi_chroma, axis=0) > 0)
    if active.size < 20:
        raise ValueError("reference MIDI has too few active frames to align")
    midi_norm = midi_chroma[:, active]
    midi_norm /= np.linalg.norm(midi_norm, axis=0, keepdims=True) + 1e-8

    best: AlignmentEstimate | None = None
    offsets = np.arange(
        min_offset_seconds,
        max_offset_seconds + offset_step_seconds * 0.5,
        offset_step_seconds,
    )
    scales = np.arange(
        min_time_scale,
        max_time_scale + time_scale_step * 0.5,
        time_scale_step,
    )
    audio_frame_count = audio_norm.shape[1]
    for scale in scales:
        scaled_times = active.astype(np.float64) * dt * scale
        for offset in offsets:
            audio_indices = np.rint((offset + scaled_times) / dt).astype(np.int64)
            valid = (audio_indices >= 0) & (audio_indices < audio_frame_count)
            if np.count_nonzero(valid) < 20:
                continue
            similarities = np.sum(
                midi_norm[:, valid] * audio_norm[:, audio_indices[valid]],
                axis=0,
            )
            candidate = AlignmentEstimate(
                offset_seconds=float(offset),
                time_scale=float(scale),
                # Divide by all active reference frames, not only overlapping
                # frames, so a candidate cannot win by matching a short excerpt.
                chroma_similarity=float(np.sum(similarities) / active.size),
                compared_seconds=float(np.count_nonzero(valid) * dt),
            )
            if best is None or candidate.chroma_similarity > best.chroma_similarity:
                best = candidate

    if best is None:
        raise ValueError("no overlapping audio/MIDI frames found in alignment range")
    return best


def _peak_polyphony(notes: list[pretty_midi.Note]) -> int:
    events = sorted(
        [(note.start, 1) for note in notes] + [(note.end, -1) for note in notes],
        key=lambda item: (item[0], item[1]),
    )
    active = peak = 0
    for _time, delta in events:
        active += delta
        peak = max(peak, active)
    return peak


def _melody_contour(notes: list[pretty_midi.Note]) -> list[int]:
    upper = sorted(
        (note for note in notes if 55 <= note.pitch <= 88),
        key=lambda note: (note.start, note.pitch),
    )
    groups: list[list[pretty_midi.Note]] = []
    for note in upper:
        if not groups or note.start - groups[-1][0].start > 0.085:
            groups.append([note])
        else:
            groups[-1].append(note)
    melody = [max(group, key=lambda item: item.pitch).pitch for group in groups]
    return [
        1 if following > current else -1 if following < current else 0
        for current, following in pairwise(melody)
    ]


def evaluate_midi_notes(
    predicted_midi_path: str | Path,
    reference_midi_path: str | Path,
    *,
    reference_offset_seconds: float = 0.0,
    reference_time_scale: float = 1.0,
    onset_tolerance_seconds: float = 0.10,
) -> MidiEvaluation:
    """One-to-one pitch/onset matching after mapping reference to audio time."""
    if reference_time_scale <= 0:
        raise ValueError("reference_time_scale must be positive")
    if onset_tolerance_seconds <= 0:
        raise ValueError("onset_tolerance_seconds must be positive")

    predicted = _notes(pretty_midi.PrettyMIDI(str(predicted_midi_path)))
    reference = _notes(pretty_midi.PrettyMIDI(str(reference_midi_path)))
    transformed_reference = [
        (
            note.pitch,
            reference_offset_seconds + note.start * reference_time_scale,
            reference_offset_seconds + note.end * reference_time_scale,
            note.velocity,
        )
        for note in reference
    ]

    predicted_by_pitch: dict[int, list[pretty_midi.Note]] = {}
    reference_by_pitch: dict[int, list[tuple[int, float, float, int]]] = {}
    for note in predicted:
        predicted_by_pitch.setdefault(note.pitch, []).append(note)
    for event in transformed_reference:
        reference_by_pitch.setdefault(event[0], []).append(event)

    onset_errors: list[float] = []
    offset_errors: list[float] = []
    duration_errors: list[float] = []
    velocity_errors: list[float] = []
    matched = 0

    for pitch in sorted(set(predicted_by_pitch) | set(reference_by_pitch)):
        predicted_pitch = predicted_by_pitch.get(pitch, [])
        reference_pitch = reference_by_pitch.get(pitch, [])
        if not predicted_pitch or not reference_pitch:
            continue
        predicted_pitch.sort(key=lambda note: note.start)
        reference_pitch.sort(key=lambda event: event[1])
        predicted_starts = np.asarray([note.start for note in predicted_pitch])
        reference_starts = np.asarray([event[1] for event in reference_pitch])
        onset_cost = np.abs(predicted_starts[:, None] - reference_starts[None, :])
        duration_cost = np.abs(
            np.asarray([note.end - note.start for note in predicted_pitch])[:, None]
            - np.asarray([event[2] - event[1] for event in reference_pitch])[None, :]
        )
        cost = onset_cost + 0.05 * duration_cost
        cost[onset_cost > onset_tolerance_seconds] = 1e6
        rows, columns = linear_sum_assignment(cost)
        for row, column in zip(rows, columns, strict=True):
            if onset_cost[row, column] > onset_tolerance_seconds:
                continue
            predicted_note = predicted_pitch[row]
            reference_event = reference_pitch[column]
            matched += 1
            onset_errors.append(float(onset_cost[row, column]))
            offset_errors.append(abs(predicted_note.end - reference_event[2]))
            duration_errors.append(abs(
                (predicted_note.end - predicted_note.start)
                - (reference_event[2] - reference_event[1])
            ))
            velocity_errors.append(abs(predicted_note.velocity - reference_event[3]))

    predicted_count = len(predicted)
    reference_count = len(reference)
    false_positives = predicted_count - matched
    false_negatives = reference_count - matched
    precision = matched / predicted_count if predicted_count else 0.0
    recall = matched / reference_count if reference_count else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    def mean_or_none(values: list[float]) -> float | None:
        return float(np.mean(values)) if values else None

    predicted_durations = [note.end - note.start for note in predicted]
    predicted_end = max((note.end for note in predicted), default=0.0)
    contour_predicted = _melody_contour(predicted)
    contour_reference = _melody_contour([
        pretty_midi.Note(
            velocity=velocity,
            pitch=pitch,
            start=start,
            end=end,
        )
        for pitch, start, end, velocity in transformed_reference
    ])
    contour_similarity = (
        SequenceMatcher(
            None, contour_predicted, contour_reference, autojunk=False
        ).ratio()
        if contour_predicted and contour_reference else None
    )
    long_note_ratio = (
        sum(duration > 2.0 for duration in predicted_durations) / predicted_count
        if predicted_count else 0.0
    )

    return MidiEvaluation(
        reference_notes=reference_count,
        predicted_notes=predicted_count,
        matched_notes=matched,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        f1=f1,
        onset_mae_seconds=mean_or_none(onset_errors),
        offset_mae_seconds=mean_or_none(offset_errors),
        duration_mae_seconds=mean_or_none(duration_errors),
        velocity_mae=mean_or_none(velocity_errors),
        predicted_duration_seconds=predicted_end,
        predicted_notes_per_second=(
            predicted_count / predicted_end if predicted_end > 0 else 0.0
        ),
        median_note_duration_seconds=(
            float(median(predicted_durations)) if predicted_durations else None
        ),
        long_note_ratio_over_2_seconds=long_note_ratio,
        peak_polyphony=_peak_polyphony(predicted),
        melody_contour_similarity=contour_similarity,
    )
