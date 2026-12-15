import pretty_midi

from gcl_transcriber.pianist import EvidenceContribution, NoteEvidence
from gcl_transcriber.vocal_coverage import summarize_vocal_evidence_retention


def _vocal_note(pitch, start, end):
    contribution = EvidenceContribution(
        "vocal_lead", pitch, start, end, 0.8, 0.8, 75
    )
    return NoteEvidence(
        pitch, start, end, confidence=0.8, salience=0.8,
        provenance=(contribution,),
    )


def test_vocal_evidence_retention_reports_uncovered_phrase_and_octave_match():
    evidence = [
        _vocal_note(60, 0.10, 0.35),
        _vocal_note(62, 0.48, 0.75),
        _vocal_note(65, 2.00, 2.35),
    ]
    midi = pretty_midi.PrettyMIDI()
    melody = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    # pretty_midi.Note positional order is velocity, pitch, start, end.
    melody.notes.extend([
        pretty_midi.Note(75, 72, 0.11, 0.36),
        pretty_midi.Note(74, 74, 0.49, 0.76),
    ])
    midi.instruments.append(melody)

    report = summarize_vocal_evidence_retention(evidence, midi)

    assert report["status"] == "measured"
    assert report["vocal_evidence_events"] == 3
    assert report["matched_events"] == 2
    assert report["unmatched_events"] == 1
    assert report["retention_ratio"] == 0.6667
    assert report["phrase_count"] == 2
    assert report["phrases_with_retained_evidence"] == 1
    assert report["phrases_without_retained_evidence"][0]["phrase_index"] == 2


def test_vocal_evidence_retention_does_not_claim_no_singing_when_unavailable():
    midi = pretty_midi.PrettyMIDI()
    report = summarize_vocal_evidence_retention([], midi)

    assert report["status"] == "unavailable"
    assert report["retention_ratio"] is None
    assert "not evidence that the source contains no singing" in report["interpretation"]


def test_vocal_evidence_retention_requires_one_to_one_matches():
    evidence = [
        _vocal_note(60, 0.10, 0.35),
        _vocal_note(60, 0.12, 0.37),
    ]
    midi = pretty_midi.PrettyMIDI()
    melody = pretty_midi.Instrument(program=0, name="Melody")
    melody.notes.append(pretty_midi.Note(80, 72, 0.11, 0.36))
    midi.instruments.append(melody)

    report = summarize_vocal_evidence_retention(evidence, midi)

    assert report["matched_events"] == 1
    assert report["unmatched_events"] == 1

def test_two_octave_register_fit_is_reported_separately_from_strict_retention():
    evidence = [_vocal_note(56, 0.10, 0.35)]
    midi = pretty_midi.PrettyMIDI()
    melody = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    melody.notes.append(pretty_midi.Note(75, 80, 0.11, 0.36))
    midi.instruments.append(melody)

    report = summarize_vocal_evidence_retention(evidence, midi)

    assert report["matched_events"] == 0
    assert report["unmatched_events"] == 1
    assert report["retention_ratio"] == 0.0
    assert report["pitch_class_aligned_events_within_two_octaves"] == 1
    assert report["pitch_class_alignment_ratio_within_two_octaves"] == 1.0
    assert report["two_octave_register_shift_matches"] == 1
    assert report["phrases_without_retained_evidence"]
    assert report["phrases_without_pitch_class_alignment_within_two_octaves"] == []

