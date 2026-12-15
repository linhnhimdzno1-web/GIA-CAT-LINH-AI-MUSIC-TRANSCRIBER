import numpy as np
import pretty_midi
import pytest

from gcl_transcriber.pianist import (
    ArrangementOptions,
    ChordEvidence,
    NoteEvidence,
    arrange_as_piano,
    reduce_to_musical_essentials,
    select_melodic_line,
)


def test_reduction_keeps_confident_melody_and_deduplicates():
    notes = [
        NoteEvidence(60, 0.0, 0.5, confidence=0.95, salience=0.9),
        NoteEvidence(60, 0.01, 0.49, confidence=0.7, salience=0.8),
        NoteEvidence(62, 0.5, 0.8, confidence=0.2, salience=0.9),
        NoteEvidence(64, 0.8, 1.0, confidence=0.9, salience=0.2),
    ]
    kept, report = reduce_to_musical_essentials(notes, level="balanced")
    assert [n.pitch for n in kept] == [60]
    assert kept[0].start == 0.0
    assert kept[0].end == 0.5
    assert kept[0].velocity == 80
    assert report.removed_duplicates == 1
    assert report.removed_low_value == 2



def test_reduction_preserves_fast_reattack_reported_by_shared_models():
    from gcl_transcriber.pianist import EvidenceContribution

    first = NoteEvidence(
        60, 0.0, 0.16, confidence=0.9, salience=0.9,
        provenance=(
            EvidenceContribution("yourmt3", 60, 0.0, 0.16, 0.9, 0.9, 80),
            EvidenceContribution("transkun", 60, 0.002, 0.16, 0.9, 0.9, 80),
        ),
    )
    second = NoteEvidence(
        60, 0.02, 0.18, confidence=0.9, salience=0.9,
        provenance=(
            EvidenceContribution("yourmt3", 60, 0.02, 0.18, 0.9, 0.9, 82),
            EvidenceContribution("transkun", 60, 0.022, 0.18, 0.9, 0.9, 82),
        ),
    )

    kept, report = reduce_to_musical_essentials([first, second])

    assert len(kept) == 2
    assert [note.start for note in kept] == [0.0, 0.02]
    assert report.removed_duplicates == 0


def test_reduction_still_merges_shared_source_timing_jitter():
    from gcl_transcriber.pianist import EvidenceContribution

    first = NoteEvidence(
        60, 0.0, 0.4, confidence=0.9, salience=0.9,
        provenance=(
            EvidenceContribution("yourmt3", 60, 0.0, 0.4, 0.9, 0.9, 80),
            EvidenceContribution("transkun", 60, 0.002, 0.4, 0.9, 0.9, 80),
        ),
    )
    second = NoteEvidence(
        60, 0.006, 0.41, confidence=0.88, salience=0.88,
        provenance=(
            EvidenceContribution("yourmt3", 60, 0.008, 0.41, 0.88, 0.88, 78),
            EvidenceContribution("transkun", 60, 0.005, 0.41, 0.88, 0.88, 78),
        ),
    )

    kept, report = reduce_to_musical_essentials([first, second])

    assert len(kept) == 1
    assert report.removed_duplicates == 1
    assert len(kept[0].provenance) == 4


def test_simple_reduction_is_sparser_than_performance():
    notes = [
        NoteEvidence(pitch, i * 0.2, i * 0.2 + 0.15, salience=value)
        for i, (pitch, value) in enumerate([(60, 0.9), (62, 0.4), (64, 0.25)])
    ]
    simple, _ = reduce_to_musical_essentials(notes, level="simple")
    performance, _ = reduce_to_musical_essentials(notes, level="performance")
    assert len(simple) < len(performance)


def test_arrangement_creates_melody_and_intentional_accompaniment():
    melody = [NoteEvidence(72, 0.0, 0.4), NoteEvidence(74, 0.5, 0.9)]
    chords = [ChordEvidence(0.0, 2.0, root=0, quality="major")]
    midi = arrange_as_piano(
        melody, chords,
        options=ArrangementOptions(tempo_bpm=120, accompaniment="broken"),
    )
    assert len(midi.instruments) == 2
    assert midi.instruments[0].name.endswith("Melody")
    assert midi.instruments[1].name.endswith("Source")
    assert len(midi.instruments[0].notes) == 2
    # Chord-derived accompaniment is folded into the left-hand part.
    assert len(midi.instruments[1].notes) >= 3
    assert all(isinstance(n, pretty_midi.Note) for t in midi.instruments for n in t.notes)


def test_no_chord_evidence_does_not_invent_accompaniment():
    midi = arrange_as_piano([NoteEvidence(60, 0.0, 0.5)])
    # Register-aware routing may place this middle-C note in either hand;
    # the invariant is that the source note survives exactly once and no
    # inferred harmony is fabricated.
    assert sum(len(track.notes) for track in midi.instruments) == 1
    assert len(midi.instruments) == 2
    assert all(track.name != "Piano - Inferred Harmony" for track in midi.instruments)


def test_invalid_confidence_is_rejected():
    with pytest.raises(ValueError):
        reduce_to_musical_essentials([NoteEvidence(60, 0.0, 0.5, confidence=1.2)])


def test_low_register_source_notes_are_assigned_to_left_hand():
    midi = arrange_as_piano([
        NoteEvidence(48, 0.0, 0.4),
        NoteEvidence(72, 0.5, 0.9),
    ])
    assert [note.pitch for note in midi.instruments[0].notes] == [72]
    assert [note.pitch for note in midi.instruments[1].notes] == [48]


def test_melodic_line_prefers_coherent_contour_over_competing_notes():
    notes = [
        NoteEvidence(72, 0.00, 0.35, confidence=0.96, salience=0.96),
        NoteEvidence(60, 0.02, 0.30, confidence=0.95, salience=0.95),
        NoteEvidence(74, 0.50, 0.82, confidence=0.75, salience=0.75),
        NoteEvidence(84, 0.52, 0.80, confidence=0.85, salience=0.85),
        NoteEvidence(90, 1.00, 1.25, confidence=1.00, salience=1.00),
    ]

    melody = select_melodic_line(notes)

    assert [note.pitch for note in melody] == [72, 74]


def test_performance_accompaniment_is_denser_than_balanced():
    chord = [ChordEvidence(0.0, 4.0, root=0, quality="major", confidence=0.95)]
    balanced = arrange_as_piano(
        [], chord, options=ArrangementOptions(level="balanced", tempo_bpm=120)
    )
    performance = arrange_as_piano(
        [], chord, options=ArrangementOptions(level="performance", tempo_bpm=120)
    )

    assert len(performance.instruments[1].notes) > len(balanced.instruments[1].notes)


def test_melody_velocity_gets_subtle_bar_downbeat_accent():
    melody = [
        NoteEvidence(72, 0.0, 0.4, velocity=70),
        NoteEvidence(74, 0.5, 0.9, velocity=70),
        NoteEvidence(76, 1.0, 1.4, velocity=70),
        NoteEvidence(77, 1.5, 1.9, velocity=70),
        NoteEvidence(79, 2.0, 2.4, velocity=70),
    ]
    midi = arrange_as_piano(
        melody, options=ArrangementOptions(tempo_bpm=120, beats_per_bar=4)
    )
    velocities = [note.velocity for note in midi.instruments[0].notes]

    assert velocities[0] == 84
    assert velocities[1] == 78
    assert velocities[2] == 81
    assert max(velocities) - min(velocities) <= 6


