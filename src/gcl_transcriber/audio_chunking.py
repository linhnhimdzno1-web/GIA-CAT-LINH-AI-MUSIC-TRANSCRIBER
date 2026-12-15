"""Long-audio chunk execution with overlap, timestamp restoration and edge dedup."""
from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf

from .audio import load_audio
from .pianist import EvidenceContribution, NoteEvidence


def _offset_note(note: NoteEvidence, offset: float) -> NoteEvidence:
    return NoteEvidence(
        pitch=note.pitch,
        start=max(0.0, note.start + offset),
        end=max(note.start + offset + 0.001, note.end + offset),
        confidence=note.confidence,
        velocity=note.velocity,
        salience=note.salience,
        provenance=tuple(
            EvidenceContribution(
                source=item.source,
                pitch=item.pitch,
                start=item.start + offset,
                end=item.end + offset,
                confidence=item.confidence,
                salience=item.salience,
                velocity=item.velocity,
            )
            for item in note.provenance
        ),
        role=note.role,
    )


def _merge_overlap_duplicates(
    events: list[tuple[int, float, float, NoteEvidence]],
    onset_tolerance: float = 0.10,
) -> list[NoteEvidence]:
    """Merge the same note detected in adjacent chunk overlap, not whole-song repeats."""
    kept: list[tuple[int, float, float, NoteEvidence]] = []
    for chunk_index, chunk_start, chunk_end, note in sorted(
        events, key=lambda item: (item[3].start, item[3].pitch)
    ):
        duplicate_index = None
        for index, (old_chunk, old_start, old_end, old_note) in enumerate(kept):
            if old_chunk == chunk_index or old_end <= chunk_start or chunk_end <= old_start:
                continue
            in_shared_window = (
                note.start < old_end
                and old_note.start < chunk_end
                and abs(note.start - old_note.start) <= onset_tolerance
            )
            overlap = max(
                0.0,
                min(note.end, old_note.end) - max(note.start, old_note.start),
            )
            shorter = max(0.04, min(
                note.end - note.start, old_note.end - old_note.start
            ))
            if in_shared_window and overlap / shorter >= 0.25:
                duplicate_index = index
                break
        if duplicate_index is None:
            kept.append((chunk_index, chunk_start, chunk_end, note))
            continue

        old_chunk, old_start, old_end, old_note = kept[duplicate_index]
        preferred = max(
            (old_note, note),
            key=lambda item: (item.confidence * item.salience, item.velocity),
        )
        merged = NoteEvidence(
            pitch=preferred.pitch,
            start=min(old_note.start, note.start),
            end=max(old_note.end, note.end),
            confidence=max(old_note.confidence, note.confidence),
            velocity=preferred.velocity,
            salience=max(old_note.salience, note.salience),
            provenance=tuple(dict.fromkeys(old_note.provenance + note.provenance)),
            role=preferred.role,
        )
        kept[duplicate_index] = (
            old_chunk, min(old_start, chunk_start), max(old_end, chunk_end), merged
        )
    return sorted(
        (item[3] for item in kept),
        key=lambda note: (note.start, note.pitch),
    )


