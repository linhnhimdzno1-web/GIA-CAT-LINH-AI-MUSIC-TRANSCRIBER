from types import SimpleNamespace

from gcl_transcriber.missing_note_intelligence import (
    AcousticOnset,
    AcousticPitch,
    rank_missing_note_hypotheses,
)
from gcl_transcriber.pianist import NoteEvidence


def _note(pitch, start, end=None, confidence=0.92, salience=0.9):
    return NoteEvidence(
        pitch=pitch,
        start=start,
        end=end if end is not None else start + 0.22,
        confidence=confidence,
        velocity=82,
        salience=salience,
    )


def test_missing_note_requires_acoustic_onset_and_phrase_tonal_support():
    notes = [_note(60, 0.0), _note(64, 1.0)]
    onset = AcousticOnset(
        time=0.5,
        strength=0.95,
        pitches=(AcousticPitch(62, 0.91, 0.88),),
    )
    report = rank_missing_note_hypotheses(
        notes, [onset], key="C major", key_confidence=0.9
    )
    assert len(report.hypotheses) == 1
    assert report.hypotheses[0].pitch == 62
    assert report.hypotheses[0].applied is False


def test_missing_note_never_fills_unsupported_silence():
    notes = [_note(60, 0.0), _note(64, 1.0)]
    weak_onset = AcousticOnset(
        time=0.5, strength=0.2,
        pitches=(AcousticPitch(62, 0.95, 0.9),),
    )
    no_tonal_support = AcousticOnset(
        time=0.5, strength=0.95,
        pitches=(AcousticPitch(61, 0.95, 0.9),),
    )
    report = rank_missing_note_hypotheses(
        notes, [weak_onset, no_tonal_support],
        key="C major", key_confidence=0.9,
    )
    assert not report.hypotheses


def test_missing_note_rejects_pitch_already_present():
    notes = [_note(60, 0.0), _note(62, 0.5), _note(64, 1.0)]
    onset = AcousticOnset(
        time=0.5, strength=0.95,
        pitches=(AcousticPitch(62, 0.98, 0.95),),
    )
    report = rank_missing_note_hypotheses(
        notes, [onset], key="C major", key_confidence=0.9
    )
    assert not report.hypotheses


def test_missing_note_rejects_octave_harmonic_of_existing_note():
    notes = [_note(50, 0.0, end=0.8), _note(60, 1.0)]
    onset = AcousticOnset(
        time=0.4, strength=0.95,
        pitches=(AcousticPitch(62, 0.95, 0.9),),
    )
    # Pitch 62 is not an octave harmonic of 50; it is intentionally
    # unsupported by the selected contour, so no hypothesis is expected.
    report = rank_missing_note_hypotheses(
        notes, [onset], key="C major", key_confidence=0.9
    )
    assert not report.hypotheses


def test_missing_note_requires_two_melodic_anchors():
    notes = [_note(60, 0.0)]
    onset = AcousticOnset(
        time=0.5, strength=0.95,
        pitches=(AcousticPitch(60, 0.95, 0.9),),
    )
    report = rank_missing_note_hypotheses(
        notes, [onset], key="C major", key_confidence=0.9
    )
    assert not report.hypotheses
    assert "hai nốt" in report.warnings[0]


def test_missing_note_can_use_confident_chord_when_global_key_is_uncertain():
    notes = [_note(60, 0.0), _note(64, 1.0)]
    chord = SimpleNamespace(
        start=0.3, end=0.8, root=0, quality="major",
        confidence=0.92, margin=0.12,
    )
    onset = AcousticOnset(
        time=0.5, strength=0.95,
        pitches=(AcousticPitch(67, 0.94, 0.91),),
    )
    report = rank_missing_note_hypotheses(
        notes, [onset], chord_segments=[chord]
    )
    assert len(report.hypotheses) == 1
    assert report.hypotheses[0].pitch == 67