def test_melodic_line_uses_whole_phrase_to_reject_a_loud_upper_chord_tone():
    notes = [
        NoteEvidence(72, 0.00, 0.45, confidence=0.91, salience=0.90),
        NoteEvidence(86, 0.01, 0.70, confidence=1.00, salience=1.00),
        NoteEvidence(74, 0.50, 0.88, confidence=0.90, salience=0.90),
        NoteEvidence(76, 1.00, 1.35, confidence=0.90, salience=0.90),
        NoteEvidence(77, 1.50, 1.85, confidence=0.90, salience=0.90),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [72, 74, 76, 77]


def test_melodic_line_keeps_a_real_high_register_melody_with_strong_evidence():
    notes = [
        NoteEvidence(60, 0.00, 0.25, confidence=0.65, salience=0.60),
        NoteEvidence(84, 0.02, 0.30, confidence=0.99, salience=0.99),
        NoteEvidence(62, 0.50, 0.75, confidence=0.65, salience=0.60),
        NoteEvidence(86, 0.52, 0.82, confidence=0.99, salience=0.99),
        NoteEvidence(64, 1.00, 1.25, confidence=0.65, salience=0.60),
        NoteEvidence(87, 1.02, 1.30, confidence=0.99, salience=0.99),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [84, 86, 87]


def test_melodic_line_allows_a_supported_octave_leap():
    notes = [
        NoteEvidence(68, 0.00, 0.30, confidence=0.94, salience=0.92),
        NoteEvidence(80, 0.50, 0.80, confidence=0.98, salience=0.96),
        NoteEvidence(81, 1.00, 1.30, confidence=0.96, salience=0.95),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [68, 80, 81]



def test_crisp_articulation_trims_acoustic_tail_and_same_pitch_retrigger():
    from gcl_transcriber.pianist import refine_note_articulation

    notes = [
        NoteEvidence(60, 0.0, 0.8, confidence=0.9, salience=0.9),
        NoteEvidence(60, 0.5, 1.0, confidence=0.9, salience=0.9),
    ]
    crisp = refine_note_articulation(notes, mode="crisp", beat_seconds=0.5)
    legato = refine_note_articulation(notes, mode="legato", beat_seconds=0.5)

    assert crisp[0].end < 0.5
    assert crisp[0].end >= 0.045
    assert crisp[0].end < legato[0].end
    assert crisp[1].end < legato[1].end


def test_density_budget_preserves_bass_and_strong_lead_anchor():
    from gcl_transcriber.pianist import _apply_onset_density_budget

    notes = [
        NoteEvidence(pitch, 0.0, 0.4, confidence=0.8, salience=0.8)
        for pitch in (43, 55, 59, 62, 65, 67, 71, 74, 79, 83)
    ]
    reduced = _apply_onset_density_budget(notes, 6)

    assert len(reduced) == 6
    assert 43 in {note.pitch for note in reduced}
    assert 83 in {note.pitch for note in reduced}


def test_duplicate_reduction_preserves_all_model_provenance():
    from gcl_transcriber.pianist import EvidenceContribution

    first = NoteEvidence(
        60, 0.0, 0.4, confidence=0.9, salience=0.9,
        provenance=(EvidenceContribution("yourmt3", 60, 0.0, 0.4, 0.9, 0.9, 80),),
    )
    second = NoteEvidence(
        60, 0.01, 0.41, confidence=0.8, salience=0.8,
        provenance=(EvidenceContribution("transkun", 60, 0.01, 0.41, 0.8, 0.8, 78),),
    )
    reduced, report = reduce_to_musical_essentials([first, second], level="balanced")

    assert len(reduced) == 1
    assert {event.source for event in reduced[0].provenance} == {"yourmt3", "transkun"}
    assert report.removed_duplicates == 1



def test_default_piano_reduction_is_two_hand_and_crisp():
    midi = arrange_as_piano([NoteEvidence(72, 0.0, 1.0)])

    assert len(midi.instruments) == 2
    assert midi.instruments[0].notes[0].end < 1.0
    assert midi.instruments[1].notes == []



def test_piano_role_intelligence_assigns_coherent_melody_bass_and_inner_voices():
    from gcl_transcriber.pianist import assign_piano_roles

    notes = [
        NoteEvidence(72, 0.0, 0.35, confidence=0.9, salience=0.9),
        NoteEvidence(64, 0.0, 0.30, confidence=0.7, salience=0.7),
        NoteEvidence(43, 0.0, 0.45, confidence=0.95, salience=0.95),
        NoteEvidence(74, 0.5, 0.85, confidence=0.9, salience=0.9),
        NoteEvidence(65, 0.5, 0.8, confidence=0.7, salience=0.7),
        NoteEvidence(45, 0.5, 0.95, confidence=0.95, salience=0.95),
        NoteEvidence(76, 1.0, 1.35, confidence=0.9, salience=0.9),
        NoteEvidence(67, 1.0, 1.3, confidence=0.7, salience=0.7),
        NoteEvidence(47, 1.0, 1.45, confidence=0.95, salience=0.95),
    ]

    tagged, report = assign_piano_roles(notes)

    roles = {(note.pitch, round(note.start, 2)): note.role for note in tagged}
    assert roles[(72, 0.0)] == "melody"
    assert roles[(74, 0.5)] == "melody"
    assert roles[(76, 1.0)] == "melody"
    assert roles[(43, 0.0)] == "bass"
    assert roles[(45, 0.5)] == "bass"
    assert roles[(47, 1.0)] == "bass"
    assert report.melody_notes == 3
    assert report.bass_notes == 3
    assert report.harmony_notes + report.inner_voice_notes == 3


def test_piano_arrangement_routes_by_role_before_pitch_threshold():
    from gcl_transcriber.pianist import arrange_as_piano

    melody_below_old_split = NoteEvidence(58, 0.0, 0.4, role="melody")
    bass_above_old_split = NoteEvidence(58, 0.5, 0.9, role="bass")
    midi = arrange_as_piano([melody_below_old_split, bass_above_old_split])

    right = midi.instruments[0]
    left = midi.instruments[1]
    assert [(note.pitch, note.start) for note in right.notes] == [(58, 0.0)]
    assert [(note.pitch, note.start) for note in left.notes] == [(58, 0.5)]


def test_audio_aware_articulation_uses_pitch_release_not_only_fixed_tail():
    from gcl_transcriber.pianist import refine_note_articulation

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    tone = np.sin(2 * np.pi * 440.0 * time).astype(np.float32)
    quick_release = tone.copy()
    quick_release[int(0.45 * sample_rate):] = 0.0
    sustained = tone.copy()
    sustained[int(0.85 * sample_rate):] = 0.0
    note = [NoteEvidence(69, 0.1, 0.9, confidence=0.9, salience=0.9)]

    quick = refine_note_articulation(
        note, mode="crisp", beat_seconds=0.5,
        audio_samples=quick_release, sample_rate=sample_rate,
    )
    long = refine_note_articulation(
        note, mode="crisp", beat_seconds=0.5,
        audio_samples=sustained, sample_rate=sample_rate,
    )

    assert 0.40 < quick[0].end < 0.65
    assert long[0].end > 0.78
    assert quick[0].end < long[0].end


def test_audio_aware_articulation_handles_very_short_audio_without_stft_error():
    from gcl_transcriber.pianist import refine_note_articulation

    result = refine_note_articulation(
        [NoteEvidence(69, 0.0, 0.05)],
        mode="crisp",
        audio_samples=np.zeros(256, dtype=np.float32),
        sample_rate=22050,
    )

    assert result[0].end > result[0].start


def test_crisp_articulation_never_extends_a_short_source_note():
    from gcl_transcriber.pianist import refine_note_articulation

    note = NoteEvidence(72, 0.1, 0.12)
    refined = refine_note_articulation([note], mode="crisp")

    assert refined[0].start == note.start
    assert refined[0].end <= note.end
    assert refined[0].end > refined[0].start


def test_crisp_articulation_caps_long_harmony_support_sustain():
    from gcl_transcriber.pianist import refine_note_articulation

    note = NoteEvidence(
        78, 86.2, 87.304, confidence=0.76, salience=0.97, role="harmony"
    )
    refined = refine_note_articulation(
        [note], mode="crisp", beat_seconds=60.0 / 123.05
    )

    assert refined[0].end - refined[0].start <= (60.0 / 123.05) * 1.9 + 1e-9
    assert refined[0].end < note.end


def test_note_validation_rejects_non_finite_timing_and_invalid_salience():
    import pytest

    from gcl_transcriber.pianist import _validate_note

    with pytest.raises(ValueError, match="interval"):
        _validate_note(NoteEvidence(60, float("nan"), 1.0))
    with pytest.raises(ValueError, match="interval"):
        _validate_note(NoteEvidence(60, 0.0, float("inf")))
    with pytest.raises(ValueError, match="salience"):
        _validate_note(NoteEvidence(60, 0.0, 0.5, salience=1.5))



def test_sparse_pianist_selection_keeps_core_voices_and_only_corroborated_support():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        select_pianist_core_voices,
    )

    def contribution(source):
        return EvidenceContribution(
            source, 67, 0.0, 0.35, 0.8, 0.8, 70
        )

    notes = [
        NoteEvidence(72, 0.0, 0.35, confidence=0.9, salience=0.9, role="melody"),
        NoteEvidence(43, 0.0, 0.4, confidence=0.9, salience=0.9, role="bass"),
        NoteEvidence(
            67, 0.01, 0.3, confidence=0.82, salience=0.8, role="harmony",
            provenance=(contribution("yourmt3"), contribution("transkun")),
        ),
        NoteEvidence(
            64, 0.02, 0.31, confidence=0.99, salience=0.99, role="inner_voice",
            provenance=(contribution("basic_pitch"),),
        ),
        NoteEvidence(
            69, 0.03, 0.32, confidence=0.75, salience=0.7, role="harmony",
            provenance=(contribution("yourmt3"), contribution("basic_pitch")),
        ),
    ]

    selected = select_pianist_core_voices(notes)

    assert [note.pitch for note in selected] == [43, 72, 67]
    assert 64 not in {note.pitch for note in selected}
    assert 69 not in {note.pitch for note in selected}


def test_crisp_articulation_releases_same_pitch_before_very_fast_retrigger():
    from gcl_transcriber.pianist import refine_note_articulation

    notes = [
        NoteEvidence(72, 0.0, 0.5, confidence=0.9, salience=0.9),
        NoteEvidence(72, 0.03, 0.2, confidence=0.9, salience=0.9),
    ]

    refined = refine_note_articulation(notes, mode="crisp", beat_seconds=0.5)

    # The first event would be clipped to a 5 ms gate by the 25 ms release
    # gap. Discard it and keep the clean, later retrigger.
    assert len(refined) == 1
    assert refined[0].pitch == 72
    assert refined[0].start == 0.03
    assert refined[0].end > refined[0].start



def test_plucked_reattack_detector_finds_a_fresh_same_pitch_attack():
    from gcl_transcriber.pianist import detect_plucked_reattack_candidates

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    envelope[(time >= 0.1) & (time < 0.45)] = 0.9
    envelope[(time >= 0.45) & (time < 0.65)] = 0.22
    envelope[(time >= 0.65) & (time < 0.9)] = 0.82
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)
    note = NoteEvidence(69, 0.1, 0.9, confidence=0.9, salience=0.9)

    candidates = detect_plucked_reattack_candidates(
        note, audio, sample_rate=sample_rate
    )

    assert candidates
    assert any(0.62 <= candidate.time <= 0.72 for candidate in candidates)
    assert all(0.0 < candidate.confidence <= 1.0 for candidate in candidates)


def test_plucked_reattack_detector_ignores_smooth_sustain_and_weak_echo():
    from gcl_transcriber.pianist import detect_plucked_reattack_candidates

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    smooth = np.zeros_like(time)
    active = (time >= 0.1) & (time < 0.9)
    smooth[active] = np.exp(-(time[active] - 0.1) * 1.2)
    weak_echo = smooth.copy()
    echo = (time >= 0.62) & (time < 0.9)
    weak_echo[echo] += 0.16 * np.exp(-(time[echo] - 0.62) * 10.0)
    tone = np.sin(2 * np.pi * 440.0 * time)
    note = NoteEvidence(69, 0.1, 0.9)

    smooth_candidates = detect_plucked_reattack_candidates(
        note, (smooth * tone).astype(np.float32), sample_rate=sample_rate
    )
    echo_candidates = detect_plucked_reattack_candidates(
        note, (weak_echo * tone).astype(np.float32), sample_rate=sample_rate
    )

    assert smooth_candidates == []
    assert echo_candidates == []



def test_plucked_reattack_detector_analyzes_only_note_local_audio(monkeypatch):
    from gcl_transcriber.pianist import detect_plucked_reattack_candidates

    sample_rate = 22050
    time = np.arange(sample_rate * 30) / sample_rate
    envelope = np.zeros_like(time)
    envelope[(time >= 10.1) & (time < 10.45)] = 0.9
    envelope[(time >= 10.45) & (time < 10.65)] = 0.22
    envelope[(time >= 10.65) & (time < 10.9)] = 0.82
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)
    # A non-finite sample outside this note must not invalidate its analysis.
    audio[0] = np.nan
    note = NoteEvidence(69, 10.1, 10.9, confidence=0.9, salience=0.9)

    original_rfft = np.fft.rfft
    transformed_frame_counts = []

    def recording_rfft(values, *args, **kwargs):
        transformed_frame_counts.append(values.shape[0])
        return original_rfft(values, *args, **kwargs)

    monkeypatch.setattr(np.fft, "rfft", recording_rfft)
    candidates = detect_plucked_reattack_candidates(
        note, audio, sample_rate=sample_rate
    )

    assert candidates
    assert any(10.62 <= candidate.time <= 10.72 for candidate in candidates)
    # A 30-second recording should not produce a 30-second STFT per note.
    assert transformed_frame_counts
    assert max(transformed_frame_counts) < 120



