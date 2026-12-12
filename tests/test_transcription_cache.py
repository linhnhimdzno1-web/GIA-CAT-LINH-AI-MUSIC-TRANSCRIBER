from gcl_transcriber.pianist import EvidenceContribution, NoteEvidence
from gcl_transcriber.transcription_cache import (
    load_model_output,
    save_model_output,
)


def test_model_cache_round_trip_preserves_notes_roles_provenance_and_pedals(
    tmp_path, monkeypatch
):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source recording")
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(tmp_path / "cache"))
    notes = [
        NoteEvidence(
            72,
            1.25,
            1.60,
            confidence=0.86,
            velocity=91,
            salience=0.9,
            role="melody",
            provenance=(
                EvidenceContribution(
                    "yourmt3", 72, 1.24, 1.62, 0.68, 0.96, 90
                ),
            ),
        )
    ]
    pedals = [{"start": 1.0, "end": 2.0}]

    path = save_model_output(
        source, "yourmt3", notes, pedals, "yourmt3_cuda"
    )
    restored = load_model_output(source, "yourmt3")

    assert path.is_file()
    assert restored is not None
    restored_notes, restored_pedals, backend = restored
    assert restored_notes == notes
    assert restored_notes[0].role == "melody"
    assert restored_notes[0].provenance[0].source == "yourmt3"
    assert restored_pedals == pedals
    assert backend == "yourmt3_cuda"


def test_model_cache_is_invalidated_when_source_audio_changes(tmp_path, monkeypatch):
    source = tmp_path / "song.wav"
    source.write_bytes(b"original")
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(tmp_path / "cache"))
    save_model_output(
        source,
        "basic_pitch",
        [NoteEvidence(60, 0.1, 0.3)],
        [],
        "basic_pitch",
    )

    source.write_bytes(b"changed recording")

    assert load_model_output(source, "basic_pitch") is None


def test_corrupt_model_cache_is_ignored(tmp_path, monkeypatch):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source recording")
    root = tmp_path / "cache"
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(root))
    path = save_model_output(
        source,
        "transkun",
        [NoteEvidence(48, 0.1, 0.6)],
        [],
        "transkun_v2_cpu",
    )
    path.write_text("{broken json", encoding="utf-8")

    assert load_model_output(source, "transkun") is None


def test_empty_or_invalid_model_output_is_never_cached(tmp_path, monkeypatch):
    import pytest

    source = tmp_path / "song.wav"
    source.write_bytes(b"source recording")
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(tmp_path / "cache"))

    with pytest.raises(ValueError, match="non-empty"):
        save_model_output(source, "yourmt3", [], [], "yourmt3")
    with pytest.raises(ValueError, match="invalid"):
        save_model_output(
            source, "yourmt3", [NoteEvidence(60, 0.2, 0.1)], [], "yourmt3"
        )


def test_non_object_json_cache_is_ignored(tmp_path, monkeypatch):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source recording")
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(tmp_path / "cache"))
    path = save_model_output(
        source,
        "basic_pitch",
        [NoteEvidence(60, 0.1, 0.3)],
        [],
        "basic_pitch",
    )
    path.write_text("[]", encoding="utf-8")

    assert load_model_output(source, "basic_pitch") is None
