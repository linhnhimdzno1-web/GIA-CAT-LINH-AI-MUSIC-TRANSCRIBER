from types import SimpleNamespace

from gcl_transcriber.phrase_analysis import analyze_phrases


def _note(pitch, start, end=None):
    return SimpleNamespace(
        pitch=pitch,
        start=float(start),
        end=float(end if end is not None else start + 0.18),
        confidence=0.9,
        salience=0.8,
    )


def test_phrase_analysis_splits_on_large_musical_gap():
    notes = [
        _note(60, 0.0), _note(62, 0.25), _note(64, 0.5), _note(65, 0.75),
        _note(67, 2.0), _note(69, 2.25), _note(71, 2.5), _note(72, 2.75),
    ]
    report = analyze_phrases(notes)
    assert len(report.phrases) == 2
    assert report.phrases[0].pitches == (60, 62, 64, 65)
    assert report.phrases[1].pitches == (67, 69, 71, 72)


def test_phrase_analysis_finds_transposed_repeated_motif():
    notes = [
        _note(60, 0.0), _note(62, 0.25), _note(64, 0.5), _note(65, 0.75),
        _note(67, 1.0), _note(69, 1.25), _note(71, 1.5), _note(72, 1.75),
    ]
    report = analyze_phrases(notes, minimum_gap_seconds=2.0)
    assert report.motifs
    assert report.motifs[0].intervals == (2, 2, 1)
    assert len(report.motifs[0].occurrences) >= 2


def test_phrase_analysis_collapses_simultaneous_chord_notes_to_upper_voice():
    notes = [_note(48, 0.0), _note(60, 0.02), _note(64, 0.03), _note(62, 0.3)]
    report = analyze_phrases(notes)
    assert report.phrases[0].pitches[:2] == (64, 62)


def test_phrase_analysis_handles_empty_and_invalid_options():
    assert analyze_phrases([]).phrases == ()
    import pytest
    with pytest.raises(ValueError):
        analyze_phrases([], minimum_gap_seconds=0)
    with pytest.raises(ValueError):
        analyze_phrases([], motif_window_notes=2)
