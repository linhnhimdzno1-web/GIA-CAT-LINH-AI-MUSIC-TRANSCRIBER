from gcl_transcriber.pianist import NoteEvidence
from gcl_transcriber.voice_leading import analyze_voice_leading


def _chord(pitches, start):
    return [
        NoteEvidence(pitch, start, start + 0.7, confidence=0.95, salience=0.9)
        for pitch in pitches
    ]


def test_voice_leading_recognizes_smooth_stepwise_chord_motion():
    notes = (
        _chord((48, 55, 60, 64), 0.0)
        + _chord((50, 57, 62, 65), 1.0)
        + _chord((52, 59, 64, 67), 2.0)
    )
    report = analyze_voice_leading(notes)
    assert len(report.voicing_events) == 3
    assert len(report.transitions) == 2
    assert report.max_voice_leap == 2
    assert report.mean_voice_motion == 1.875
    assert not any(issue.code == "large_voice_leap" for issue in report.issues)


def test_voice_leading_flags_wide_voicing_and_bass_cluster():
    notes = _chord((36, 38, 40, 60, 72), 0.0)
    report = analyze_voice_leading(notes)
    codes = {issue.code for issue in report.issues}
    assert "wide_voicing" in codes
    assert "muddy_bass_cluster" in codes
    assert "dense_cluster" not in codes


def test_voice_leading_reports_parallel_fifths_as_style_dependent():
    notes = _chord((48, 55), 0.0) + _chord((50, 57), 1.0)
    report = analyze_voice_leading(notes)
    issue = next(
        issue for issue in report.issues
        if issue.code == "parallel_perfect_interval"
    )
    assert issue.severity == "info"
    assert "không mặc nhiên" in issue.message


def test_voice_leading_does_not_invent_chords_from_single_notes():
    notes = [
        NoteEvidence(60, 0.0, 0.3),
        NoteEvidence(64, 0.5, 0.8),
        NoteEvidence(67, 1.0, 1.3),
    ]
    report = analyze_voice_leading(notes)
    assert not report.voicing_events
    assert not report.transitions
    assert report.warnings


def test_voice_leading_filters_low_confidence_and_validates_options():
    notes = _chord((48, 55, 60), 0.0)
    notes.extend([
        NoteEvidence(50, 1.0, 1.5, confidence=0.1),
        NoteEvidence(57, 1.0, 1.5, confidence=0.1),
    ])
    report = analyze_voice_leading(notes)
    assert len(report.voicing_events) == 1

    import pytest

    with pytest.raises(ValueError):
        analyze_voice_leading([], onset_tolerance_seconds=-0.1)
    with pytest.raises(ValueError):
        analyze_voice_leading([], transition_gap_seconds=0)
    with pytest.raises(ValueError):
        analyze_voice_leading([], minimum_confidence=1.1)
