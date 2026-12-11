"""Vocal-stem evidence retention diagnostics for exported piano MIDI.

This measures how much fused note evidence explicitly supported by the
Demucs/Basic Pitch vocal stem survives into the exported melody track. It is
not ground-truth vocal transcription accuracy and never edits or generates
notes. Octave-only matching is allowed because the piano arranger may place a
vocal line in a different octave.
"""
from __future__ import annotations

from collections.abc import Iterable

import pretty_midi


def summarize_vocal_evidence_retention(
    note_evidence: Iterable,
    midi: pretty_midi.PrettyMIDI,
    *,
    phrase_gap_seconds: float = 0.85,
    onset_tolerance_seconds: float = 0.14,
    minimum_overlap_ratio: float = 0.15,
) -> dict:
    """Compare vocal-lead fused evidence with exported right-hand MIDI notes.

    Matching is one-to-one, pitch-class preserving (same octave or +/-12),
    onset tolerant and overlap aware. Phrase grouping is a diagnostic heuristic.
    """
    if phrase_gap_seconds <= 0 or onset_tolerance_seconds < 0:
        raise ValueError("Invalid phrase or onset tolerance")
    if not 0.0 <= minimum_overlap_ratio <= 1.0:
        raise ValueError("minimum_overlap_ratio must be between 0 and 1")

    vocal = [
        note for note in note_evidence
        if note.end > note.start
        and any(
            getattr(item, "source", None) == "vocal_lead"
            for item in getattr(note, "provenance", ())
        )
    ]
    vocal.sort(key=lambda note: (float(note.start), int(note.pitch)))

    melody_tracks = [
        track for track in midi.instruments
        if "right hand" in track.name.lower() or "melody" in track.name.lower()
    ]
    if not melody_tracks and midi.instruments:
        melody_tracks = [midi.instruments[0]]
    melody_notes = sorted(
        (note for track in melody_tracks for note in track.notes),
        key=lambda note: (note.start, note.pitch),
    )

    if not vocal:
        return {
            "status": "unavailable",
            "method": "vocal_lead_evidence_to_exported_melody_one_to_one",
            "interpretation": (
                "No fused events carried vocal_lead provenance. This is not "
                "evidence that the source contains no singing."
            ),
            "vocal_evidence_events": 0,
            "matched_events": 0,
            "unmatched_events": 0,
            "retention_ratio": None,
            "phrase_count": 0,
            "phrases_with_retained_evidence": 0,
            "phrases_without_retained_evidence": [],
        }

    # Candidate pairs are globally sorted by match quality so one exported
    # note cannot claim several nearby vocal evidence events (or vice versa).
    pairs = []
    for vocal_index, source_note in enumerate(vocal):
        for midi_index, output_note in enumerate(melody_notes):
            if (int(source_note.pitch) - int(output_note.pitch)) % 12 != 0:
                continue
            if abs(int(source_note.pitch) - int(output_note.pitch)) not in (0, 12):
                continue
            onset_delta = abs(float(source_note.start) - float(output_note.start))
            if onset_delta > onset_tolerance_seconds:
                continue
            overlap = max(
                0.0,
                min(float(source_note.end), float(output_note.end))
                - max(float(source_note.start), float(output_note.start)),
            )
            shorter = max(
                0.04,
                min(
                    float(source_note.end) - float(source_note.start),
                    float(output_note.end) - float(output_note.start),
                ),
            )
            overlap_ratio = overlap / shorter
            if overlap_ratio < minimum_overlap_ratio:
                continue
            pairs.append((
                onset_delta + (1.0 - overlap_ratio) * 0.04
                + abs(int(source_note.pitch) - int(output_note.pitch)) * 0.001,
                vocal_index,
                midi_index,
            ))

    used_vocal = set()
    used_midi = set()
    for _score, vocal_index, midi_index in sorted(pairs):
        if vocal_index in used_vocal or midi_index in used_midi:
            continue
        used_vocal.add(vocal_index)
        used_midi.add(midi_index)

    phrases = []
    for index, note in enumerate(vocal):
        if (
            not phrases
            or float(note.start) - float(phrases[-1]["end"]) > phrase_gap_seconds
        ):
            phrases.append({
                "index": len(phrases) + 1,
                "start": float(note.start),
                "end": float(note.end),
                "event_indices": [index],
            })
        else:
            phrases[-1]["end"] = max(phrases[-1]["end"], float(note.end))
            phrases[-1]["event_indices"].append(index)

    covered_phrases = 0
    uncovered_phrases = []
    for phrase in phrases:
        retained = [
            event_index for event_index in phrase["event_indices"]
            if event_index in used_vocal
        ]
        if retained:
            covered_phrases += 1
        else:
            uncovered_phrases.append({
                "phrase_index": phrase["index"],
                "start_seconds": round(phrase["start"], 3),
                "end_seconds": round(phrase["end"], 3),
                "vocal_evidence_events": len(phrase["event_indices"]),
            })

    matched = len(used_vocal)
    return {
        "status": "measured",
        "method": "vocal_lead_evidence_to_exported_melody_one_to_one",
        "interpretation": (
            "Retention of the ensemble's own vocal_lead note evidence in the "
            "exported melody track; not ground-truth vocal phrase accuracy. "
            "Octave-only differences are accepted. No notes are generated."
        ),
        "vocal_evidence_events": len(vocal),
        "matched_events": matched,
        "unmatched_events": len(vocal) - matched,
        "retention_ratio": round(matched / len(vocal), 4),
        "phrase_gap_seconds": phrase_gap_seconds,
        "onset_tolerance_seconds": onset_tolerance_seconds,
        "phrase_count": len(phrases),
        "phrases_with_retained_evidence": covered_phrases,
        "phrases_without_retained_evidence": uncovered_phrases,
    }