def test_dynamic_two_hand_routing_uses_melody_and_bass_anchors():
    from gcl_transcriber.pianist import assign_two_hand_parts

    notes = [
        NoteEvidence(79, 0.0, 0.32, role="melody"),
        NoteEvidence(55, 0.0, 0.38, role="bass"),
        NoteEvidence(62, 0.0, 0.24, role="inner_voice"),
        NoteEvidence(74, 0.0, 0.22, role="harmony"),
        NoteEvidence(58, 0.5, 0.8, role="melody"),
        NoteEvidence(60, 0.5, 0.9, role="bass"),
    ]

    right, left = assign_two_hand_parts(notes)

    assert [(note.pitch, note.start) for note in right] == [(74, 0.0), (79, 0.0), (58, 0.5)]
    assert [(note.pitch, note.start) for note in left] == [(55, 0.0), (62, 0.0), (60, 0.5)]
    assert sorted(note.pitch for note in (*right, *left)) == sorted(note.pitch for note in notes)


def test_dynamic_two_hand_routing_preserves_explicit_roles_across_registers():
    from gcl_transcriber.pianist import assign_two_hand_parts

    right, left = assign_two_hand_parts([
        NoteEvidence(52, 0.0, 0.3, role="melody"),
        NoteEvidence(72, 0.0, 0.3, role="bass"),
    ])

    assert [note.pitch for note in right] == [52]
    assert [note.pitch for note in left] == [72]


def test_melodic_line_adapts_grouping_for_fast_sequential_notes():
    notes = [
        NoteEvidence(72, 0.00, 0.055, confidence=0.92, salience=0.9),
        NoteEvidence(74, 0.06, 0.115, confidence=0.92, salience=0.9),
        NoteEvidence(76, 0.12, 0.175, confidence=0.92, salience=0.9),
        NoteEvidence(77, 0.18, 0.235, confidence=0.92, salience=0.9),
    ]

    melody = select_melodic_line(notes, onset_tolerance=0.085)

    assert [note.pitch for note in melody] == [72, 74, 76, 77]


