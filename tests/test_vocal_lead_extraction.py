from __future__ import annotations

import pytest

from scripts.extract_lead_vocal import (
    select_dry_and_residual,
    select_lead_and_residual,
)


def test_lead_selector_chooses_vocals_and_keeps_the_complement_separate():
    lead, residual = select_lead_and_residual(["Instrumental", "Vocals"])
    assert lead == "Vocals"
    assert residual == "Instrumental"


def test_lead_selector_prefers_explicit_lead_over_backing_vocals():
    lead, residual = select_lead_and_residual(
        ["Backing Vocals", "Lead Vocals"]
    )
    assert lead == "Lead Vocals"
    assert residual == "Backing Vocals"


def test_lead_selector_rejects_ambiguous_or_non_vocal_stem_names():
    with pytest.raises(ValueError, match="unique lead-vocal"):
        select_lead_and_residual(["Stem A", "Stem B"])


def test_dereverb_selector_chooses_dry_stem_and_retains_echo_residual():
    dry, residual = select_dry_and_residual(["Reverb", "Dry"])
    assert dry == "Dry"
    assert residual == "Reverb"


def test_dereverb_selector_accepts_vocal_target_with_reverb_complement():
    dry, residual = select_dry_and_residual(["Vocals", "Reverb"])
    assert dry == "Vocals"
    assert residual == "Reverb"


def test_dereverb_selector_accepts_a_single_dry_output():
    dry, residual = select_dry_and_residual(["Dry Vocal"])
    assert dry == "Dry Vocal"
    assert residual is None
