import io
import json

import pytest

from gcl_transcriber.remake_provider import (
    ACECoverRequest,
    ACEStepCoverProvider,
    RemakeProviderError,
)


def _response(payload):
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


def test_cover_request_validates_limits():
    with pytest.raises(ValueError, match="cover_strength"):
        ACECoverRequest(prompt="faithful cover", cover_strength=1.2)
    with pytest.raises(ValueError, match="bpm"):
        ACECoverRequest(prompt="faithful cover", bpm=500)


def test_provider_posts_cover_polls_and_writes_manifest(tmp_path):
    source = tmp_path / "source.mp3"
    source.write_bytes(b"fake-mp3")
    output = tmp_path / "out" / "remake.wav"
    calls = []

    def fake_open(request, timeout):
        calls.append(request)
        if request.full_url.endswith("/release_task"):
            assert request.method == "POST"
            assert b'name="task_type"' in request.data
            assert b"cover" in request.data
            assert b'name="src_audio"' in request.data
            return _response({"code": 200, "data": {"task_id": "task-123"}})
        if request.full_url.endswith("/query_result"):
            return _response({
                "code": 200,
                "data": [{
                    "task_id": "task-123",
                    "status": 1,
                    "result": json.dumps([{"file": "/v1/audio?path=generated.wav", "status": 1}]),
                }],
            })
        if "/v1/audio?path=" in request.full_url:
            return io.BytesIO(b"fake-wav")
        raise AssertionError(request.full_url)

    provider = ACEStepCoverProvider(
        opener=fake_open,
        sleeper=lambda _seconds: None,
    )
    result = provider.create_cover(
        source,
        output,
        ACECoverRequest(prompt="faithful remake", bpm=123, seed=77),
    )

    assert output.read_bytes() == b"fake-wav"
    assert result.task_id == "task-123"
    manifest = json.loads((tmp_path / "out" / "remake.wav.remake.json").read_text())
    assert manifest["settings"]["seed"] == 77
    assert manifest["source_sha256"]
    assert manifest["output_sha256"]
    assert len(calls) == 3


def test_provider_reports_failed_generation(tmp_path):
    source = tmp_path / "source.wav"
    source.write_bytes(b"audio")
    responses = iter([
        {"code": 200, "data": {"task_id": "bad-task"}},
        {"code": 200, "data": [{"task_id": "bad-task", "status": 2, "result": "model OOM"}]},
    ])

    def fake_open(_request, timeout):
        return _response(next(responses))

    provider = ACEStepCoverProvider(
        opener=fake_open,
        sleeper=lambda _seconds: None,
    )
    with pytest.raises(RemakeProviderError, match="generation failed"):
        provider.create_cover(
            source,
            tmp_path / "remake.wav",
            ACECoverRequest(prompt="faithful remake"),
        )