def test_melodic_line_still_groups_chordal_onset_spread():
    notes = [
        NoteEvidence(72, 0.00, 0.35, confidence=0.95, salience=0.95),
        NoteEvidence(64, 0.02, 0.32, confidence=0.90, salience=0.90),
        NoteEvidence(74, 0.50, 0.85, confidence=0.95, salience=0.95),
        NoteEvidence(65, 0.52, 0.82, confidence=0.90, salience=0.90),
    ]

    melody = select_melodic_line(notes, onset_tolerance=0.085)

    assert [note.pitch for note in melody] == [72, 74]


def test_unanchored_middle_register_support_prefers_balanced_hand_centers():
    from gcl_transcriber.pianist import assign_two_hand_parts

    right, left = assign_two_hand_parts([
        NoteEvidence(62, 0.0, 0.25, role="harmony"),
        NoteEvidence(67, 0.5, 0.75, role="harmony"),
    ])

    assert [note.pitch for note in left] == [62]
    assert [note.pitch for note in right] == [67]


def test_rhythm_aware_gate_recovers_short_melody_note_without_crossing_next_attack():
    from gcl_transcriber.pianist import _prepare_rhythm_aware_gates

    notes = [
        NoteEvidence(72, 0.0, 0.10, confidence=0.9, role="melody"),
        NoteEvidence(74, 0.50, 0.60, confidence=0.9, role="melody"),
    ]

    prepared = _prepare_rhythm_aware_gates(notes, beat_seconds=0.5)

    assert 0.26 <= prepared[0].end <= 0.28
    assert prepared[0].end < notes[1].start
    assert prepared[1].end == notes[1].end


def test_rhythm_aware_gate_preserves_fast_attacks_and_ignores_unlabelled_notes():
    from gcl_transcriber.pianist import _prepare_rhythm_aware_gates

    notes = [
        NoteEvidence(72, 0.0, 0.035, confidence=0.9, role="melody"),
        NoteEvidence(74, 0.125, 0.16, confidence=0.9, role="melody"),
        NoteEvidence(60, 0.0, 0.035, confidence=0.9, role="unknown"),
        NoteEvidence(62, 0.125, 0.16, confidence=0.9, role="unknown"),
    ]

    prepared = _prepare_rhythm_aware_gates(notes, beat_seconds=0.5)

    assert prepared[0].end < 0.12
    assert prepared[2].end == notes[2].end



def test_hand_specific_velocity_shaping_keeps_left_hand_under_melody():
    from gcl_transcriber.pianist import _shape_hand_velocities

    velocities = [78, 78, *([97] * 7), 103, 103]
    source = [
        NoteEvidence(60 + index, index * 0.1, index * 0.1 + 0.08,
                     velocity=velocity)
        for index, velocity in enumerate(velocities)
    ]
    right = _shape_hand_velocities(source, hand="right")
    left = _shape_hand_velocities(source, hand="left")

    assert right == [60, 60, *([78] * 7), 92, 92]
    assert left == [46, 46, *([58] * 7), 66, 66]
    assert all(a > b for a, b in zip(right, left, strict=True))


def test_arrangement_shapes_left_hand_quieter_than_right_hand():
    midi = arrange_as_piano([
        NoteEvidence(72, 0.0, 0.3, velocity=78, role="melody"),
        NoteEvidence(43, 0.0, 0.4, velocity=78, role="bass"),
        NoteEvidence(74, 0.5, 0.8, velocity=97, role="melody"),
        NoteEvidence(45, 0.5, 0.9, velocity=97, role="bass"),
        NoteEvidence(76, 1.0, 1.3, velocity=103, role="melody"),
        NoteEvidence(47, 1.0, 1.4, velocity=103, role="bass"),
    ], options=ArrangementOptions(tempo_bpm=120))

    right = [note.velocity for note in midi.instruments[0].notes]
    left = [note.velocity for note in midi.instruments[1].notes]
    assert np.median(right) > np.median(left) + 12



def test_pianist_register_fit_lifts_only_low_role_anchors_by_octave():
    from gcl_transcriber.pianist import _fit_hand_register

    melody = [
        NoteEvidence(59, 0.0, 0.2, velocity=77, role="melody"),
        NoteEvidence(61, 0.2, 0.4, velocity=77, role="melody"),
        NoteEvidence(76, 0.5, 0.7, velocity=81, role="melody"),
        NoteEvidence(60, 0.8, 1.0, role="harmony"),
        NoteEvidence(90, 1.1, 1.3, role="melody"),
    ]
    fitted = _fit_hand_register(
        melody, role="melody", lower_boundary=71, octave_limit=88
    )

    # B3 is lifted one octave to B4, rather than two octaves to B5.
    # C#4 still lifts one octave to C#5; support notes and high melody remain.
    assert [note.pitch for note in fitted] == [71, 73, 76, 60, 90]
    assert fitted[0].start == melody[0].start
    assert fitted[0].end == melody[0].end
    assert fitted[0].velocity == melody[0].velocity


def test_pianist_register_fit_iteratively_lifts_low_bass_and_folds_high_bass():
    from gcl_transcriber.pianist import _fit_hand_register

    notes = [
        NoteEvidence(37, 0.0, 0.3, role="bass"),
        NoteEvidence(45, 0.5, 0.8, role="bass"),
        NoteEvidence(60, 1.0, 1.3, role="harmony"),
        NoteEvidence(25, 1.5, 1.8, role="bass"),
        NoteEvidence(68, 2.0, 2.3, role="bass"),
    ]
    fitted = _fit_hand_register(
        notes, role="bass", lower_boundary=42, octave_limit=64
    )

    assert [note.pitch for note in fitted] == [49, 45, 60, 49, 56]



def test_arrangement_reference_register_fit_is_opt_in():
    source = [
        NoteEvidence(61, 0.0, 0.2, role="melody"),
        NoteEvidence(37, 0.0, 0.3, role="bass"),
    ]

    default_midi = arrange_as_piano(source)
    fitted_midi = arrange_as_piano(
        source,
        options=ArrangementOptions(fit_reference_register=True),
    )

    default_pitches = {
        note.pitch for track in default_midi.instruments for note in track.notes
    }
    fitted_pitches = {
        note.pitch for track in fitted_midi.instruments for note in track.notes
    }
    assert default_pitches == {37, 61}
    assert fitted_pitches == {49, 73}



def test_vocal_stem_prevents_single_model_peaks_from_becoming_melody():
    from gcl_transcriber.pianist import EvidenceContribution, select_melodic_line

    def contribution(source, pitch, start):
        return EvidenceContribution(
            source=source,
            pitch=pitch,
            start=start,
            end=start + 0.3,
            confidence=0.95,
            salience=0.95,
            velocity=82,
        )

    notes = []
    for pitch, start in ((72, 0.0), (74, 0.5), (76, 1.0)):
        notes.append(NoteEvidence(
            pitch, start, start + 0.32, confidence=0.95, salience=0.95,
            provenance=(
                contribution("vocal_lead", pitch, start),
                contribution("transkun", pitch, start),
            ),
        ))
    for pitch, start in ((84, 0.01), (86, 0.51), (85, 1.01)):
        notes.append(NoteEvidence(
            pitch, start, start + 0.35, confidence=0.99, salience=0.99,
            provenance=(contribution("yourmt3", pitch, start),),
        ))

    melody = select_melodic_line(notes)

    assert [note.pitch for note in melody] == [72, 74, 76]


def test_instrumental_stem_supports_left_hand_through_midi_64():
    from gcl_transcriber.pianist import EvidenceContribution, select_bass_line

    def note(pitch, start):
        provenance = (
            EvidenceContribution(
                "instrumental_support", pitch, start, start + 0.4,
                0.95, 0.92, 64,
            ),
            EvidenceContribution(
                "basic_pitch", pitch, start + 0.01, start + 0.39,
                0.82, 0.85, 62,
            ),
        )
        return NoteEvidence(
            pitch, start, start + 0.4,
            confidence=0.9, salience=0.9, provenance=provenance,
        )

    bass = select_bass_line([
        note(60, 0.0),
        note(62, 0.5),
        note(64, 1.0),
    ])

    assert [item.pitch for item in bass] == [60, 62, 64]


