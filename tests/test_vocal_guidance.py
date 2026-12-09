from types import SimpleNamespace

from gcl_transcriber.pianist import NoteEvidence
from gcl_transcriber.vocal_guidance import analyze_vocal_guidance


def _note(pitch, start, confidence=0.95, salience=0.9, end=None):
    return NoteEvidence(
        pitch=pitch,
        start=start,
        end=end if end is not None else start + 0.22,
        confidence=confidence,
        velocity=72,
        salience=salience,
    )


def test_vocal_guidance_suggests_supported_correction_for_weak_note():
    notes = [
        _note(60, 0.0),
        _note(66, 0.5, confidence=0.48, salience=0.35),
        _note(67, 1.0),
    ]
    chord = SimpleNamespace(
        start=0.0, end=1.5, root=0, quality="major",
        confidence=0.92, margin=0.12,
    )
    report = analyze_vocal_guidance(
        notes, key="C major", key_confidence=0.9, key_margin=0.12,
        chord_segments=[chord],
    )
    assert report.anchor_count == 2
    assert report.inspected_candidates == 1
    assert len(report.suggestions) == 1
    suggestion = report.suggestions[0]
    assert suggestion.source_pitch == 66
    assert suggestion.suggested_pitch == 64
    assert suggestion.score >= 0.74
    assert suggestion.margin >= 0.12
    assert suggestion.improvement >= 0.12
    assert any("hợp âm" in reason for reason in suggestion.reasons)


def test_vocal_guidance_never_fills_a_silent_breath_gap():
    report = analyze_vocal_guidance([_note(60, 0.0), _note(67, 3.0)])
    assert not report.suggestions
    assert not report.inspected_candidates
    assert any("khoảng nghỉ" in warning for warning in report.warnings)


def test_vocal_guidance_refuses_candidates_without_reliable_anchors():
    notes = [
        _note(65, 0.5, confidence=0.4, salience=0.3),
        _note(66, 0.9, confidence=0.42, salience=0.31),
    ]
    report = analyze_vocal_guidance(notes)
    assert not report.suggestions
    assert report.anchor_count == 0
    assert report.tessitura_low is None
    assert report.warnings


def test_vocal_guidance_does_not_force_note_with_uncertain_key_and_no_chord():
    notes = [
        _note(59, 0.0),
        _note(61, 0.5, confidence=0.46, salience=0.35),
        _note(63, 1.0),
    ]
    report = analyze_vocal_guidance(
        notes, key="C major", key_confidence=0.55, key_margin=0.01,
        chord_segments=[],
    )
    assert not report.suggestions


def test_vocal_guidance_validates_ranges_and_thresholds():
    notes = [_note(60, 0.0), _note(67, 1.0)]
    import pytest

    with pytest.raises(ValueError):
        analyze_vocal_guidance(notes, voice_low=90, voice_high=40)
    with pytest.raises(ValueError):
        analyze_vocal_guidance(notes, candidate_min_confidence=0.8)
    with pytest.raises(ValueError):
        analyze_vocal_guidance(notes, minimum_score=1.2)


def test_vocal_guidance_preserves_in_key_non_chord_passing_note():
    notes = [
        _note(64, 0.0),
        _note(65, 0.5, confidence=0.48, salience=0.35),
        _note(67, 1.0),
    ]
    chord = SimpleNamespace(
        start=0.0, end=1.5, root=0, quality="major",
        confidence=0.92, margin=0.12,
    )
    report = analyze_vocal_guidance(
        notes, key="C major", key_confidence=0.9, key_margin=0.12,
        chord_segments=[chord],
    )
    assert not report.suggestions
    assert report.unresolved_candidates == 1
    assert report.preserved_passing_tones == 1
    assert report.preserved_chord_tones == 0


def test_vocal_guidance_preserves_chromatic_stepwise_passing_tone():
    notes = [
        _note(60, 0.0),
        _note(61, 0.5, confidence=0.42, salience=0.3),
        _note(62, 1.0),
    ]
    report = analyze_vocal_guidance(notes)
    assert not report.suggestions
    assert report.unresolved_candidates == 1
    assert report.preserved_passing_tones == 1


