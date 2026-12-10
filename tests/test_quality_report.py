import json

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
            60, 0.0, 3.0, confidence=0.9, velocity=85, salience=0.9,
            role="melody",
            provenance=(
                EvidenceContribution("yourmt3", 60, 0.0, 3.0, 0.9, 0.9, 85),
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


def test_quality_summary_handles_empty_midi():
    midi = pretty_midi.PrettyMIDI()
    assert summarize_midi_quality(midi)["note_count"] == 0
    assert summarize_midi_quality(midi)["peak_polyphony"] == 0
