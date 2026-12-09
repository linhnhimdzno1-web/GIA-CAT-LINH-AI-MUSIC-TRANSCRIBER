"""Build a conservative pianist MIDI from the source-aware Dettato result."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pretty_midi  # noqa: E402

from gcl_transcriber.pianist_arrangement import (  # noqa: E402
    ChordHypothesis,
    arrange_source_aware_midi,
    estimate_audio_tempo,
)
from gcl_transcriber.pianist_expression import apply_musical_dynamics  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--input-midi", type=Path, required=True)
    parser.add_argument("--harmony-audio", type=Path)
    parser.add_argument("--output-midi", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    for path in (args.audio, args.input_midi):
        if not path.is_file():
            raise FileNotFoundError(path)
    tempo, tempo_source = estimate_audio_tempo(str(args.audio))
    source = pretty_midi.PrettyMIDI(str(args.input_midi))
    chord_hypotheses = []
    theory_report = None
    if args.harmony_audio:
        if not args.harmony_audio.is_file():
            raise FileNotFoundError(args.harmony_audio)
        import librosa
        samples, sample_rate = librosa.load(
            str(args.harmony_audio), sr=22050, mono=True
        )
        from gcl_transcriber.music_theory import analyze_music_theory
        bass_note_evidence = [
            note
            for track in source.instruments
            if not track.is_drum and "bass" in track.name.casefold()
            for note in track.notes
        ]
        theory_report = analyze_music_theory(
            samples, sample_rate, note_evidence=bass_note_evidence,
            window_seconds=1.0
        )
        chord_hypotheses = [
            ChordHypothesis(
                start=chord.start,
                end=chord.end,
                root=chord.root,
                quality=chord.quality,
                score=chord.confidence,
                margin=chord.margin,
            )
            for chord in theory_report.chords
        ]
    arranged, report = arrange_source_aware_midi(
        source,
        tempo_bpm=tempo,
        tempo_source=tempo_source,
        chord_hypotheses=chord_hypotheses,
    )
    # Beat locations sharpen MIDI attack velocity. Pitch and note timing remain
    # untouched by this dynamics pass; note-off articulation was set by the
    # source-aware arranger using tempo-relative gate lengths.
    import librosa
    rhythm_audio, rhythm_sr = librosa.load(str(args.audio), sr=22050, mono=True)
    _, beat_times = librosa.beat.beat_track(
        y=rhythm_audio, sr=rhythm_sr, units="time", trim=False
    )
    dynamics_report = apply_musical_dynamics(arranged, beat_times)

    args.output_midi.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    arranged.write(str(args.output_midi))
    payload = asdict(report)
    payload.update({
        "input_midi": str(args.input_midi),
        "output_midi": str(args.output_midi),
        "policy": {
            "vocal_stem_is_primary_melody": True,
            "instrumental_bass_is_left_hand": True,
            "piano_epiano_guitar_synth_high_register_notes_omitted": True,
            "low_register_keyboard_notes_may_support_left_hand_bass": True,
            "drum_tracks_ignored": True,
            "only_melody_and_bass_tracks_exported": True,
            "chord_hypotheses_analysis_only": True,
            "inferred_notes_added": False,
            "source_velocity_preserved": False,
            "velocity_shaped_from_detected_beats_and_phrase_gaps": True,
            "firm_attack_baseline_velocity_lift": 2,
            "downbeat_velocity_accent": 6,
            "secondary_beat_velocity_accent": 3,
            "tempo_aware_crisp_articulation": True,
            "right_hand_gate_ratio": 0.78,
            "left_hand_gate_ratio": 0.86,
            "release_gap_seconds": 0.018,
            "source_pitch_and_onset_preserved": True,
            "note_off_shortened_for_detached_articulation": True,
            "tempo_estimated_from_audio_not_midi_default": True,
        },
        "performance_dynamics": asdict(dynamics_report),
        "audio_harmony_analysis": ({
            "key": theory_report.key,
            "key_score": theory_report.key_confidence,
            "key_margin": theory_report.key_margin,
            "chord_hypotheses": [
                {
                    "start": chord.start,
                    "end": chord.end,
                    "name": chord.chord,
                    "score": chord.confidence,
                    "margin": chord.margin,
                    "alternatives": list(chord.alternatives),
                }
                for chord in theory_report.chords
            ],
            "warnings": list(theory_report.warnings),
        } if theory_report else None),
        "note": (
            "Focused two-track pianist reduction with crisp, tempo-aware note releases. "
            "Only the coherent vocal melody and bass line are exported. Accompaniment "
            "and inferred chord backing are omitted; chord analysis guides note choice "
            "but does not create backing notes. Pitch and onset are preserved; long "
            "note-offs are shortened for a clear detached piano attack. Review by "
            "listening before release."
        ),
    })
    args.report.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
