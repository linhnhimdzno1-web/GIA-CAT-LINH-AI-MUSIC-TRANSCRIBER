import pretty_midi
import pytest

from gcl_transcriber.diagnostics import summarize_midi_structure


def _note(pitch, start, end, velocity=80):
    return pretty_midi.Note(
        pitch=pitch, start=start, end=end, velocity=velocity
    )


def test_midi_diagnostics_report_register_timing_velocity_and_polyphony():
    midi = pretty_midi.PrettyMIDI()
    right = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    right.notes.extend([
        _note(60, 0.00, 0.05, 120),
        _note(64, 0.02, 0.20, 120),
        _note(60, 0.16, 0.30, 120),
    ])
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.append(_note(61, 0.5, 1.0, 70))
    midi.instruments.extend([right, left])

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert summary["midi_tracks"] == 2
    right_summary = summary["track_summaries"][0]
    assert right_summary["note_count"] == 3
    assert right_summary["pitch_min"] == 60
    assert right_summary["pitch_max"] == 64
    assert right_summary["peak_polyphony"] == 2
    assert right_summary["same_pitch_retriggers_within_120ms"] == 1
    assert right_summary["velocity"]["median"] == 120
    left_summary = summary["track_summaries"][1]
    assert left_summary["notes_above_middle_c"] == 1
    assert left_summary["notes_above_middle_c_ratio"] == 1.0
    assert any("tay trái" in warning for warning in warnings)


def test_midi_diagnostics_allow_occasional_left_hand_middle_c_crossing():
    midi = pretty_midi.PrettyMIDI()
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.extend([
        _note(43, 0.0, 0.3),
        _note(48, 0.5, 0.8),
        _note(61, 1.0, 1.2),
        _note(52, 1.5, 1.8),
    ])
    midi.instruments.append(left)

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    left_summary = summary["track_summaries"][0]
    assert left_summary["notes_above_middle_c"] == 1
    assert left_summary["notes_above_middle_c_ratio"] == 0.25
    assert not any("tay trái" in warning for warning in warnings)


def test_midi_diagnostics_warn_when_left_hand_crosses_middle_c_frequently():
    midi = pretty_midi.PrettyMIDI()
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.extend([
        _note(61, 0.0, 0.3),
        _note(64, 0.5, 0.8),
        _note(55, 1.0, 1.3),
        _note(62, 1.5, 1.8),
    ])
    midi.instruments.append(left)

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert summary["track_summaries"][0]["notes_above_middle_c_ratio"] == 0.75
    assert any("3/4" in warning and "tay trái" in warning for warning in warnings)


def test_midi_diagnostics_do_not_warn_for_sparse_balanced_notes():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    track.notes.extend([
        _note(64, 0.0, 0.3, 72),
        _note(67, 0.5, 0.9, 76),
    ])
    midi.instruments.append(track)

    summary, warnings = summarize_midi_structure(midi, audio_duration=4.0)

    assert summary["track_summaries"][0]["peak_polyphony"] == 1
    assert warnings == []


def test_midi_diagnostics_reject_empty_midi_and_invalid_duration():
    midi = pretty_midi.PrettyMIDI()
    with pytest.raises(ValueError, match="no note events"):
        summarize_midi_structure(midi, audio_duration=10.0)
    with pytest.raises(ValueError, match="positive"):
        summarize_midi_structure(midi, audio_duration=0.0)


def test_midi_diagnostics_allow_isolated_gsharp4_left_hand_chord_tone():
    midi = pretty_midi.PrettyMIDI()
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.extend([
        _note(43, 0.0, 0.3),
        _note(48, 0.5, 0.8),
        _note(68, 1.0, 1.2),
        _note(52, 1.5, 1.8),
    ])
    midi.instruments.append(left)

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert summary["track_summaries"][0]["pitch_max"] == 68
    assert summary["track_summaries"][0]["notes_above_middle_c_ratio"] == 0.25
    assert not any("tay trái" in warning for warning in warnings)


def test_midi_diagnostics_warn_for_extreme_left_hand_register_excursion():
    midi = pretty_midi.PrettyMIDI()
    left = pretty_midi.Instrument(
        program=0, name="Piano - Left Hand / Accompaniment"
    )
    left.notes.extend([
        _note(43, 0.0, 0.3),
        _note(48, 0.5, 0.8),
        _note(80, 1.0, 1.2),
        _note(52, 1.5, 1.8),
    ])
    midi.instruments.append(left)

    summary, warnings = summarize_midi_structure(midi, audio_duration=2.0)

    assert summary["track_summaries"][0]["pitch_max"] == 80
    assert any("tay trái" in warning for warning in warnings)


def test_diagnostics_separate_rapid_onsets_from_gate_overlap():
    midi = pretty_midi.PrettyMIDI()
    right = pretty_midi.Instrument(
        program=0, name="Piano - Right Hand / Melody"
    )
    right.notes.extend([
        _note(73, 0.00, 0.12),
        _note(73, 0.08, 0.18),
        _note(73, 0.30, 0.42),
        _note(76, 0.50, 0.62),
    ])
    midi.instruments.append(right)

    summary, warnings = summarize_midi_structure(midi, audio_duration=1.0)
    track = summary["track_summaries"][0]

    # The first two attacks are 80 ms apart and overlap by 40 ms.
    # The third same-pitch event is outside the 120 ms onset window.
    assert track["same_pitch_onset_pairs_within_120ms"] == 1
    assert track["same_pitch_overlapping_pairs_over_10ms"] == 1
    assert any("cặp nốt cùng cao độ chồng nhau" in warning for warning in warnings)


def test_diagnostics_do_not_flag_clean_same_pitch_retriggers():
    midi = pretty_midi.PrettyMIDI()
    right = pretty_midi.Instrument(
        program=0, name="Piano - Right Hand / Melody"
    )
    right.notes.extend([
        _note(73, 0.00, 0.06),
        _note(73, 0.08, 0.15),
        _note(73, 0.30, 0.42),
    ])
    midi.instruments.append(right)

    summary, warnings = summarize_midi_structure(midi, audio_duration=1.0)
    track = summary["track_summaries"][0]

    assert track["same_pitch_onset_pairs_within_120ms"] == 1
    assert track["same_pitch_overlapping_pairs_over_10ms"] == 0
    assert not any("cặp nốt cùng cao độ chồng nhau" in warning for warning in warnings)


def test_diagnostics_count_nested_same_pitch_gate_overlaps():
    midi = pretty_midi.PrettyMIDI()
    right = pretty_midi.Instrument(
        program=0, name="Piano - Right Hand / Melody"
    )
    # The long first note overlaps both later notes. The two short notes do
    # not overlap one another, so an adjacent-pair-only scan would miss one.
    right.notes.extend([
        _note(73, 0.00, 1.00),
        _note(73, 0.20, 0.30),
        _note(73, 0.40, 0.50),
    ])
    midi.instruments.append(right)

    summary, warnings = summarize_midi_structure(midi, audio_duration=1.2)
    track = summary["track_summaries"][0]

    assert track["same_pitch_overlapping_pairs_over_10ms"] == 2
    assert any("2 cặp nốt cùng cao độ chồng nhau" in warning for warning in warnings)