def test_instrumental_stem_middle_register_support_routes_to_left_hand():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        assign_two_hand_parts,
    )

    melody = NoteEvidence(76, 0.0, 0.3, role="melody")
    source_support = NoteEvidence(
        60, 0.0, 0.4, role="harmony",
        provenance=(
            EvidenceContribution(
                "instrumental_support", 60, 0.0, 0.4, 0.9, 0.9, 62,
            ),
        ),
    )
    right, left = assign_two_hand_parts([melody, source_support])

    assert [note.pitch for note in right] == [76]
    assert [note.pitch for note in left] == [60]


def test_instrumental_support_can_preserve_multiple_inner_tones_at_one_onset():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        select_pianist_core_voices,
    )

    def support(pitch):
        return NoteEvidence(
            pitch, 0.0, 0.35, confidence=0.86, salience=0.84,
            role="inner_voice",
            provenance=(
                EvidenceContribution(
                    "instrumental_support", pitch, 0.0, 0.35,
                    0.9, 0.9, 58,
                ),
                EvidenceContribution(
                    "basic_pitch", pitch, 0.01, 0.34,
                    0.82, 0.83, 56,
                ),
            ),
        )

    result = select_pianist_core_voices(
        [
            NoteEvidence(76, 0.0, 0.3, role="melody"),
            NoteEvidence(43, 0.0, 0.4, role="bass"),
            support(60),
            support(62),
            support(64),
        ],
        max_support_notes_per_onset=3,
        onset_tolerance=0.055,
    )

    assert {note.pitch for note in result} == {43, 60, 62, 64, 76}


def test_rhythm_gate_recovers_short_but_valid_notes_without_extending_tiny_notes():
    from gcl_transcriber.pianist import _prepare_rhythm_aware_gates

    notes = [
        NoteEvidence(72, 0.0, 0.10, confidence=0.95, role="melody"),
        NoteEvidence(74, 0.40, 0.62, confidence=0.95, role="melody"),
        NoteEvidence(76, 1.0, 1.03, confidence=0.95, role="melody"),
        NoteEvidence(77, 1.4, 1.7, confidence=0.95, role="melody"),
    ]

    adjusted = _prepare_rhythm_aware_gates(notes, beat_seconds=0.5)

    assert 0.26 <= adjusted[0].end < 0.30
    assert adjusted[2].end == 1.03



def test_high_confidence_instrumental_stem_can_add_independent_inner_voice():
    from gcl_transcriber.pianist import EvidenceContribution, select_pianist_core_voices

    stem_only = NoteEvidence(
        64, 0.0, 0.35, confidence=0.91, salience=0.90,
        role="inner_voice",
        provenance=(
            EvidenceContribution(
                "instrumental_support", 64, 0.0, 0.35, 0.91, 0.90, 62,
            ),
        ),
    )

    result = select_pianist_core_voices(
        [stem_only],
        max_support_notes_per_onset=1,
        onset_tolerance=0.055,
    )

    assert result == [stem_only]



def test_false_same_pitch_fragments_merge_when_audio_has_no_new_attack():
    from gcl_transcriber.pianist import _coalesce_unconfirmed_rearticulations

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    active = (time >= 0.1) & (time < 0.8)
    envelope[active] = 0.9 * np.exp(-(time[active] - 0.1) * 2.0)
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)
    fragments = [
        NoteEvidence(69, 0.1, 0.4, confidence=0.8, salience=0.8, role="bass"),
        NoteEvidence(69, 0.4, 0.7, confidence=0.82, salience=0.82, role="bass"),
    ]

    merged = _coalesce_unconfirmed_rearticulations(
        fragments, audio, sample_rate=sample_rate
    )

    assert len(merged) == 1
    assert merged[0].start == 0.1
    assert merged[0].end == 0.7
    assert merged[0].role == "bass"


def test_real_same_pitch_attack_is_preserved_by_audio_gated_coalescer():
    from gcl_transcriber.pianist import (
        _coalesce_unconfirmed_rearticulations,
        detect_plucked_reattack_candidates,
    )

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    first = (time >= 0.1) & (time < 0.36)
    gap = (time >= 0.36) & (time < 0.40)
    second = (time >= 0.40) & (time < 0.8)
    envelope[first] = 0.9 * np.exp(-(time[first] - 0.1) * 5.0)
    envelope[gap] = 0.025
    envelope[second] = 0.95 * np.exp(-(time[second] - 0.40) * 5.0)
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)
    fragments = [
        NoteEvidence(69, 0.1, 0.35, confidence=0.8, salience=0.8, role="bass"),
        NoteEvidence(69, 0.4, 0.7, confidence=0.82, salience=0.82, role="bass"),
    ]
    combined = NoteEvidence(69, 0.1, 0.7, confidence=0.82, salience=0.82, role="bass")
    candidates = detect_plucked_reattack_candidates(
        combined, audio, sample_rate=sample_rate, min_spacing=0.055
    )
    assert any(abs(candidate.time - 0.4) <= 0.045 for candidate in candidates)

    preserved = _coalesce_unconfirmed_rearticulations(
        fragments, audio, sample_rate=sample_rate
    )

    assert len(preserved) == 2
    assert [note.start for note in preserved] == [0.1, 0.4]


def test_audio_gated_coalescer_keeps_different_piano_roles_separate():
    from gcl_transcriber.pianist import _coalesce_unconfirmed_rearticulations

    audio = np.sin(
        2 * np.pi * 440.0 * np.arange(22050) / 22050
    ).astype(np.float32)
    notes = [
        NoteEvidence(69, 0.1, 0.3, role="melody"),
        NoteEvidence(69, 0.3, 0.5, role="bass"),
    ]

    result = _coalesce_unconfirmed_rearticulations(notes, audio)

    assert len(result) == 2
    assert {note.role for note in result} == {"melody", "bass"}


def test_refine_articulation_coalesces_unconfirmed_same_pitch_events():
    from gcl_transcriber.pianist import refine_note_articulation

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    active = (time >= 0.1) & (time < 0.8)
    envelope[active] = 0.9 * np.exp(-(time[active] - 0.1) * 2.0)
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)
    fragments = [
        NoteEvidence(69, 0.1, 0.4, confidence=0.8, salience=0.8, role="bass"),
        NoteEvidence(69, 0.4, 0.7, confidence=0.82, salience=0.82, role="bass"),
    ]

    result = refine_note_articulation(
        fragments, mode="legato", audio_samples=audio, sample_rate=sample_rate
    )

    assert len(result) == 1
    assert result[0].end >= 0.69



def test_attack_evidence_threshold_is_role_specific(monkeypatch):
    from gcl_transcriber import pianist

    def candidate(note, _audio, **_kwargs):
        return [
            pianist.RearticulationCandidate(
                time=0.4, confidence=0.5, harmonic_rise=2.1, spectral_flux=0.5
            )
        ]

    monkeypatch.setattr(pianist, "detect_plucked_reattack_candidates", candidate)
    audio = np.sin(2 * np.pi * 440.0 * np.arange(22050) / 22050).astype(np.float32)
    melody = [
        NoteEvidence(69, 0.1, 0.35, role="melody"),
        NoteEvidence(69, 0.4, 0.7, role="melody"),
    ]
    bass = [
        NoteEvidence(69, 0.1, 0.35, role="bass"),
        NoteEvidence(69, 0.4, 0.7, role="bass"),
    ]

    melody_result = pianist._coalesce_unconfirmed_rearticulations(melody, audio)
    bass_result = pianist._coalesce_unconfirmed_rearticulations(bass, audio)

    assert len(melody_result) == 2
    assert len(bass_result) == 1



