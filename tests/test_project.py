import json
import zipfile

import pytest

from gcl_transcriber.project import open_project, save_project


def test_project_round_trip_embeds_audio_midi_and_settings(tmp_path):
    audio = tmp_path / "song.mp3"
    midi = tmp_path / "song.mid"
    audio.write_bytes(b"audio-data")
    midi.write_bytes(b"midi-data")
    project = save_project(
        tmp_path / "session.gclproj",
        audio_path=audio,
        midi_path=midi,
        settings={"backend": "auto", "level": "performance", "chords": True},
    )

    session = open_project(project)

    assert session.audio_path.read_bytes() == b"audio-data"
    assert session.midi_path is not None
    assert session.midi_path.read_bytes() == b"midi-data"
    assert session.settings == {"backend": "auto", "level": "performance", "chords": True}


def test_project_without_midi_is_valid(tmp_path):
    audio = tmp_path / "source.wav"
    audio.write_bytes(b"wav")
    project = save_project(tmp_path / "audio-only", audio_path=audio)

    session = open_project(project)

    assert session.project_path.suffix == ".gclproj"
    assert session.audio_path.read_bytes() == b"wav"
    assert session.midi_path is None


def test_rejects_wrong_project_format(tmp_path):
    path = tmp_path / "wrong.gclproj"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps({"format": "other", "format_version": 1}))
    with pytest.raises(ValueError, match="not a GIA CAT LINH"):
        open_project(path)


def test_rejects_unsupported_version(tmp_path):
    path = tmp_path / "future.gclproj"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps({
            "format": "gia-cat-linh-project", "format_version": 99,
            "audio_entry": "audio/source.wav", "midi_entry": None,
        }))
    with pytest.raises(ValueError, match="Unsupported project version"):
        open_project(path)


def test_rejects_manifest_path_traversal(tmp_path):
    path = tmp_path / "unsafe.gclproj"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps({
            "format": "gia-cat-linh-project", "format_version": 1,
            "audio_entry": "../outside.wav", "midi_entry": None,
        }))
    with pytest.raises(ValueError, match="Invalid audio entry"):
        open_project(path)


def test_missing_audio_source_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError, match="Audio source"):
        save_project(tmp_path / "missing.gclproj", audio_path=tmp_path / "none.wav")
