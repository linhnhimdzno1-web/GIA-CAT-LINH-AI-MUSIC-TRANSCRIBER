from gcl_transcriber import hardware


def test_hardware_profile_marks_reference_floor(monkeypatch):
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(hardware, "_memory_gb", lambda: 16.0)
    monkeypatch.setattr(hardware, "_nvidia_gpu", lambda: ("NVIDIA GeForce GTX 1660 Ti", 6.0))
    profile = hardware.detect_hardware()
    assert profile.meets_cpu_baseline
    assert profile.meets_memory_baseline
    assert profile.meets_gpu_baseline is True
    assert "16 GB RAM" in profile.baseline_summary


def test_hardware_profile_does_not_require_gpu(monkeypatch):
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 4)
    monkeypatch.setattr(hardware, "_memory_gb", lambda: 8.0)
    monkeypatch.setattr(hardware, "_nvidia_gpu", lambda: (None, None))
    profile = hardware.detect_hardware()
    assert not profile.meets_cpu_baseline
    assert not profile.meets_memory_baseline
    assert profile.meets_gpu_baseline is None
