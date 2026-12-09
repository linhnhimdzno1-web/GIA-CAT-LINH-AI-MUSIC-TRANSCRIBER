"""Conservative whole-song section segmentation and recurrence hypotheses.

Section boundaries are descriptive audio-derived candidates, not ground-truth
Verse/Chorus labels. This module never edits transcription notes or MIDI.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import librosa
import numpy as np


@dataclass(frozen=True)
class SectionSegment:
    index: int
    start: float
    end: float
    energy: float
    note_density: float
    novelty_at_start: float
    recurrence_group: int | None


@dataclass(frozen=True)
class SectionAnalysisReport:
    sections: tuple[SectionSegment, ...]
    candidate_boundaries: tuple[float, ...]
    warnings: tuple[str, ...]


def _cosine_distance(left: np.ndarray, right: np.ndarray) -> float:
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= 1e-9:
        return 0.0
    return float(np.clip(1.0 - np.dot(left, right) / denominator, 0.0, 2.0))


def _boundary_candidates(
    descriptors: np.ndarray,
    times: np.ndarray,
    *,
    minimum_gap_seconds: float,
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    if descriptors.ndim != 2 or descriptors.shape[0] < 4:
        return (), ()
    novelty = np.asarray([
        _cosine_distance(descriptors[index - 1], descriptors[index])
        for index in range(1, descriptors.shape[0])
    ], dtype=np.float64)
    median = float(np.median(novelty))
    mad = float(np.median(np.abs(novelty - median)))
    threshold = median + max(0.12, 2.5 * mad)
    candidates = [
        index for index, value in enumerate(novelty)
        if value >= threshold
        and value >= (novelty[index - 1] if index else -1.0)
        and value >= (novelty[index + 1] if index + 1 < len(novelty) else -1.0)
    ]
    selected: list[int] = []
    for index in sorted(candidates, key=lambda item: novelty[item], reverse=True):
        if all(abs(float(times[index + 1]) - float(times[old + 1])) >= minimum_gap_seconds
               for old in selected):
            selected.append(index)
    selected.sort()
    return (
        tuple(float(times[index + 1]) for index in selected),
        tuple(float(novelty[index]) for index in selected),
    )


def analyze_sections(
    samples: np.ndarray,
    sample_rate: int,
    note_evidence: Iterable = (),
    *,
    window_seconds: float = 4.0,
    minimum_gap_seconds: float = 8.0,
) -> SectionAnalysisReport:
    """Estimate section changes from chroma, energy and note-density descriptors."""
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if window_seconds < 1.0 or minimum_gap_seconds <= 0:
        raise ValueError("window_seconds must be >= 1 and minimum_gap_seconds positive")
    duration = audio.size / sample_rate
    if duration < window_seconds * 2:
        return SectionAnalysisReport((), (), (
            "Bài quá ngắn để phân đoạn cấu trúc đáng tin cậy.",
        ))
    if float(np.max(np.abs(audio), initial=0.0)) < 1e-7:
        return SectionAnalysisReport((), (), ("Audio gần như im lặng; không phân tích cấu trúc.",))

    hop = 1024
    chroma = librosa.feature.chroma_stft(y=audio, sr=sample_rate, hop_length=hop)
    rms = librosa.feature.rms(y=audio, frame_length=2048, hop_length=hop)[0]
    frame_times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sample_rate, hop_length=hop)
    notes = [note for note in note_evidence if float(note.end) > float(note.start)]
    windows = []
    starts = np.arange(0.0, max(0.0, duration - window_seconds) + 1e-6, window_seconds / 2.0)
    for start in starts:
        end = min(duration, float(start) + window_seconds)
        mask = (frame_times >= start) & (frame_times < end)
        if not np.any(mask):
            continue
        harmonic = np.mean(chroma[:, mask], axis=1)
        energy = float(np.mean(rms[mask]))
        count = sum(float(note.start) < end and float(note.end) > start for note in notes)
        density = count / max(0.1, end - float(start))
        windows.append((float(start) + window_seconds / 2.0, harmonic, energy, density))
    if len(windows) < 4:
        return SectionAnalysisReport((), (), (
            "Không đủ cửa sổ phân tích để nhận diện chuyển đoạn.",
        ))

    descriptors = []
    for _, harmonic, energy, density in windows:
        descriptors.append(np.concatenate((
            harmonic / (np.linalg.norm(harmonic) + 1e-9),
            np.asarray([np.log1p(energy * 100.0), np.log1p(density)], dtype=np.float32),
        )))
    times = np.asarray([item[0] for item in windows], dtype=np.float64)
    boundaries, strengths = _boundary_candidates(
        np.asarray(descriptors, dtype=np.float64),
        times,
        minimum_gap_seconds=minimum_gap_seconds,
    )
    cuts = (0.0, *boundaries, duration)
    sections: list[SectionSegment] = []
    for index, (start, end) in enumerate(zip(cuts, cuts[1:])):
        selected = [item for item in windows if start <= item[0] < end]
        if not selected:
            continue
        harmonic = np.mean([item[1] for item in selected], axis=0)
        energy = float(np.mean([item[2] for item in selected]))
        density = float(np.mean([item[3] for item in selected]))
        novelty = strengths[boundaries.index(start)] if start in boundaries else 0.0
        sections.append(SectionSegment(
            index=len(sections), start=float(start), end=float(end),
            energy=energy, note_density=density,
            novelty_at_start=float(novelty), recurrence_group=None,
        ))

    # Similarity groups are deliberately conservative: they suggest recurring
    # material without deciding whether it is a verse, chorus or bridge.
    recurrence: dict[int, list[int]] = {}
    section_vectors = []
    for section in sections:
        selected = [item for item in windows if section.start <= item[0] < section.end]
        vector = np.mean([item[1] for item in selected], axis=0)
        section_vectors.append(vector / (np.linalg.norm(vector) + 1e-9))
    group_id = 0
    assigned: dict[int, int] = {}
    for index, vector in enumerate(section_vectors):
        if index in assigned:
            continue
        matches = [other for other in range(index + 1, len(section_vectors))
                   if _cosine_distance(vector, section_vectors[other]) <= 0.08]
        if matches:
            assigned[index] = group_id
            for other in matches:
                assigned[other] = group_id
            group_id += 1
    sections = [
        SectionSegment(
            section.index, section.start, section.end, section.energy,
            section.note_density, section.novelty_at_start, assigned.get(section.index),
        )
        for section in sections
    ]
    warnings = [
        "Ranh giới và nhóm lặp là giả thuyết dựa trên âm sắc/hòa âm/năng lượng, cần nghe xác nhận.",
        "Không tự gán nhãn Intro, Verse, Chorus, Bridge hoặc Outro khi chưa đủ bằng chứng.",
    ]
    if len(sections) <= 1:
        warnings.append("Chưa phát hiện chuyển đoạn đủ rõ; giữ nguyên giả thuyết một phần liên tục.")
    return SectionAnalysisReport(tuple(sections), boundaries, tuple(warnings))