def test_basic_pitch_full_mix_and_its_stems_count_as_one_model_family():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        NoteEvidence,
        _independent_model_families,
        select_melodic_line,
    )

    def contribution(source):
        return EvidenceContribution(
            source=source, pitch=72, start=0.0, end=0.3,
            confidence=0.9, salience=0.9, velocity=80,
        )

    same_backend = NoteEvidence(
        72, 0.0, 0.3, confidence=0.72, salience=0.8,
        provenance=(
            contribution("basic_pitch"),
            contribution("vocal_lead"),
            contribution("instrumental_support"),
        ),
    )
    assert _independent_model_families(same_backend) == {"basic_pitch"}
    assert select_melodic_line([same_backend]) == []


def test_independent_primary_models_are_counted_separately():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        NoteEvidence,
        _independent_model_families,
    )

    note = NoteEvidence(
        60, 0.0, 0.3,
        provenance=(
            EvidenceContribution("yourmt3", 60, 0.0, 0.3, 0.8, 0.8, 80),
            EvidenceContribution("transkun", 60, 0.0, 0.3, 0.8, 0.8, 80),
            EvidenceContribution("instrumental_support", 60, 0.0, 0.3, 0.8, 0.8, 80),
        ),
    )

    assert _independent_model_families(note) == {"yourmt3", "transkun", "basic_pitch"}


def test_stem_attack_without_independent_model_confirmation_is_coalesced():
    from gcl_transcriber.pianist import EvidenceContribution, _coalesce_unconfirmed_rearticulations

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    first = (time >= 0.1) & (time < 0.36)
    gap = (time >= 0.36) & (time < 0.40)
    second = (time >= 0.40) & (time < 0.8)
    envelope[first] = 0.9 * np.exp(-(time[first] - 0.1) * 5.0)
    envelope[gap] = 0.025
    envelope[second] = 0.95 * np.exp(-(time[second] - 0.40) * 5.0)
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)

    def evidence(source, start, end):
        return EvidenceContribution(
            source, 69, start, end, 0.9, 0.9, 80
        )

    fragments = [
        NoteEvidence(
            69, 0.1, 0.35, confidence=0.76, salience=0.78, role="bass",
            provenance=(
                evidence("basic_pitch", 0.1, 0.35),
                evidence("instrumental_support", 0.1, 0.35),
            ),
        ),
        NoteEvidence(
            69, 0.4, 0.7, confidence=0.76, salience=0.78, role="bass",
            provenance=(
                evidence("basic_pitch", 0.4, 0.7),
                evidence("instrumental_support", 0.4, 0.7),
            ),
        ),
    ]

    merged = _coalesce_unconfirmed_rearticulations(fragments, audio, sample_rate=sample_rate)

    assert len(merged) == 1
    assert merged[0].start == 0.1
    assert merged[0].end == 0.7


def test_real_attack_needs_two_model_families_to_keep_same_pitch_boundary():
    from gcl_transcriber.pianist import EvidenceContribution, _coalesce_unconfirmed_rearticulations

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    envelope = np.zeros_like(time)
    first = (time >= 0.1) & (time < 0.36)
    gap = (time >= 0.36) & (time < 0.40)
    second = (time >= 0.40) & (time < 0.8)
    envelope[first] = 0.9 * np.exp(-(time[first] - 0.1) * 5.0)
    envelope[gap] = 0.025
    envelope[second] = 0.95 * np.exp(-(time[second] - 0.40) * 5.0)
    audio = (envelope * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)

    def evidence(source, start, end):
        return EvidenceContribution(source, 69, start, end, 0.9, 0.9, 80)

    fragments = [
        NoteEvidence(
            69, 0.1, 0.35, confidence=0.8, salience=0.8, role="bass",
            provenance=(
                evidence("yourmt3", 0.1, 0.35),
                evidence("basic_pitch", 0.1, 0.35),
            ),
        ),
        NoteEvidence(
            69, 0.4, 0.7, confidence=0.8, salience=0.8, role="bass",
            provenance=(
                evidence("yourmt3", 0.4, 0.7),
                evidence("basic_pitch", 0.4, 0.7),
            ),
        ),
    ]

    preserved = _coalesce_unconfirmed_rearticulations(fragments, audio, sample_rate=sample_rate)

    assert len(preserved) == 2


def test_rhythm_gate_matches_reference_connected_melody_duration():
    from gcl_transcriber.pianist import _prepare_rhythm_aware_gates

    beat = 60 / 122.5
    notes = [
        NoteEvidence(72, 0.0, 0.10, confidence=0.95, role="melody"),
        NoteEvidence(74, beat / 2, 0.65, confidence=0.95, role="melody"),
    ]

    prepared = _prepare_rhythm_aware_gates(notes, beat_seconds=beat)

    assert abs(prepared[0].end - beat * 0.55) < 0.01


def test_rhythm_gate_gives_left_hand_eighth_note_release_gap():
    from gcl_transcriber.pianist import _prepare_rhythm_aware_gates

    beat = 60 / 122.5
    notes = [
        NoteEvidence(48, 0.0, 0.10, confidence=0.95, role="bass"),
        NoteEvidence(52, beat, 0.70, confidence=0.95, role="bass"),
    ]

    prepared = _prepare_rhythm_aware_gates(notes, beat_seconds=beat)

    assert abs(prepared[0].end - (beat - 0.01)) < 0.01


def test_mixed_audio_decay_does_not_override_rhythm_note_off_when_disabled():
    from gcl_transcriber.pianist import refine_note_articulation

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    tone = np.sin(2 * np.pi * 440.0 * time).astype(np.float32)
    quick_release = tone.copy()
    quick_release[int(0.45 * sample_rate):] = 0.0
    note = [NoteEvidence(69, 0.1, 0.9, confidence=0.9, salience=0.9, role="melody")]

    refined = refine_note_articulation(
        note, mode="crisp", beat_seconds=0.5,
        audio_samples=quick_release, sample_rate=sample_rate,
        use_audio_release=False,
    )

    assert refined[0].end > 0.88


def test_ensemble_role_assignment_does_not_promote_weak_single_model_bass_leaks():
    from gcl_transcriber.pianist import EvidenceContribution, assign_piano_roles

    weak_low = NoteEvidence(
        36, 0.0, 0.3, confidence=0.60, salience=0.65,
        provenance=(EvidenceContribution("yourmt3", 36, 0.0, 0.3, 0.60, 0.65, 75),),
    )
    supported_low = NoteEvidence(
        43, 0.5, 0.8, confidence=0.80, salience=0.85,
        provenance=(
            EvidenceContribution("yourmt3", 43, 0.5, 0.8, 0.8, 0.85, 80),
            EvidenceContribution("transkun", 43, 0.5, 0.8, 0.8, 0.85, 78),
        ),
    )
    # Trigger the source-aware branch with an instrumental support event.
    stem_event = NoteEvidence(
        60, 1.0, 1.3, confidence=0.90, salience=0.90,
        provenance=(EvidenceContribution(
            "instrumental_support", 60, 1.0, 1.3, 0.9, 0.9, 80,
        ),),
    )

    tagged, _report = assign_piano_roles([weak_low, supported_low, stem_event])
    roles = {(note.pitch, note.start): note.role for note in tagged}

    assert roles[(36, 0.0)] != "bass"
    assert roles[(43, 0.5)] == "bass"



def test_articulation_keeps_same_pitch_notes_in_different_piano_roles_independent():
    from gcl_transcriber.pianist import refine_note_articulation

    notes = [
        NoteEvidence(60, 0.0, 0.8, confidence=0.9, role="melody"),
        NoteEvidence(60, 0.5, 0.9, confidence=0.9, role="bass"),
    ]

    refined = refine_note_articulation(notes, mode="crisp", beat_seconds=0.5)

    by_role = {note.role: note for note in refined}
    assert by_role["melody"].end == 0.8
    assert by_role["bass"].end == 0.9



