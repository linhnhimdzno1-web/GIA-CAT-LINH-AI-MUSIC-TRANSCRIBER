"""Vocal-stem evidence retention diagnostics for exported piano MIDI.

This measures how much fused note evidence explicitly supported by the
Demucs/Basic Pitch vocal stem survives into the exported melody track. It is
not ground-truth vocal transcription accuracy and never edits or generates
notes. Strict retention allows up to one octave of voicing change; a separate
pitch-class diagnostic allows up to two octaves for register-fitted piano lines.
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

    Strict matching is one-to-one, pitch-class preserving (same octave or +/-12),
    onset tolerant and overlap aware. A separate diagnostic permits +/-24 semitones
    to identify intentional two-octave register placement without claiming
    exact pitch/register accuracy. Phrase grouping is heuristic.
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
            "pitch_class_aligned_events_within_two_octaves": 0,
            "pitch_class_alignment_ratio_within_two_octaves": None,
            "same_register_matches": 0,
            "one_octave_register_shift_matches": 0,
            "two_octave_register_shift_matches": 0,
            "phrase_count": 0,
            "phrases_with_retained_evidence": 0,
            "phrases_without_retained_evidence": [],
            "phrases_with_pitch_class_alignment_within_two_octaves": 0,
            "phrases_without_pitch_class_alignment_within_two_octaves": [],
        }

    # Strict matching allows the same pitch or a one-octave voicing change.
    # A separate register-aware diagnostic also allows two octaves because the
    # ensemble arranger can deliberately lift a low vocal anchor into the
    # practical right-hand register. This must never be confused with exact
    # pitch/register accuracy.
    strict_pairs = []
    register_aware_pairs = []
    for vocal_index, source_note in enumerate(vocal):
        for midi_index, output_note in enumerate(melody_notes):
            pitch_delta = abs(int(source_note.pitch) - int(output_note.pitch))
            if (int(source_note.pitch) - int(output_note.pitch)) % 12 != 0:
                continue
            if pitch_delta not in (0, 12, 24):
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
            pair = (
                onset_delta + (1.0 - overlap_ratio) * 0.04
                + pitch_delta * 0.001,
                vocal_index,
                midi_index,
                pitch_delta,
            )
            register_aware_pairs.append(pair)
            if pitch_delta in (0, 12):
                strict_pairs.append(pair)

    def assign_one_to_one(pairs):
        matched_vocal = set()
        matched_midi = set()
        pitch_shifts = {}
        for _score, vocal_index, midi_index, pitch_delta in sorted(pairs):
            if vocal_index in matched_vocal or midi_index in matched_midi:
                continue
            matched_vocal.add(vocal_index)
            matched_midi.add(midi_index)
            pitch_shifts[pitch_delta] = pitch_shifts.get(pitch_delta, 0) + 1
        return matched_vocal, matched_midi, pitch_shifts

    used_vocal, _used_midi, _strict_pitch_shifts = assign_one_to_one(strict_pairs)
    register_aware_vocal, _register_aware_midi, register_pitch_shifts = (
        assign_one_to_one(register_aware_pairs)
    )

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
    register_aware_covered_phrases = 0
    register_aware_uncovered_phrases = []
    for phrase in phrases:
        retained = [
            event_index for event_index in phrase["event_indices"]
            if event_index in used_vocal
        ]
        register_aware_retained = [
            event_index for event_index in phrase["event_indices"]
            if event_index in register_aware_vocal
        ]
        phrase_record = {
            "phrase_index": phrase["index"],
            "start_seconds": round(phrase["start"], 3),
            "end_seconds": round(phrase["end"], 3),
            "vocal_evidence_events": len(phrase["event_indices"]),
        }
        if retained:
            covered_phrases += 1
        else:
            uncovered_phrases.append(phrase_record)
        if register_aware_retained:
            register_aware_covered_phrases += 1
        else:
            register_aware_uncovered_phrases.append(phrase_record)

    matched = len(used_vocal)
    return {
        "status": "measured",
        "method": "vocal_lead_evidence_to_exported_melody_one_to_one",
        "interpretation": (
            "Strict retention allows same-pitch or one-octave matches and is "
            "not ground-truth vocal accuracy. Supplementary pitch-class "
            "alignment allows up to two octaves for register-fitted piano "
            "voicing; it does not prove exact register or pitch. No notes "
            "are generated."
        ),
        "vocal_evidence_events": len(vocal),
        "matched_events": matched,
        "unmatched_events": len(vocal) - matched,
        "retention_ratio": round(matched / len(vocal), 4),
        "pitch_class_aligned_events_within_two_octaves": len(register_aware_vocal),
        "pitch_class_alignment_ratio_within_two_octaves": round(
            len(register_aware_vocal) / len(vocal), 4
        ),
        "same_register_matches": register_pitch_shifts.get(0, 0),
        "one_octave_register_shift_matches": register_pitch_shifts.get(12, 0),
        "two_octave_register_shift_matches": register_pitch_shifts.get(24, 0),
        "phrase_gap_seconds": phrase_gap_seconds,
        "onset_tolerance_seconds": onset_tolerance_seconds,
        "phrase_count": len(phrases),
        "phrases_with_retained_evidence": covered_phrases,
        "phrases_without_retained_evidence": uncovered_phrases,
        "phrases_with_pitch_class_alignment_within_two_octaves": (
            register_aware_covered_phrases
        ),
        "phrases_without_pitch_class_alignment_within_two_octaves": (
            register_aware_uncovered_phrases
        ),
    }