def run_chunked_audio_model(
    audio_path: str | Path,
    runner: Callable[[Path], tuple[list[NoteEvidence], list[dict[str, float]], str]],
    *,
    segment_seconds: float = 45.0,
    overlap_seconds: float = 3.0,
    chunk_threshold_seconds: float = 60.0,
    cancel_check: Callable[[], None] | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str, int]:
    """Run a backend on a whole short clip or overlap chunks of a long clip.

    Returned note/pedal times are always restored to the original audio timeline.
    The model is called sequentially, allowing the application to keep only one
    heavyweight inference model resident in memory.
    """
    if segment_seconds <= 0 or overlap_seconds < 0 or overlap_seconds >= segment_seconds:
        raise ValueError("Invalid audio chunk/overlap configuration.")
    source = Path(audio_path)
    audio = load_audio(source, sample_rate=22050)
    samples = np.asarray(audio.samples, dtype=np.float32)
    sample_rate = audio.sample_rate
    if samples.size == 0:
        raise ValueError("Audio contains no samples.")
    total_samples = samples.size
    duration = total_samples / sample_rate
    if duration <= chunk_threshold_seconds:
        if cancel_check is not None:
            cancel_check()
        if progress_callback is not None:
            progress_callback(0, 1)
        # Normalize even short source clips to PCM WAV. This guarantees that
        # the model adapters consume the same decoded audio as the timeline,
        # including MP3 files handled by the bundled FFmpeg fallback.
        with tempfile.TemporaryDirectory(prefix="gcl_audio_full_") as workspace:
            normalized_path = Path(workspace) / "full_mix.wav"
            sf.write(
                normalized_path,
                samples,
                sample_rate,
                subtype="PCM_16",
            )
            notes, pedals, backend = runner(normalized_path)
        if progress_callback is not None:
            progress_callback(1, 1)
        return notes, pedals, backend, 1

    segment_samples = max(1, round(segment_seconds * sample_rate))
    overlap_samples = round(overlap_seconds * sample_rate)
    step_samples = segment_samples - overlap_samples
    if step_samples <= 0:
        raise ValueError("Audio chunk step must be positive.")

    events: list[tuple[int, float, float, NoteEvidence]] = []
    pedals: list[dict[str, float]] = []
    backend_name: str | None = None
    chunk_count = 0
    starts = list(range(0, total_samples, step_samples))
    valid_starts: list[int] = []
    for chunk_index, start_sample in enumerate(starts):
        end_sample = min(total_samples, start_sample + segment_samples)
        if end_sample - start_sample <= round(2.0 * sample_rate) and chunk_index > 0:
            # A tiny trailing fragment is better covered by the previous
            # overlapping chunk than by a fresh model warm-up.
            break
        valid_starts.append(start_sample)

    chunk_total = len(valid_starts)
    if progress_callback is not None:
        progress_callback(0, chunk_total)

    with tempfile.TemporaryDirectory(prefix="gcl_audio_chunks_") as workspace:
        for chunk_index, start_sample in enumerate(valid_starts):
            if cancel_check is not None:
                cancel_check()
            end_sample = min(total_samples, start_sample + segment_samples)
            chunk = samples[..., start_sample:end_sample]
            write_samples = chunk
            chunk_path = Path(workspace) / f"chunk_{chunk_index:04d}.wav"
            sf.write(chunk_path, write_samples, sample_rate, subtype="PCM_16")
            notes, chunk_pedals, backend = runner(chunk_path)
            backend_name = backend_name or backend
            offset = start_sample / sample_rate
            absolute_end = end_sample / sample_rate
            chunk_count += 1
            for note in notes:
                adjusted = _offset_note(note, offset)
                events.append((
                    chunk_index, offset, absolute_end, adjusted
                ))
            for pedal in chunk_pedals:
                pedals.append({
                    "start": max(0.0, float(pedal["start"]) + offset),
                    "end": max(0.0, float(pedal["end"]) + offset),
                })
            if progress_callback is not None:
                progress_callback(chunk_index + 1, chunk_total)

    if backend_name is None or chunk_count == 0:
        raise RuntimeError("Audio chunking did not produce any model result.")
    merged_pedals: list[dict[str, float]] = []
    for pedal in sorted(pedals, key=lambda item: item["start"]):
        if (
            merged_pedals
            and pedal["start"] <= merged_pedals[-1]["end"] + 0.10
        ):
            merged_pedals[-1]["end"] = max(
                merged_pedals[-1]["end"], pedal["end"]
            )
        else:
            merged_pedals.append(pedal)
    return (
        _merge_overlap_duplicates(events),
        merged_pedals,
        backend_name,
        chunk_count,
    )
