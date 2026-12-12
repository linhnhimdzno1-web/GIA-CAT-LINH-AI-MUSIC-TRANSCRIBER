import numpy as np
import soundfile as sf

from gcl_transcriber.audio_chunking import run_chunked_audio_model
from gcl_transcriber.pianist import NoteEvidence


def test_long_audio_chunks_overlap_and_restores_global_timestamps(tmp_path):
    source = tmp_path / "long.wav"
    sf.write(source, np.zeros(26 * 8000, dtype=np.float32), 8000)
    calls = []
    progress = []

    def runner(path):
        calls.append(path.name)
        index = int(path.stem.split("_")[-1])
        if index == 0:
            notes = [NoteEvidence(60, 9.5, 10.0)]
            pedals = []
        elif index == 1:
            notes = [
                NoteEvidence(60, 1.5, 2.0),
                NoteEvidence(62, 9.0, 9.5),
            ]
            pedals = [{"start": 3.0, "end": 3.5}]
        else:
            notes = [
                NoteEvidence(62, 1.0, 1.5),
                NoteEvidence(64, 9.0, 9.5),
            ]
            pedals = [{"start": 1.0, "end": 1.5}]
        return notes, pedals, "fake-model"

    notes, pedals, backend, chunks = run_chunked_audio_model(
        source,
        runner,
        segment_seconds=10,
        overlap_seconds=2,
        chunk_threshold_seconds=5,
        progress_callback=lambda current, total: progress.append((current, total)),
    )

    assert progress == [(0, 3), (1, 3), (2, 3), (3, 3)]
    assert chunks == 3
    assert len(calls) == 3
    assert backend == "fake-model"
    assert [note.pitch for note in notes] == [60, 62, 64]
    assert [note.start for note in notes] == [9.5, 17.0, 25.0]
    assert pedals == [{"start": 11.0, "end": 11.5}, {"start": 17.0, "end": 17.5}]


def test_short_audio_keeps_one_full_mix_call(tmp_path):
    source = tmp_path / "short.wav"
    sf.write(source, np.zeros(2 * 8000, dtype=np.float32), 8000)
    calls = []
    progress = []

    def runner(path):
        calls.append(path)
        return [NoteEvidence(60, 0.1, 0.4)], [], "short-model"

    notes, pedals, backend, chunks = run_chunked_audio_model(
        source,
        runner,
        chunk_threshold_seconds=60,
        progress_callback=lambda current, total: progress.append((current, total)),
    )

    assert progress == [(0, 1), (1, 1)]
    assert len(calls) == 1
    assert calls[0] != source
    assert calls[0].suffix == ".wav"
    assert chunks == 1
    assert notes[0].pitch == 60
    assert pedals == []
    assert backend == "short-model"


def test_chunking_checks_cancellation_between_segments(tmp_path):
    import pytest

    source = tmp_path / "long.wav"
    sf.write(source, np.zeros(26 * 8000, dtype=np.float32), 8000)
    calls = []
    checks = []

    def runner(path):
        calls.append(path)
        return [NoteEvidence(60, 0.1, 0.4)], [], "fake-model"

    def cancel_check():
        checks.append(True)
        if len(checks) == 2:
            raise InterruptedError("cancel requested")

    with pytest.raises(InterruptedError, match="cancel requested"):
        run_chunked_audio_model(
            source,
            runner,
            segment_seconds=10,
            overlap_seconds=2,
            chunk_threshold_seconds=5,
            cancel_check=cancel_check,
        )
    assert len(calls) == 1
