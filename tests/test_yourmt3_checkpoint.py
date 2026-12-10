import hashlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

from gcl_transcriber.yourmt3_checkpoint import (
    YourMT3CheckpointError,
    _huggingface_repo,
    ensure_yourmt3_checkpoint,
)


CHECKPOINT_RELATIVE = (
    "amt/logs/2024/mc13_256_g4_all_v7_mt3f_sqr_rms_moe_wf4_n8k2_silu_rope_rp_b36_nops/"
    "checkpoints/last.ckpt"
)


def _install_fake_mt3(
    monkeypatch,
    registry_path=".mt3_checkpoints/yourmt3/model/last.ckpt",
    sha=None,
):
    info = {
        "checkpoint": {
            "path": registry_path,
            "download": {
                "source_type": "git_lfs",
                "source_url": "https://huggingface.co/spaces/mimbres/YourMT3",
                "branch": "main",
                "target_path": CHECKPOINT_RELATIVE,
                "sha256": sha or "",
            },
        }
    }
    mt3 = ModuleType("mt3_infer")
    mt3.get_model_info = lambda name: info
    monkeypatch.setitem(sys.modules, "mt3_infer", mt3)


def test_huggingface_repo_parser_supports_model_space_and_dataset():
    assert _huggingface_repo(
        "https://huggingface.co/spaces/mimbres/YourMT3"
    ) == ("mimbres/YourMT3", "space")
    assert _huggingface_repo(
        "https://huggingface.co/org/model-name"
    ) == ("org/model-name", "model")
    assert _huggingface_repo(
        "https://huggingface.co/datasets/org/data"
    ) == ("org/data", "dataset")


def test_existing_verified_checkpoint_skips_hub_download(tmp_path, monkeypatch):
    payload = b"verified YourMT3 checkpoint fixture"
    expected = hashlib.sha256(payload).hexdigest()
    _install_fake_mt3(monkeypatch, sha=expected)
    cache = tmp_path / "model-cache"
    checkpoint = cache / "yourmt3" / "model" / "last.ckpt"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_bytes(payload)
    monkeypatch.setenv("MT3_CHECKPOINT_DIR", str(cache))

    calls = []
    hub = ModuleType("huggingface_hub")
    hub.hf_hub_download = lambda **kwargs: calls.append(kwargs)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)

    result = ensure_yourmt3_checkpoint()

    assert result == checkpoint
    assert result.read_bytes() == payload
    assert calls == []


def test_missing_checkpoint_downloads_over_hub_http_and_verifies_sha(
    tmp_path, monkeypatch
):
    payload = b"verified checkpoint downloaded with hf hub"
    expected = hashlib.sha256(payload).hexdigest()
    _install_fake_mt3(monkeypatch, sha=expected)
    cache = tmp_path / "model-cache"
    monkeypatch.setenv("MT3_CHECKPOINT_DIR", str(cache))
    downloaded = tmp_path / "hub-cache" / "last.ckpt"
    downloaded.parent.mkdir(parents=True)
    downloaded.write_bytes(payload)
    calls = []
    hub = ModuleType("huggingface_hub")

    def fake_download(**kwargs):
        calls.append(kwargs)
        return str(downloaded)

    hub.hf_hub_download = fake_download
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)

    result = ensure_yourmt3_checkpoint()

    assert result == cache / "yourmt3" / "model" / "last.ckpt"
    assert result.read_bytes() == payload
    assert calls == [{
        "repo_id": "mimbres/YourMT3",
        "repo_type": "space",
        "filename": CHECKPOINT_RELATIVE,
        "revision": "main",
        "cache_dir": str(cache / "yourmt3" / "model" / ".hf_download_cache"),
    }]


def test_sha_mismatch_refuses_to_install_checkpoint(tmp_path, monkeypatch):
    _install_fake_mt3(monkeypatch, sha="0" * 64)
    cache = tmp_path / "model-cache"
    monkeypatch.setenv("MT3_CHECKPOINT_DIR", str(cache))
    downloaded = tmp_path / "hub-cache" / "last.ckpt"
    downloaded.parent.mkdir(parents=True)
    downloaded.write_bytes(b"unexpected checkpoint bytes")
    hub = ModuleType("huggingface_hub")
    hub.hf_hub_download = lambda **kwargs: str(downloaded)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)

    with pytest.raises(YourMT3CheckpointError, match="SHA-256"):
        ensure_yourmt3_checkpoint()

    assert not (cache / "yourmt3" / "model" / "last.ckpt").exists()


def test_missing_hub_dependency_has_actionable_error(tmp_path, monkeypatch):
    _install_fake_mt3(monkeypatch)
    monkeypatch.setenv("MT3_CHECKPOINT_DIR", str(tmp_path / "cache"))
    monkeypatch.delitem(sys.modules, "huggingface_hub", raising=False)

    original_import = __import__

    def import_without_hub(name, *args, **kwargs):
        if name == "huggingface_hub":
            raise ImportError("fake missing package")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", import_without_hub)

    with pytest.raises(YourMT3CheckpointError, match="huggingface_hub"):
        ensure_yourmt3_checkpoint()