def test_vocal_stem_retains_moderate_events_when_they_form_a_phrase():
    from gcl_transcriber.pianist import EvidenceContribution, select_melodic_line

    def vocal_note(pitch, start):
        provenance = (
            EvidenceContribution(
                "basic_pitch", pitch, start, start + 0.28, 0.62, 0.58, 78
            ),
            EvidenceContribution(
                "vocal_lead", pitch, start, start + 0.25, 0.38, 0.38, 72
            ),
        )
        return NoteEvidence(
            pitch, start, start + 0.27, confidence=0.60, salience=0.55,
            provenance=provenance,
        )

    phrase = [
        vocal_note(72, 0.0),
        vocal_note(74, 0.5),
        vocal_note(76, 1.0),
    ]
    # A loud isolated full-mix peak is not allowed to hijack the lead.
    isolated_peak = NoteEvidence(
        86, 0.25, 0.60, confidence=0.99, salience=0.99,
        provenance=(
            EvidenceContribution(
                "yourmt3", 86, 0.25, 0.60, 0.68, 0.96, 100
            ),
        ),
    )

    melody = select_melodic_line([*phrase, isolated_peak])

    assert [note.pitch for note in melody] == [72, 74, 76]



def test_core_voice_selection_can_disable_all_harmony_support():
    from gcl_transcriber.pianist import select_pianist_core_voices

    notes = [
        NoteEvidence(72, 0.0, 0.3, confidence=0.95, salience=0.9, role="melody"),
        NoteEvidence(43, 0.0, 0.4, confidence=0.95, salience=0.9, role="bass"),
        NoteEvidence(64, 0.0, 0.3, confidence=0.99, salience=0.99, role="harmony"),
        NoteEvidence(67, 0.0, 0.3, confidence=0.99, salience=0.99, role="inner_voice"),
    ]

    selected = select_pianist_core_voices(
        notes, max_support_notes_per_onset=0
    )

    assert [(note.pitch, note.role) for note in selected] == [
        (43, "bass"), (72, "melody")
    ]



def test_vocal_phrase_rearticulations_are_not_coalesced_without_clear_audio_attack():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        _coalesce_unconfirmed_rearticulations,
    )

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    # A smooth sustained tone intentionally has no fresh transient between
    # the three source-supported syllabic onsets.
    audio = (0.7 * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)

    notes = [
        NoteEvidence(
            69, start, start + 0.16, confidence=0.72, salience=0.68,
            role="melody",
            provenance=(EvidenceContribution(
                "vocal_lead", 69, start, start + 0.16, 0.72, 0.68, 76,
            ),),
        )
        for start in (0.10, 0.22, 0.34)
    ]

    result = _coalesce_unconfirmed_rearticulations(
        notes, audio, sample_rate=sample_rate
    )

    assert [(note.pitch, note.start) for note in result] == [
        (69, 0.10), (69, 0.22), (69, 0.34)
    ]

def test_vocal_phrase_rearticulations_survive_full_crisp_articulation_pass():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        refine_note_articulation,
    )

    sample_rate = 22050
    audio = np.zeros(sample_rate, dtype=np.float32)
    notes = [
        NoteEvidence(
            69, start, start + 0.16, confidence=0.72, salience=0.68,
            role="melody",
            provenance=(EvidenceContribution(
                "vocal_lead", 69, start, start + 0.16, 0.72, 0.68, 76,
            ),),
        )
        for start in (0.10, 0.22, 0.34)
    ]

    result = refine_note_articulation(
        notes,
        mode="crisp",
        beat_seconds=0.5,
        audio_samples=audio,
        sample_rate=sample_rate,
        use_audio_release=False,
    )

    assert [(note.pitch, note.start) for note in result] == [
        (69, 0.10), (69, 0.22), (69, 0.34)
    ]
    assert result[0].end < result[1].start
    assert result[1].end < result[2].start
    assert all(note.end - note.start >= 0.045 for note in result)

def test_vocal_supported_inner_voice_wins_sparse_support_slot():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        select_pianist_core_voices,
    )

    def evidence(source, pitch, confidence=0.8, salience=0.8):
        return EvidenceContribution(
            source, pitch, 0.01, 0.35, confidence, salience, 78
        )

    notes = [
        NoteEvidence(76, 0.0, 0.32, confidence=0.9, salience=0.9, role="melody"),
        NoteEvidence(43, 0.0, 0.40, confidence=0.9, salience=0.9, role="bass"),
        NoteEvidence(
            67, 0.01, 0.30, confidence=0.92, salience=0.92, role="inner_voice",
            provenance=(evidence("yourmt3", 67), evidence("transkun", 67)),
        ),
        NoteEvidence(
            71, 0.02, 0.31, confidence=0.72, salience=0.66, role="harmony",
            provenance=(
                evidence("basic_pitch", 71, 0.72, 0.66),
                evidence("vocal_lead", 71, 0.72, 0.66),
                evidence("yourmt3", 71, 0.72, 0.66),
            ),
        ),
    ]

    selected = select_pianist_core_voices(notes, max_support_notes_per_onset=1)

    assert {note.pitch for note in selected} == {43, 71, 76}
    assert 67 not in {note.pitch for note in selected}


def test_crisp_articulation_caps_long_left_hand_bass_gate():
    from gcl_transcriber.pianist import refine_note_articulation

    note = NoteEvidence(
        43, 0.0, 2.0, confidence=0.9, salience=0.9, role="bass"
    )

    result = refine_note_articulation(
        [note], mode="crisp", beat_seconds=0.5
    )

    assert len(result) == 1
    assert result[0].end - result[0].start <= 1.0


def test_crisp_articulation_caps_excessive_melody_gate_but_allows_a_hold():
    from gcl_transcriber.pianist import refine_note_articulation

    note = NoteEvidence(
        76, 0.0, 2.0, confidence=0.9, salience=0.9, role="melody"
    )

    result = refine_note_articulation(
        [note], mode="crisp", beat_seconds=0.5
    )

    assert len(result) == 1
    # 1.9 beats preserves natural holds while clipping multi-beat tails.
    assert result[0].end - result[0].start <= 0.95


def test_model_consensus_preserves_soft_same_pitch_melody_reattack_without_transient():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        _coalesce_unconfirmed_rearticulations,
        refine_note_articulation,
    )

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    # Smooth sustained tone: deliberately no detectable transient at 0.40s.
    audio = (0.7 * np.sin(2 * np.pi * 440.0 * time)).astype(np.float32)

    def contribution(source, start, end):
        return EvidenceContribution(
            source, 69, start, end, 0.82, 0.78, 82
        )

    notes = [
        NoteEvidence(
            69, 0.10, 0.48, confidence=0.82, salience=0.78, role="melody",
            provenance=(
                contribution("yourmt3", 0.10, 0.48),
                contribution("transkun", 0.10, 0.48),
            ),
        ),
        NoteEvidence(
            69, 0.40, 0.70, confidence=0.84, salience=0.80, role="melody",
            provenance=(
                contribution("yourmt3", 0.40, 0.70),
                contribution("basic_pitch", 0.40, 0.70),
            ),
        ),
    ]

    preserved = _coalesce_unconfirmed_rearticulations(
        notes, audio, sample_rate=sample_rate
    )
    articulated = refine_note_articulation(
        preserved,
        mode="crisp",
        beat_seconds=0.5,
        audio_samples=audio,
        sample_rate=sample_rate,
        use_audio_release=False,
    )

    assert [note.start for note in preserved] == [0.10, 0.40]
    assert len(articulated) == 2
    assert articulated[0].end <= 0.388
    assert articulated[1].start == 0.40

