import json

import numpy as np
import pretty_midi

from gcl_transcriber.pianist import (
    EvidenceContribution,
    NoteEvidence,
    ReductionReport,
)
from gcl_transcriber.quality_report import (
    summarize_midi_quality,
    write_quality_sidecar,
)


def test_quality_report_writes_note_level_provenance(tmp_path):
    source = tmp_path / "source.wav"
    source.write_bytes(b"test audio bytes")
    output = tmp_path / "song.mid"

    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.extend([
        pretty_midi.Note(85, 60, 0.0, 3.0),
        pretty_midi.Note(75, 64, 0.5, 2.0),
    ])
    midi = pretty_midi.PrettyMIDI()
    midi.instruments.append(track)
    midi.write(str(output))

    evidence = [
        NoteEvidence(
            np.int64(60), 0.0, 3.0, confidence=0.9, velocity=np.int64(85), salience=0.9,
            role="melody",
            provenance=(
                EvidenceContribution("yourmt3", np.int64(60), 0.0, 3.0, 0.9, 0.9, np.int64(85)),
                EvidenceContribution("transkun", 60, 0.02, 2.9, 0.88, 0.87, 83),
            ),
        )
    ]
    sidecar = write_quality_sidecar(
        output,
        source,
        midi,
        backend="ensemble_yourmt3_basic_pitch_transkun",
        tempo_bpm=100.0,
        raw_evidence=evidence,
        selected_evidence=evidence,
        reduction=ReductionReport(1, 1, 0, 0),
        warnings=("test warning",),
    )

    payload = json.loads(sidecar.read_text(encoding="utf-8"))
    assert sidecar.name == "song.analysis.json"
    assert payload["output_midi"]["sha256"]
    assert "basic-pitch" in payload["transcription"]["package_versions"]
    assert len(payload["note_evidence_ledger"]["exported_midi_events"]) == 2
    assert payload["piano_role_counts"]["melody"] == 1
    assert payload["midi_quality"]["peak_polyphony"] == 2
    assert payload["midi_quality"]["long_note_count_over_2_seconds"] == 1
    ledger = payload["note_evidence_ledger"]["fused_model_events"][0]
    assert set(ledger["sources"]) == {"yourmt3", "transkun"}
    assert len(ledger["evidence"]) == 2
    assert payload["note_evidence_ledger"]["vocal_evidence_retention"]["status"] == "unavailable"


def test_quality_summary_handles_empty_midi():
    midi = pretty_midi.PrettyMIDI()
    assert summarize_midi_quality(midi)["note_count"] == 0
    assert summarize_midi_quality(midi)["peak_polyphony"] == 0


def test_quality_summary_measures_polyphony_velocity_and_pedal():
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.extend([
        pretty_midi.Note(80, 60, 0.0, 3.0),
        pretty_midi.Note(60, 64, 0.5, 2.0),
    ])
    track.control_changes.extend([
        pretty_midi.ControlChange(number=64, value=100, time=0.1),
        pretty_midi.ControlChange(number=64, value=0, time=1.1),
    ])
    midi = pretty_midi.PrettyMIDI()
    midi.instruments.append(track)

    summary = summarize_midi_quality(midi)

    assert summary["time_weighted_average_polyphony"] == 1.5
    assert summary["velocity_min"] == 60
    assert summary["velocity_max"] == 80
    assert summary["pedal"]["pedal_down_events"] == 1
    assert summary["pedal"]["median_pedal_duration_seconds"] == 1.0
    assert summary["pedal"]["ends_released"] is True
    assert summary["track_metrics"][0]["peak_polyphony"] == 2


def test_quality_summary_flags_unreleased_pedal():
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.control_changes.append(
        pretty_midi.ControlChange(number=64, value=100, time=0.0)
    )
    midi = pretty_midi.PrettyMIDI()
    midi.instruments.append(track)

    assert summarize_midi_quality(midi)["pedal"]["ends_released"] is False


def test_quality_summary_preserves_same_timestamp_pedal_event_order():
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.control_changes.extend([
        pretty_midi.ControlChange(number=64, value=100, time=1.0),
        pretty_midi.ControlChange(number=64, value=0, time=1.0),
    ])
    midi = pretty_midi.PrettyMIDI()
    midi.instruments.append(track)

    pedal = summarize_midi_quality(midi)["pedal"]
    assert pedal["pedal_down_events"] == 1
    assert pedal["completed_pedal_durations_seconds"] == 1
    assert pedal["median_pedal_duration_seconds"] == 0.0
    assert pedal["ends_released"] is True
