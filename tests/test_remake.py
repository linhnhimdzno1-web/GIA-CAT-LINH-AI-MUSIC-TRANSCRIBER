import pytest

from gcl_transcriber.remake import MusicFingerprint, assess_remake


def fingerprint(**overrides):
    values = {
        "duration_seconds": 120.0,
        "tempo_bpm": 120.0,
        "key_pc": 2,
        "chroma_profile": (1.0, 0.1, 0.8, 0.1, 0.2, 0.7, 0.1, 0.5, 0.1, 0.3, 0.1, 0.4),
        "section_boundaries": (25.0, 60.0, 92.0),
        "lead_vocal_activity": 0.8,
        "lead_melody_intervals": (2, -1, 3, -2, 1, 4),
    }
    values.update(overrides)
    return MusicFingerprint(**values)


def test_matching_faithful_remake_is_accepted():
    result = assess_remake(fingerprint(), fingerprint(duration_seconds=121.0, tempo_bpm=121.0))
    assert result.accepted
    assert result.score > 0.9
    assert result.reasons == ()


def test_tempo_and_key_drift_are_rejected():
    result = assess_remake(fingerprint(), fingerprint(tempo_bpm=132.0, key_pc=4))
    assert not result.accepted
    assert "tempo drift exceeds profile tolerance" in result.reasons
    assert "estimated musical key changed" in result.reasons


def test_clean_vocal_profile_allows_modest_variation():
    candidate = fingerprint(duration_seconds=133.0, tempo_bpm=125.0, lead_vocal_activity=0.5)
    assert assess_remake(fingerprint(), candidate, profile="clean_vocal").accepted


def test_section_count_change_is_flagged():
    result = assess_remake(fingerprint(), fingerprint(section_boundaries=(30.0, 70.0)))
    assert not result.accepted
    assert "section boundary count changed" in result.reasons


def test_section_boundaries_are_compared_not_only_counted():
    candidate = fingerprint(section_boundaries=(40.0, 72.0, 105.0))
    result = assess_remake(fingerprint(), candidate)
    assert not result.accepted
    assert "section boundaries drifted from the source" in result.reasons


def test_lead_melody_contour_is_a_hard_gate_when_available():
    source = fingerprint(lead_melody_intervals=(2, 2, -1, 3, -2, -2, 5))
    candidate = fingerprint(lead_melody_intervals=(2, -3, -3, 1, 4, -5, 1))
    result = assess_remake(source, candidate)
    assert not result.accepted
    assert result.lead_melody_similarity is not None
    assert "lead-melody interval contour changed" in result.reasons


def test_missing_candidate_melody_evidence_is_not_silently_accepted():
    source = fingerprint(lead_melody_intervals=(2, 2, -1, 3))
    result = assess_remake(source, fingerprint(lead_melody_intervals=None))
    assert not result.accepted
    assert "source and candidate lead-melody contours are both required" in result.reasons


def test_matching_melody_contour_is_accepted():
    contour = (2, 2, -1, 3, -2, -2, 5)
    result = assess_remake(
        fingerprint(lead_melody_intervals=contour),
        fingerprint(lead_melody_intervals=contour),
    )
    assert result.accepted
    assert result.lead_melody_similarity == 1.0


def test_invalid_chroma_profile_is_rejected():
    with pytest.raises(ValueError, match="12 pitch-class"):
        fingerprint(chroma_profile=(1.0, 2.0))


def test_invalid_section_order_is_rejected():
    with pytest.raises(ValueError, match="strictly increasing"):
        fingerprint(section_boundaries=(40.0, 30.0))


def test_zero_source_vocal_activity_is_safe():
    source = fingerprint(lead_vocal_activity=0.0)
    candidate = fingerprint(lead_vocal_activity=0.0)
    assert assess_remake(source, candidate).accepted


def test_missing_source_and_candidate_contours_fail_closed():
    source = fingerprint(lead_melody_intervals=None)
    candidate = fingerprint(lead_melody_intervals=None)
    result = assess_remake(source, candidate)
    assert not result.accepted
    assert "source and candidate lead-melody contours are both required" in result.reasons
