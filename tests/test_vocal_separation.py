import json
import subprocess
from pathlib import Path

import pytest

from gcl_transcriber.vocal_separation import (
    DemucsVocalSeparator,
    VocalSeparationError,
)


def _write_fake_stems(command):
    output = Path(command[command.index("--out") + 1])
    source = Path(command[-1])
    track = output / command[command.index("--name") + 1] / source.stem
    track.mkdir(parents=True, exist_ok=True)
    (track / "vocals.wav").write_bytes(b"v" * 2048)
    (track / "no_vocals.wav").write_bytes(b"a" * 2048)


def test_separator_writes_two_stems_and_provenance(monkeypatch, tmp_path):
    source = tmp_path / "song with spaces.wav"
    source.write_bytes(b"original audio bytes")
    calls = []

    def runner(command, **kwargs):
        calls.append((command, kwargs))
        _write_fake_stems(command)

    monkeypatch.setattr(
        "librosa.get_duration",
        lambda path: 60.0,
    )
    result = DemucsVocalSeparator(device="cpu", runner=runner).separate(
        source, tmp_path / "separated"
    )

    assert len(calls) == 1
    assert calls[0][0][-1] == str(source.resolve())
    assert "--two-stems" in calls[0][0]
    assert result.vocals_path.is_file()
    assert result.accompaniment_path.is_file()
    assert source.read_bytes() == b"original audio bytes"
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["device_used"] == "cpu"
    assert manifest["source_name"] == source.name
    assert manifest["source_sha256"]


def test_separator_retries_cuda_oom_on_cpu(monkeypatch, tmp_path):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if len(calls) == 1:
            raise subprocess.CalledProcessError(
                1, command, stderr="CUDA out of memory"
            )
        _write_fake_stems(command)

    monkeypatch.setattr("librosa.get_duration", lambda path: 30.0)
    result = DemucsVocalSeparator(device="cuda", runner=runner).separate(
        source, tmp_path / "separated"
    )

    assert len(calls) == 2
    assert calls[0][calls[0].index("--device") + 1] == "cuda"
    assert calls[1][calls[1].index("--device") + 1] == "cpu"
    assert result.retried_on_cpu is True
    assert result.device_used == "cpu"


def test_separator_rejects_misaligned_stems(monkeypatch, tmp_path):
    source = tmp_path / "song.wav"
    source.write_bytes(b"source")
    monkeypatch.setattr("librosa.get_duration", lambda path: 60.0 if "song.wav" in path else 20.0)

    def runner(command, **kwargs):
        _write_fake_stems(command)

    with pytest.raises(VocalSeparationError, match="not aligned"):
        DemucsVocalSeparator(device="cpu", runner=runner).separate(
            source, tmp_path / "separated"
        )


def test_separator_rejects_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        DemucsVocalSeparator().separate(tmp_path / "missing.wav", tmp_path / "out")


def test_separator_validates_configuration():
    with pytest.raises(ValueError, match="segment_seconds"):
        DemucsVocalSeparator(segment_seconds=8)
    with pytest.raises(ValueError, match="device"):
        DemucsVocalSeparator(device="tpu")


def test_frozen_studio_runs_demucs_in_process_without_spawning_gui(
    monkeypatch, tmp_path
):
    import sys
    from types import ModuleType

    source = tmp_path / "song.wav"
    source.write_bytes(b"source audio")
    calls = []

    def demucs_main(options):
        print("Demucs progress output")
        calls.append(list(options))
        output = Path(options[options.index("--out") + 1])
        model = options[options.index("--name") + 1]
        track = output / model / source.stem
        track.mkdir(parents=True, exist_ok=True)
        (track / "vocals.wav").write_bytes(b"v" * 2048)
        (track / "no_vocals.wav").write_bytes(b"a" * 2048)

    package = ModuleType("demucs")
    package.__path__ = []
    separate_module = ModuleType("demucs.separate")
    separate_module.main = demucs_main
    monkeypatch.setitem(sys.modules, "demucs", package)
    monkeypatch.setitem(sys.modules, "demucs.separate", separate_module)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr("librosa.get_duration", lambda path: 30.0)

    def forbidden_runner(*args, **kwargs):
        raise AssertionError("Frozen Studio must not spawn sys.executable.")

    result = DemucsVocalSeparator(
        device="cpu", runner=forbidden_runner
    ).separate(source, tmp_path / "separated")

    assert len(calls) == 1
    assert calls[0][calls[0].index("--device") + 1] == "cpu"
    assert result.vocals_path.is_file()
    assert result.accompaniment_path.is_file()


def test_frozen_studio_retries_in_process_cuda_oom_on_cpu(monkeypatch, tmp_path):
    import sys
    from types import ModuleType

    source = tmp_path / "song.wav"
    source.write_bytes(b"source audio")
    calls = []

    def demucs_main(options):
        calls.append(list(options))
        device = options[options.index("--device") + 1]
        if device == "cuda":
            raise RuntimeError("CUDA out of memory")
        output = Path(options[options.index("--out") + 1])
        model = options[options.index("--name") + 1]
        track = output / model / source.stem
        track.mkdir(parents=True, exist_ok=True)
        (track / "vocals.wav").write_bytes(b"v" * 2048)
        (track / "no_vocals.wav").write_bytes(b"a" * 2048)

    package = ModuleType("demucs")
    package.__path__ = []
    separate_module = ModuleType("demucs.separate")
    separate_module.main = demucs_main
    monkeypatch.setitem(sys.modules, "demucs", package)
    monkeypatch.setitem(sys.modules, "demucs.separate", separate_module)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr("librosa.get_duration", lambda path: 30.0)

    result = DemucsVocalSeparator(device="cuda").separate(
        source, tmp_path / "separated"
    )

    assert [args[args.index("--device") + 1] for args in calls] == ["cuda", "cpu"]
    assert result.retried_on_cpu is True
    assert result.device_used == "cpu"
    assert result.vocals_path.is_file()
