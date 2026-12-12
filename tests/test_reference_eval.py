import pretty_midi
import pytest

from gcl_transcriber.reference_eval import evaluate_midi_notes


def _write_midi(path, events):
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.extend(
        pretty_midi.Note(
            velocity=velocity,
            pitch=pitch,
            start=start,
            end=end,
        )
        for pitch, start, end, velocity in events
    )
    midi.instruments.append(track)
    midi.write(str(path))


def test_reference_evaluation_matches_pitch_and_onset_after_offset(tmp_path):
    reference_path = tmp_path / "reference.mid"
    predicted_path = tmp_path / "predicted.mid"
    _write_midi(
        reference_path,
        [(60, 0.5, 1.0, 80), (67, 1.5, 2.0, 70)],
    )
    _write_midi(
        predicted_path,
        [(60, 5.54, 1 + 5.04, 90), (64, 6.5, 7.0, 75)],
    )

    result = evaluate_midi_notes(
        predicted_path,
        reference_path,
        reference_offset_seconds=5.0,
        onset_tolerance_seconds=0.1,
    )

    assert result.reference_notes == 2
    assert result.predicted_notes == 2
    assert result.matched_notes == 1
    assert result.false_positives == 1
    assert result.false_negatives == 1
    assert result.precision == pytest.approx(0.5)
    assert result.recall == pytest.approx(0.5)
    assert result.f1 == pytest.approx(0.5)
    # MIDI tick quantization introduces a small, format-dependent timing delta.
    assert result.onset_mae_seconds == pytest.approx(0.041, abs=0.002)
    assert result.offset_mae_seconds == pytest.approx(0.041, abs=0.002)
    assert result.velocity_mae == pytest.approx(10.0)


def test_reference_evaluation_rejects_invalid_alignment(tmp_path):
    reference_path = tmp_path / "reference.mid"
    predicted_path = tmp_path / "predicted.mid"
    _write_midi(reference_path, [(60, 0.0, 0.5, 80)])
    _write_midi(predicted_path, [(60, 0.0, 0.5, 80)])

    with pytest.raises(ValueError, match="time_scale"):
        evaluate_midi_notes(
            predicted_path,
            reference_path,
            reference_time_scale=0.0,
        )



def test_reference_evaluation_reports_density_polyphony_and_contour(tmp_path):
    reference_path = tmp_path / "reference.mid"
    predicted_path = tmp_path / "predicted.mid"
    events = [(60, 0.0, 3.0, 85), (64, 0.5, 2.0, 75)]
    _write_midi(reference_path, events)
    _write_midi(predicted_path, events)

    result = evaluate_midi_notes(
        predicted_path,
        reference_path,
        reference_offset_seconds=0.0,
        reference_time_scale=1.0,
    )

    assert result.f1 == pytest.approx(1.0)
    assert result.peak_polyphony == 2
    assert result.long_note_ratio_over_2_seconds == pytest.approx(0.5)
    assert result.median_note_duration_seconds == pytest.approx(2.25)
    assert result.predicted_notes_per_second == pytest.approx(2 / 3)
    assert result.melody_contour_similarity == pytest.approx(1.0)
