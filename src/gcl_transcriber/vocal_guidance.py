"""Vocal-informed recovery suggestions for ambiguous melodic note evidence.

The module uses conservative singing-line priors (tessitura, phrase continuity,
stepwise motion, scale and chord support). It only evaluates detected uncertain
note events; it never fills rests or silently edits source-derived notes.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .pianist import select_melodic_line


@dataclass(frozen=True)
class VocalNoteSuggestion:
    start: float
    end: float
    source_pitch: int
    suggested_pitch: int
    source_confidence: float
    score: float
    margin: float
    improvement: float
    velocity: int
    reasons: tuple[str, ...]
    applied: bool = False


@dataclass(frozen=True)
class VocalGuidanceReport:
    anchor_count: int
    inspected_candidates: int
    unresolved_candidates: int
    tessitura_low: int | None
    tessitura_high: int | None
    suggestions: tuple[VocalNoteSuggestion, ...]
    warnings: tuple[str, ...]
    preserved_passing_tones: int = 0
    preserved_chord_tones: int = 0
    preserved_ornaments: int = 0


@dataclass(frozen=True)
class _MelodicEvent:
    start: float
    end: float
    pitch: int
    confidence: float
    salience: float
    velocity: int


_PITCH_CLASSES = {
    "C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5,
    "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11,
}
_MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
_MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)
_CHORD_INTERVALS = {
    "major": (0, 4, 7),
    "minor": (0, 3, 7),
    "diminished": (0, 3, 6),
    "augmented": (0, 4, 8),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "dominant7": (0, 4, 7, 10),
    "major7": (0, 4, 7, 11),
    "minor7": (0, 3, 7, 10),
}


def _parse_scale(key: str | None) -> set[int] | None:
    if not key:
        return None
    parts = key.strip().split()
    if len(parts) != 2 or parts[0] not in _PITCH_CLASSES:
        return None
    if parts[1].lower() == "major":
        scale = _MAJOR_SCALE
    elif parts[1].lower() == "minor":
        scale = _MINOR_SCALE
    else:
        return None
    tonic = _PITCH_CLASSES[parts[0]]
    return {(tonic + interval) % 12 for interval in scale}



def _parse_tonic(key: str | None) -> int | None:
    if not key:
        return None
    parts = key.strip().split()
    if len(parts) != 2:
        return None
    return _PITCH_CLASSES.get(parts[0])


def _is_chord_tone(pitch: int, chord) -> bool:
    intervals = _CHORD_INTERVALS.get(str(getattr(chord, "quality", "")), ())
    root = int(getattr(chord, "root", -1))
    return bool(intervals) and (pitch - root) % 12 in intervals


def _classify_vocal_ornament(candidate, previous, following, chords, *, tonic):
    """Conservatively identify expressive non-chord-tone roles for preservation."""
    incoming = candidate.pitch - previous.pitch
    outgoing = following.pitch - candidate.pitch
    active = next((
        chord for chord in chords
        if float(chord.start) <= candidate.start < float(chord.end)
        and float(getattr(chord, "confidence", 0.0)) >= 0.68
        and float(getattr(chord, "margin", 0.0)) >= 0.02
    ), None)
    dissonant = active is not None and not _is_chord_tone(candidate.pitch, active)

    if (
        tonic is not None
        and candidate.pitch % 12 == (tonic - 1) % 12
        and following.pitch % 12 == tonic
        and outgoing == 1
    ):
        return "leading-tone"

    if (
        dissonant and abs(incoming) >= 3 and 0 < abs(outgoing) <= 2
        and incoming * outgoing < 0 and active is not None
        and _is_chord_tone(following.pitch, active)
    ):
        return "appoggiatura"

    if (
        dissonant and 0 < abs(incoming) <= 2 and abs(outgoing) >= 3
        and incoming * outgoing < 0
    ):
        return "escape-tone"

    future_chords = [
        chord for chord in chords
        if candidate.start < float(chord.start) <= candidate.end + 0.08
        and float(getattr(chord, "confidence", 0.0)) >= 0.68
        and float(getattr(chord, "margin", 0.0)) >= 0.02
        and _is_chord_tone(candidate.pitch, chord)
    ]
    if future_chords and (active is None or not _is_chord_tone(candidate.pitch, active)):
        return "anticipation"

    for new_chord in chords:
        change = float(new_chord.start)
        if not (
            candidate.start < change < candidate.end
            and float(getattr(new_chord, "confidence", 0.0)) >= 0.68
            and float(getattr(new_chord, "margin", 0.0)) >= 0.02
            and previous.pitch == candidate.pitch
            and not _is_chord_tone(candidate.pitch, new_chord)
            and abs(following.pitch - candidate.pitch) in (1, 2)
            and _is_chord_tone(following.pitch, new_chord)
        ):
            continue
        prior_chords = [
            chord for chord in chords
            if float(chord.start) < change
            and float(chord.end) >= candidate.start
            and _is_chord_tone(candidate.pitch, chord)
        ]
        if prior_chords:
            return "suspension"
    return None


def _percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * fraction)]


def _melodic_events(
    notes: Iterable,
    *,
    voice_low: int,
    voice_high: int,
    onset_tolerance_seconds: float,
    anchor_confidence: float,
    anchor_salience: float,
    candidate_min_confidence: float,
    candidate_max_confidence: float,
) -> tuple[list[_MelodicEvent], list[_MelodicEvent]]:
    ordered = sorted(
        (
            note for note in notes
            if voice_low <= int(getattr(note, "pitch", -1)) <= voice_high
            and float(getattr(note, "end", 0.0)) > float(getattr(note, "start", 0.0))
        ),
        key=lambda note: (float(note.start), int(note.pitch)),
    )
    groups: list[list] = []
    for note in ordered:
        if (
            not groups
            or float(note.start) - float(groups[-1][0].start) > onset_tolerance_seconds
        ):
            groups.append([note])
        else:
            groups[-1].append(note)

    reliable_candidates = []
    uncertain_candidates = []
    for group in groups:
        reliable = [
            note for note in group
            if float(getattr(note, "confidence", 1.0)) >= anchor_confidence
            and float(getattr(note, "salience", 1.0)) >= anchor_salience
        ]
        if reliable:
            reliable_candidates.extend(reliable)
            continue

        uncertain_candidates.extend(
            note for note in group
            if candidate_min_confidence
            <= float(getattr(note, "confidence", 1.0))
            <= candidate_max_confidence
            and float(getattr(note, "salience", 1.0)) >= 0.15
            and float(note.end) - float(note.start) >= 0.08
        )

    # Use phrase-level path selection for both reliable anchors and weak
    # candidates. This avoids treating a loud/high chord tone as the lead
    # merely because it wins one onset group in isolation.
    selected_anchors = select_melodic_line(
        reliable_candidates,
        minimum_pitch=voice_low,
        maximum_pitch=voice_high,
        onset_tolerance=onset_tolerance_seconds,
    )
    selected_uncertain = select_melodic_line(
        uncertain_candidates,
        minimum_pitch=voice_low,
        maximum_pitch=voice_high,
        onset_tolerance=onset_tolerance_seconds,
    )

    def to_event(note) -> _MelodicEvent:
        return _MelodicEvent(
            float(note.start),
            float(note.end),
            int(note.pitch),
            float(getattr(note, "confidence", 1.0)),
            float(getattr(note, "salience", 1.0)),
            int(getattr(note, "velocity", 72)),
        )

    anchors = [to_event(note) for note in selected_anchors]
    uncertain = [to_event(note) for note in selected_uncertain]
    return anchors, uncertain

def analyze_vocal_guidance(
    note_evidence: Iterable,
    *,
    key: str | None = None,
    key_confidence: float = 0.0,
    key_margin: float = 0.0,
    chord_segments: Iterable = (),
    voice_low: int = 48,
    voice_high: int = 88,
    onset_tolerance_seconds: float = 0.085,
    anchor_confidence: float = 0.76,
    candidate_min_confidence: float = 0.20,
    candidate_max_confidence: float = 0.72,
    maximum_anchor_gap_seconds: float = 2.0,
    minimum_score: float = 0.74,
    minimum_margin: float = 0.12,
) -> VocalGuidanceReport:
    """Suggest corrections only for weak detected melodic events between anchors.

    No note is proposed for a silent gap. Long gaps are treated as possible
    breaths/phrase boundaries and are deliberately left untouched.
    """
    if not 0 <= voice_low <= voice_high <= 127:
        raise ValueError("Invalid vocal register")
    if onset_tolerance_seconds < 0 or maximum_anchor_gap_seconds <= 0:
        raise ValueError("Invalid timing tolerance")
    if not 0 <= anchor_confidence <= 1:
        raise ValueError("anchor_confidence must be between 0 and 1")
    if not 0 <= candidate_min_confidence <= candidate_max_confidence <= 1:
        raise ValueError("Invalid uncertain-note confidence range")
    if not 0 <= minimum_score <= 1 or not 0 <= minimum_margin <= 1:
        raise ValueError("Suggestion thresholds must be between 0 and 1")
    if not 0 <= key_confidence <= 1 or key_margin < 0:
        raise ValueError("Invalid key evidence confidence")

    anchors, uncertain = _melodic_events(
        tuple(note_evidence),
        voice_low=voice_low,
        voice_high=voice_high,
        onset_tolerance_seconds=onset_tolerance_seconds,
        anchor_confidence=anchor_confidence,
        anchor_salience=0.45,
        candidate_min_confidence=candidate_min_confidence,
        candidate_max_confidence=candidate_max_confidence,
    )
    if len(anchors) < 2:
        return VocalGuidanceReport(
            len(anchors), len(uncertain), len(uncertain), None, None, (),
            (("Chưa có đủ hai nốt giai điệu đáng tin cậy để dùng ngữ điệu thanh nhạc "
              "làm điểm tựa; không tự điền nốt."),),
        )

    anchor_pitches = [event.pitch for event in anchors]
    if len(anchor_pitches) >= 4:
        tessitura_low = max(voice_low, _percentile(anchor_pitches, 0.10) - 5)
        tessitura_high = min(voice_high, _percentile(anchor_pitches, 0.90) + 5)
    else:
        tessitura_low = max(voice_low, min(anchor_pitches) - 5)
        tessitura_high = min(voice_high, max(anchor_pitches) + 5)
    if tessitura_high - tessitura_low < 12:
        center = round(sum(anchor_pitches) / len(anchor_pitches))
        tessitura_low = max(voice_low, center - 6)
        tessitura_high = min(voice_high, center + 6)

    scale_confident = bool(
        key and key_confidence >= 0.68 and key_margin >= 0.035
    )
    scale_pcs = _parse_scale(key) if scale_confident else None
    chords = tuple(chord_segments)
    suggestions: list[VocalNoteSuggestion] = []
    unresolved = 0
    preserved_passing_tones = 0
    preserved_chord_tones = 0
    preserved_ornaments = 0

    for candidate in uncertain:
        previous = next(
            (event for event in reversed(anchors) if event.start < candidate.start),
            None,
        )
        following = next(
            (event for event in anchors if event.start > candidate.start),
            None,
        )
        # A weak detected event is required; a long gap may be a singer's breath.
        if (
            previous is None or following is None
            or candidate.start - previous.start > maximum_anchor_gap_seconds
            or following.start - previous.start > maximum_anchor_gap_seconds
            or following.start - candidate.start > maximum_anchor_gap_seconds
        ):
            unresolved += 1
            continue

        active_chord = next(
            (
                chord for chord in chords
                if float(chord.start) <= candidate.start < float(chord.end)
                and float(getattr(chord, "confidence", 0.0)) >= 0.68
                and float(getattr(chord, "margin", 0.0)) >= 0.02
            ),
            None,
        )
        source_in_chord = False
        for chord in chords:
            overlaps_note = (
                float(chord.start) < candidate.end
                and float(chord.end) > candidate.start
            )
            chord_is_confident = (
                float(getattr(chord, "confidence", 0.0)) >= 0.68
                and float(getattr(chord, "margin", 0.0)) >= 0.02
            )
            if overlaps_note and chord_is_confident and _is_chord_tone(candidate.pitch, chord):
                source_in_chord = True
                break

        ornament_role = _classify_vocal_ornament(
            candidate, previous, following, chords,
            tonic=_parse_tonic(key) if scale_confident else None,
        )
        if ornament_role is not None:
            preserved_ornaments += 1
            unresolved += 1
            continue

        incoming = candidate.pitch - previous.pitch
        outgoing = following.pitch - candidate.pitch
        stepwise_passing = (
            incoming != 0
            and outgoing != 0
            and incoming * outgoing > 0
            and abs(incoming) <= 2
            and abs(outgoing) <= 2
        )
        neighbor_tone = (
            previous.pitch == following.pitch
            and 1 <= abs(candidate.pitch - previous.pitch) <= 2
        )
        # Passing/neighbor tones can be chromatic and need not belong to the
        # currently estimated chord. Protect their melodic role before judging
        # them by static key/chord fit. Also protect tones belonging to any
        # confident chord overlapping the note (anticipations/suspensions).
        if stepwise_passing or neighbor_tone:
            preserved_passing_tones += 1
            unresolved += 1
            continue
        if source_in_chord:
            preserved_chord_tones += 1
            unresolved += 1
            continue

        target_pitch = previous.pitch + (
            (following.pitch - previous.pitch)
            * (candidate.start - previous.start)
            / max(1e-6, following.start - previous.start)
        )
        low = max(voice_low, candidate.pitch - 2)
        high = min(voice_high, candidate.pitch + 2)
        candidate_pitches = [
            pitch for pitch in range(low, high + 1)
            if tessitura_low - 2 <= pitch <= tessitura_high + 2
        ]
        if candidate.pitch not in candidate_pitches:
            candidate_pitches.append(candidate.pitch)

        scored: list[tuple[float, int, tuple[str, ...]]] = []
        for pitch in candidate_pitches:
            scale_fit = (
                1.0 if pitch % 12 in scale_pcs else 0.0
            ) if scale_pcs is not None else 0.5

            chord_supported = False
            chord_fit = 0.5
            if active_chord is not None:
                intervals = _CHORD_INTERVALS.get(str(active_chord.quality), ())
                chord_supported = (
                    (pitch - int(active_chord.root)) % 12 in intervals
                )
                chord_fit = 1.0 if chord_supported else 0.25

            contour_fit = max(0.0, 1.0 - abs(pitch - target_pitch) / 8.0)
            left_motion = abs(pitch - previous.pitch)
            right_motion = abs(following.pitch - pitch)
            motion_fit = max(
                0.0, 1.0 - max(left_motion, right_motion) / 12.0
            )
            range_fit = 1.0 if tessitura_low <= pitch <= tessitura_high else 0.5
            proximity_fit = max(0.0, 1.0 - abs(pitch - candidate.pitch) / 4.0)
            score = (
                0.20 * scale_fit
                + 0.22 * chord_fit
                + 0.28 * contour_fit
                + 0.16 * motion_fit
                + 0.08 * range_fit
                + 0.06 * proximity_fit
            )

            reasons = []
            scale_supported = (
                scale_confident and pitch % 12 in (scale_pcs or set())
            )
            if scale_supported:
                reasons.append("phù hợp giọng nhạc có độ tin cậy cao")
            if chord_supported:
                reasons.append("được hợp âm tại thời điểm đó hỗ trợ")
            if contour_fit >= 0.80:
                reasons.append("nối đường nét giai điệu giữa hai nốt chắc chắn")
            if max(left_motion, right_motion) <= 5:
                reasons.append("di chuyển liền bậc phù hợp câu hát")
            if range_fit == 1.0:
                reasons.append("nằm trong vùng âm vực quan sát được")

            support_count = (
                int(bool(scale_supported))
                + int(chord_supported)
                + int(contour_fit >= 0.80)
                + int(motion_fit >= 0.70)
            )
            harmonic_support = bool(scale_supported or chord_supported)
            melodic_support = contour_fit >= 0.80 and motion_fit >= 0.70
            if support_count >= 2 and (harmonic_support or melodic_support):
                scored.append((score, pitch, tuple(reasons)))

        if not scored:
            unresolved += 1
            continue
        scored.sort(
            key=lambda item: (item[0], -abs(item[1] - candidate.pitch)),
            reverse=True,
        )
        best = scored[0]
        if best[1] == candidate.pitch:
            unresolved += 1
            continue
        original = next(
            (item for item in scored if item[1] == candidate.pitch), None
        )
        original_score = original[0] if original else 0.0
        runner_up_score = scored[1][0] if len(scored) > 1 else 0.0
        margin = best[0] - runner_up_score
        improvement = best[0] - original_score
        if (
            best[0] < minimum_score
            or margin < minimum_margin
            or improvement < minimum_margin
        ):
            unresolved += 1
            continue

        reasons = (
            *best[2],
            "nốt thay thế chỉ áp dụng khi khớp nốt đầu ra; cao độ gốc lưu trong báo cáo",
        )
        suggestions.append(VocalNoteSuggestion(
            start=candidate.start,
            end=candidate.end,
            source_pitch=candidate.pitch,
            suggested_pitch=best[1],
            source_confidence=candidate.confidence,
            score=float(best[0]),
            margin=float(margin),
            improvement=float(improvement),
            velocity=max(1, min(127, candidate.velocity)),
            reasons=reasons,
        ))

    warnings = [
        ("Thanh nhạc v1 chỉ đánh giá nốt yếu đã được mô hình phát hiện; không tự lấp khoảng nghỉ "
         "vì đó có thể là chỗ lấy hơi hoặc ngắt câu."),
        "Âm vực được ước lượng từ các nốt giai điệu chắc chắn, không suy đoán giới tính hay loại giọng.",
        "Điểm phù hợp là heuristic, không phải xác suất; mọi hiệu chỉnh đều được ghi rõ cao độ gốc và cao độ đích.",
    ]
    if preserved_ornaments:
        warnings.append(
            f"Đã bảo vệ {preserved_ornaments} nốt trang trí/phi hợp âm có vai trò câu nhạc rõ ràng."
        )
    if not suggestions:
        warnings.append(
            "Không có vị trí mơ hồ nào đủ bằng chứng độc lập để đề xuất thay thế."
        )
    return VocalGuidanceReport(
        anchor_count=len(anchors),
        inspected_candidates=len(uncertain),
        unresolved_candidates=unresolved,
        tessitura_low=tessitura_low,
        tessitura_high=tessitura_high,
        suggestions=tuple(suggestions),
        warnings=tuple(warnings),
        preserved_passing_tones=preserved_passing_tones,
        preserved_chord_tones=preserved_chord_tones,
        preserved_ornaments=preserved_ornaments,
    )
