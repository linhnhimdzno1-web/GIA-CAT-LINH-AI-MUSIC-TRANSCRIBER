import sys
from pathlib import Path
from types import ModuleType


def test_yourmt3_model_bootstraps_https_checkpoint_before_upstream_loader(monkeypatch):
    from gcl_transcriber import transcription, yourmt3_checkpoint

    events = []
    model = object()
    fake_mt3 = ModuleType("mt3_infer")
    fake_mt3.load_model = lambda name, device: (
        events.append(("load_model", name, device)) or model
    )
    monkeypatch.setitem(sys.modules, "mt3_infer", fake_mt3)
    monkeypatch.setattr(
        yourmt3_checkpoint,
        "ensure_yourmt3_checkpoint",
        lambda: events.append(("ensure_checkpoint",)) or Path("verified.ckpt"),
    )
    monkeypatch.setattr(transcription, "_YOURMT3_MODELS", {})

    result = transcription._get_yourmt3_model("cpu")

    assert result is model
    assert events == [
        ("ensure_checkpoint",),
        ("load_model", "yourmt3", "cpu"),
    ]