def test_crisp_articulation_preserves_natural_melody_hold_below_ceiling():
    from gcl_transcriber.pianist import refine_note_articulation

    note = NoteEvidence(
        76, 0.0, 0.8, confidence=0.9, salience=0.9, role="melody"
    )

    result = refine_note_articulation(
        [note], mode="crisp", beat_seconds=0.5
    )

    assert len(result) == 1
    assert result[0].end - result[0].start == pytest.approx(0.8)

def test_isolated_moderate_vocal_attack_can_anchor_melody():
    from gcl_transcriber.pianist import EvidenceContribution, select_melodic_line

    vocal = NoteEvidence(
        63, 1.0, 1.2, confidence=0.52, salience=0.50,
        provenance=(EvidenceContribution(
            "vocal_lead", 63, 1.0, 1.2, 0.61, 0.50, 74,
        ),),
    )

    assert select_melodic_line([vocal]) == [vocal]


def test_vocal_provenance_wins_close_melodic_competition():
    from gcl_transcriber.pianist import EvidenceContribution, select_melodic_line

    vocal = NoteEvidence(
        63, 1.0, 1.2, confidence=0.52, salience=0.50,
        provenance=(EvidenceContribution(
            "vocal_lead", 63, 1.0, 1.2, 0.61, 0.50, 74,
        ),),
    )
    instrumental = NoteEvidence(
        68, 1.01, 1.25, confidence=0.70, salience=0.79,
        provenance=(
            EvidenceContribution("yourmt3", 68, 1.01, 1.25, 0.68, 0.96, 90),
            EvidenceContribution("transkun", 68, 1.01, 1.25, 0.68, 0.98, 64),
        ),
    )

    melody = select_melodic_line([instrumental, vocal])

    assert len(melody) == 1
    assert melody[0].pitch == 63



def test_octave_fitting_merges_near_simultaneous_melody_support_unison():
    melody = NoteEvidence(60, 0.0, 0.35, confidence=0.9, role="melody")
    support = NoteEvidence(72, 0.006, 0.48, confidence=0.85, role="harmony")

    midi = arrange_as_piano(
        [melody, support],
        options=ArrangementOptions(fit_reference_register=True),
    )

    right = midi.instruments[0]
    assert len(right.notes) == 1
    assert right.notes[0].pitch == 72
    assert right.notes[0].start == pytest.approx(0.0)
    # Crisp articulation caps the longer source event before the merge.
    assert right.notes[0].end == pytest.approx(0.472)


def test_post_register_unison_merge_does_not_collapse_distinct_fast_retriggers():
    from gcl_transcriber.pianist import _merge_post_register_unison_collisions

    notes = [
        pretty_midi.Note(velocity=75, pitch=72, start=0.0, end=0.10),
        pretty_midi.Note(velocity=78, pitch=72, start=0.04, end=0.14),
    ]

    merged = _merge_post_register_unison_collisions(notes)

    assert len(merged) == 2
    assert [note.start for note in merged] == [0.0, 0.04]


def test_post_register_unison_merge_preserves_twenty_ms_repeated_attack():
    from gcl_transcriber.pianist import _merge_post_register_unison_collisions

    notes = [
        pretty_midi.Note(velocity=75, pitch=72, start=0.0, end=0.08),
        pretty_midi.Note(velocity=78, pitch=72, start=0.02, end=0.10),
    ]

    merged = _merge_post_register_unison_collisions(notes)

    assert len(merged) == 2
    assert [note.start for note in merged] == [0.0, 0.02]


def test_melodic_contour_resets_after_a_genuine_phrase_silence():
    from gcl_transcriber.pianist import NoteEvidence, select_melodic_line

    stronger_new_phrase_anchor = NoteEvidence(
        72, 0.0, 0.25, confidence=0.90, salience=0.90
    )
    slightly_weaker_same_register_anchor = NoteEvidence(
        60, 0.0, 0.25, confidence=0.85, salience=0.85
    )
    next_phrase = NoteEvidence(
        60, 2.20, 2.45, confidence=0.90, salience=0.90
    )

    selected = select_melodic_line(
        [
            stronger_new_phrase_anchor,
            slightly_weaker_same_register_anchor,
            next_phrase,
        ]
    )

    # A cross-phrase smoothness bonus must not pull the first phrase away
    # from its strongest evidence merely because the next phrase starts low.
    assert [note.pitch for note in selected] == [72, 60]


def test_melodic_contour_does_not_reset_while_a_note_is_sustained():
    from gcl_transcriber.pianist import NoteEvidence, select_melodic_line

    sustained = NoteEvidence(72, 0.0, 2.0, confidence=0.90, salience=0.90)
    following = NoteEvidence(74, 2.10, 2.35, confidence=0.90, salience=0.90)

    selected = select_melodic_line([sustained, following])

    assert selected == [sustained, following]


def test_melodic_phrase_gap_must_be_positive():
    from gcl_transcriber.pianist import NoteEvidence, select_melodic_line

    with pytest.raises(ValueError, match="phrase_gap"):
        select_melodic_line(
            [NoteEvidence(72, 0.0, 0.2)],
            phrase_gap=0.0,
        )


def test_earlier_sustained_note_bridges_intermediate_melodic_onsets():
    from gcl_transcriber.pianist import NoteEvidence, select_melodic_line

    sustained = NoteEvidence(72, 0.0, 3.0, confidence=0.90, salience=0.90)
    intermediate = NoteEvidence(74, 0.5, 0.75, confidence=0.90, salience=0.90)
    later = NoteEvidence(76, 2.0, 2.25, confidence=0.90, salience=0.90)

    selected = select_melodic_line([sustained, intermediate, later])

    assert selected == [sustained, intermediate, later]


def test_bass_reattack_is_preserved_when_two_primary_models_agree():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        _coalesce_unconfirmed_rearticulations,
    )

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    # A continuous tone deliberately has no clear transient at the second
    # onset. Independent model agreement is the evidence under test.
    audio = (
        0.5 * np.sin(2 * np.pi * 110.0 * time)
    ).astype(np.float32)

    def evidence(start, end):
        return (
            EvidenceContribution("yourmt3", 45, start, end, 0.8, 0.9, 78),
            EvidenceContribution("transkun", 45, start + 0.002, end, 0.8, 0.9, 76),
        )

    notes = [
        NoteEvidence(
            45, 0.1, 0.35, confidence=0.82, salience=0.9,
            provenance=evidence(0.1, 0.35), role="bass",
        ),
        NoteEvidence(
            45, 0.4, 0.7, confidence=0.82, salience=0.9,
            provenance=evidence(0.4, 0.7), role="bass",
        ),
    ]

    result = _coalesce_unconfirmed_rearticulations(
        notes, audio, sample_rate=sample_rate
    )

    assert len(result) == 2
    assert [note.start for note in result] == [0.1, 0.4]


def test_basic_pitch_stem_views_do_not_fake_independent_bass_reattack_votes():
    from gcl_transcriber.pianist import (
        EvidenceContribution,
        _coalesce_unconfirmed_rearticulations,
    )

    sample_rate = 22050
    time = np.arange(sample_rate) / sample_rate
    audio = (
        0.5 * np.sin(2 * np.pi * 110.0 * time)
    ).astype(np.float32)

    def evidence(start, end):
        return (
            EvidenceContribution("basic_pitch", 45, start, end, 0.8, 0.9, 78),
            EvidenceContribution("instrumental_support", 45, start, end, 0.8, 0.9, 76),
        )

    notes = [
        NoteEvidence(
            45, 0.1, 0.35, confidence=0.82, salience=0.9,
            provenance=evidence(0.1, 0.35), role="bass",
        ),
        NoteEvidence(
            45, 0.4, 0.7, confidence=0.82, salience=0.9,
            provenance=evidence(0.4, 0.7), role="bass",
        ),
    ]

    result = _coalesce_unconfirmed_rearticulations(
        notes, audio, sample_rate=sample_rate
    )

    assert len(result) == 1
    assert result[0].start == 0.1
    assert result[0].end == 0.7
