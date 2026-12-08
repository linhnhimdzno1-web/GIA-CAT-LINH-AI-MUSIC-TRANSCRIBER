import pretty_midi
import pytest

from gcl_transcriber.midi import build_midi, save_midi_verified


def test_build_midi_preserves_notes():
    midi = build_midi([(60, 0.0, 0.5, 90), (64, 0.5, 1.0, 80)])
    assert [n.pitch for n in midi.instruments[0].notes] == [60, 64]


def test_rejects_invalid_interval():
    with pytest.raises(ValueError):
        build_midi([(60, 1.0, 1.0, 90)])


def test_export_round_trip(tmp_path):
    target = save_midi_verified(build_midi([(60, 0.0, 0.5, 90)]), tmp_path / "check.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    assert len(reopened.instruments[0].notes) == 1
    assert reopened.instruments[0].notes[0].pitch == 60