def test_vocal_guidance_preserves_neighbor_tone_shape():
    notes = [
        _note(60, 0.0),
        _note(62, 0.5, confidence=0.42, salience=0.3),
        _note(60, 1.0),
    ]
    report = analyze_vocal_guidance(notes)
    assert not report.suggestions
    assert report.unresolved_candidates == 1
    assert report.preserved_passing_tones == 1


def test_vocal_guidance_can_correct_weak_in_key_note_when_phrase_and_chord_agree():
    notes = [
        _note(60, 0.0),
        _note(62, 0.5, confidence=0.48, salience=0.35),
        _note(67, 1.0),
    ]
    chord = SimpleNamespace(
        start=0.0, end=1.5, root=0, quality="major",
        confidence=0.92, margin=0.12,
    )
    report = analyze_vocal_guidance(
        notes, key="C major", key_confidence=0.9, key_margin=0.12,
        chord_segments=[chord],
    )
    assert len(report.suggestions) == 1
    assert report.suggestions[0].source_pitch == 62
    assert report.suggestions[0].suggested_pitch == 64
    assert report.suggestions[0].improvement >= 0.12



def test_vocal_guidance_classifies_preheld_next_chord_tone_as_anticipation():
    notes = [
        _note(60, 0.0),
        _note(65, 0.5, confidence=0.42, salience=0.3, end=1.1),
        _note(67, 1.0),
    ]
    chords = [
        SimpleNamespace(
            start=0.0, end=0.4, root=2, quality="minor",
            confidence=0.9, margin=0.1,
        ),
        SimpleNamespace(
            start=0.8, end=1.4, root=5, quality="major",
            confidence=0.9, margin=0.1,
        ),
    ]
    report = analyze_vocal_guidance(notes, chord_segments=chords)
    assert report.preserved_chord_tones == 0
    assert report.preserved_ornaments == 1
    assert not report.suggestions



def test_vocal_guidance_applies_only_to_matching_weak_output_note():
    from gcl_transcriber.transcription import _apply_vocal_guidance_suggestions
    from gcl_transcriber.vocal_guidance import (
        VocalGuidanceReport,
        VocalNoteSuggestion,
    )

    source_note = _note(66, 0.5, confidence=0.48, salience=0.35, end=0.8)
    suggestion = VocalNoteSuggestion(
        start=0.49, end=0.79, source_pitch=66, suggested_pitch=64,
        source_confidence=0.48, score=0.9, margin=0.15, improvement=0.2,
        velocity=72, reasons=("hỗ trợ bởi câu hát và hòa âm",),
    )
    report = VocalGuidanceReport(
        anchor_count=2, inspected_candidates=1, unresolved_candidates=0,
        tessitura_low=58, tessitura_high=74, suggestions=(suggestion,), warnings=(),
    )

    updated_notes, updated_report = _apply_vocal_guidance_suggestions(
        [source_note], report
    )

    assert len(updated_notes) == 1
    assert updated_notes[0].pitch == 64
    assert updated_notes[0].start == source_note.start
    assert updated_notes[0].end == source_note.end
    assert updated_report.suggestions[0].source_pitch == 66
    assert updated_report.suggestions[0].applied


def test_vocal_guidance_does_not_change_high_confidence_or_nonoverlapping_note():
    from gcl_transcriber.transcription import _apply_vocal_guidance_suggestions
    from gcl_transcriber.vocal_guidance import (
        VocalGuidanceReport,
        VocalNoteSuggestion,
    )

    suggestion = VocalNoteSuggestion(
        start=0.5, end=0.8, source_pitch=66, suggested_pitch=64,
        source_confidence=0.48, score=0.9, margin=0.15, improvement=0.2,
        velocity=72, reasons=(),
    )
    report = VocalGuidanceReport(
        anchor_count=2, inspected_candidates=1, unresolved_candidates=0,
        tessitura_low=58, tessitura_high=74, suggestions=(suggestion,), warnings=(),
    )
    confident_note = _note(66, 0.5, confidence=0.92, salience=0.9, end=0.8)
    unrelated_repeat = _note(66, 0.9, confidence=0.48, salience=0.35, end=1.2)

    updated_notes, updated_report = _apply_vocal_guidance_suggestions(
        [confident_note, unrelated_repeat], report
    )

    assert [note.pitch for note in updated_notes] == [66, 66]
    assert not updated_report.suggestions[0].applied


