import numpy as np
import pytest

from gcl_transcriber.section_analysis import (
    _boundary_candidates,
    analyze_sections,
)


def test_boundary_candidates_detects_large_descriptor_change():
    descriptors = np.asarray([
        [1.0, 0.0], [0.99, 0.01], [1.0, 0.0],
        [0.0, 1.0], [0.01, 0.99], [0.0, 1.0],
    ])
    times = np.arange(6, dtype=float) * 2.0
    boundaries, strengths = _boundary_candidates(
        descriptors, times, minimum_gap_seconds=4.0
    )
    assert boundaries == (6.0,)
    assert len(strengths) == 1
    assert strengths[0] > 0.9


def test_section_analysis_rejects_invalid_parameters():
    with pytest.raises(ValueError):
        analyze_sections(np.zeros(100), 22050, window_seconds=0.5)
    with pytest.raises(ValueError):
        analyze_sections(np.zeros(100), 22050, minimum_gap_seconds=0)


def test_section_analysis_handles_short_and_silent_audio():
    short = analyze_sections(np.zeros(22050 * 4), 22050)
    assert not short.sections
    assert short.warnings

    silent = analyze_sections(np.zeros(22050 * 12), 22050)
    assert not silent.sections
    assert "im lặng" in silent.warnings[0]


def test_section_analysis_returns_full_song_coverage_for_tone():
    sample_rate = 22050
    time = np.arange(sample_rate * 12, dtype=np.float32) / sample_rate
    audio = 0.2 * np.sin(2.0 * np.pi * 440.0 * time)
    report = analyze_sections(audio, sample_rate)
    assert report.sections
    assert report.sections[0].start == 0.0
    assert report.sections[-1].end == pytest.approx(12.0)
    assert all(section.end > section.start for section in report.sections)
