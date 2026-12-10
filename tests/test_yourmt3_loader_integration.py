import sys
from types import ModuleType


def test_yourmt3_model_bootstraps_https_checkpoint_before_upstream_loader(monkeypatch):
    from gcl_transcriber import transcription

    events = []
    model = object()
    fake_mt3 = ModuleType("mt3_infer")
    fake_mt3.load_model = lambda name, device: (
        events.append(("load_model", name, device)) or model
    )
    monkeypatch.setitem(sys.modules, "mt3_infer", fake_mt3)
    monkeypatch.setattr(
        transcription,
        "ensure_yourmt3_checkpoint",
        lambda: events.append(("ensure_checkpoint",)),
    )
    monkeypatch.setattr(transcription, "_YOURMT3_MODELS", {})

    result = transcription._get_yourmt3_model("cpu")

    assert result is model
    assert events == [
        ("ensure_checkpoint",),
        ("load_model", "yourmt3", "cpu"),
    ]