def test_vocal_guidance_anchors_follow_phrase_not_loudest_upper_note():
    from gcl_transcriber.vocal_guidance import _melodic_events

    notes = [
        _note(72, 0.00, confidence=0.91, salience=0.90, end=0.45),
        _note(86, 0.01, confidence=1.00, salience=1.00, end=0.70),
        _note(74, 0.50, confidence=0.90, salience=0.90),
        _note(76, 1.00, confidence=0.90, salience=0.90),
    ]
    anchors, uncertain = _melodic_events(
        notes,
        voice_low=48,
        voice_high=88,
        onset_tolerance_seconds=0.085,
        anchor_confidence=0.76,
        anchor_salience=0.45,
        candidate_min_confidence=0.20,
        candidate_max_confidence=0.72,
    )

    assert [event.pitch for event in anchors] == [72, 74, 76]
    assert not uncertain


def test_vocal_guidance_preserves_appoggiatura_resolution():
    notes = [_note(60, 0.0), _note(66, 0.5, confidence=0.42, salience=0.3), _note(64, 1.0)]
    chord = SimpleNamespace(start=0.0, end=1.5, root=0, quality="major", confidence=0.92, margin=0.12)
    report = analyze_vocal_guidance(notes, chord_segments=[chord])
    assert not report.suggestions
    assert report.preserved_ornaments == 1


def test_vocal_guidance_preserves_escape_tone_resolution():
    notes = [_note(64, 0.0), _note(66, 0.5, confidence=0.42, salience=0.3), _note(60, 1.0)]
    chord = SimpleNamespace(start=0.0, end=1.5, root=0, quality="major", confidence=0.92, margin=0.12)
    report = analyze_vocal_guidance(notes, chord_segments=[chord])
    assert not report.suggestions
    assert report.preserved_ornaments == 1


def test_vocal_guidance_preserves_leading_tone_resolution():
    notes = [_note(67, 0.0), _note(71, 0.5, confidence=0.42, salience=0.3), _note(72, 1.0)]
    chord = SimpleNamespace(start=0.0, end=1.5, root=0, quality="major", confidence=0.92, margin=0.12)
    report = analyze_vocal_guidance(notes, key="C major", key_confidence=0.9, key_margin=0.12, chord_segments=[chord])
    assert not report.suggestions
    assert report.preserved_ornaments == 1


def test_vocal_guidance_preserves_anticipation_into_next_chord():
    notes = [_note(60, 0.0), _note(62, 0.55, confidence=0.42, salience=0.3, end=0.9), _note(71, 1.0)]
    chords = [
        SimpleNamespace(start=0.0, end=0.7, root=0, quality="major", confidence=0.92, margin=0.12),
        SimpleNamespace(start=0.7, end=1.5, root=7, quality="major", confidence=0.92, margin=0.12),
    ]
    report = analyze_vocal_guidance(notes, chord_segments=chords)
    assert not report.suggestions
    assert report.preserved_ornaments == 1


def test_vocal_guidance_preserves_suspension_across_chord_change():
    notes = [_note(64, 0.0), _note(64, 0.5, confidence=0.42, salience=0.3, end=0.9), _note(65, 1.0)]
    chords = [
        SimpleNamespace(start=0.0, end=0.7, root=0, quality="major", confidence=0.92, margin=0.12),
        SimpleNamespace(start=0.7, end=1.5, root=5, quality="major", confidence=0.92, margin=0.12),
    ]
    report = analyze_vocal_guidance(notes, chord_segments=chords)
    assert not report.suggestions
    assert report.preserved_ornaments == 1
