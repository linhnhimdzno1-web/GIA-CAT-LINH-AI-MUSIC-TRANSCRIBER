"""Evidence-aware pianist voice-leading and piano-playability diagnostics.

This analyzer evaluates source-derived note evidence. It never rewrites notes,
adds accompaniment, or treats conventional counterpoint rules as universal.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise


@dataclass(frozen=True)
class PianoVoicingEvent:
    start: float
    end: float
    pitches: tuple[int, ...]
    confidence: float


@dataclass(frozen=True)
class VoiceLeadingTransition:
    from_time: float
    to_time: float
    voice_motion: tuple[int, ...]
    matched_voices: int
    mean_motion: float
    max_motion: int


@dataclass(frozen=True)
class PianoPlayabilityIssue:
    code: str
    severity: str
    start: float
    end: float
    pitches: tuple[int, ...]
    message: str


@dataclass(frozen=True)
class VoiceLeadingReport:
    voicing_events: tuple[PianoVoicingEvent, ...]
    transitions: tuple[VoiceLeadingTransition, ...]
    issues: tuple[PianoPlayabilityIssue, ...]
    max_voice_leap: int
    mean_voice_motion: float
    warnings: tuple[str, ...]


def _collect_voicing_events(
    note_evidence: Iterable,
    *,
    onset_tolerance_seconds: float,
    minimum_confidence: float,
) -> tuple[PianoVoicingEvent, ...]:
    ordered = sorted(
        (
            note for note in note_evidence
            if float(getattr(note, "end", 0.0)) > float(getattr(note, "start", 0.0))
            and 0 <= int(getattr(note, "pitch", -1)) <= 127
            and float(getattr(note, "confidence", 1.0)) >= minimum_confidence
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

    events: list[PianoVoicingEvent] = []
    for group in groups:
        pitches = tuple(sorted({int(note.pitch) for note in group}))
        if len(pitches) < 2:
            continue
        events.append(PianoVoicingEvent(
            start=min(float(note.start) for note in group),
            end=max(float(note.end) for note in group),
            pitches=pitches,
            confidence=sum(
                float(getattr(note, "confidence", 1.0)) for note in group
            ) / len(group),
        ))
    return tuple(events)


def _align_sorted_voices(
    previous: tuple[int, ...],
    current: tuple[int, ...],
    *,
    unmatched_voice_cost: float = 9.0,
) -> tuple[tuple[int, int], ...]:
    """Monotonic sequence alignment that permits voices to enter or leave."""
    rows, columns = len(previous), len(current)
    costs = [[0.0] * (columns + 1) for _ in range(rows + 1)]
    actions = [[""] * (columns + 1) for _ in range(rows + 1)]
    for row in range(1, rows + 1):
        costs[row][0] = row * unmatched_voice_cost
        actions[row][0] = "drop"
    for column in range(1, columns + 1):
        costs[0][column] = column * unmatched_voice_cost
        actions[0][column] = "add"

    for row in range(1, rows + 1):
        for column in range(1, columns + 1):
            choices = (
                (
                    costs[row - 1][column - 1]
                    + abs(previous[row - 1] - current[column - 1]),
                    "match",
                ),
                (costs[row - 1][column] + unmatched_voice_cost, "drop"),
                (costs[row][column - 1] + unmatched_voice_cost, "add"),
            )
            costs[row][column], actions[row][column] = min(
                choices, key=lambda choice: choice[0]
            )

    pairs: list[tuple[int, int]] = []
    row, column = rows, columns
    while row or column:
        action = actions[row][column]
        if action == "match":
            pairs.append((previous[row - 1], current[column - 1]))
            row -= 1
            column -= 1
        elif action == "drop":
            row -= 1
        elif action == "add":
            column -= 1
        else:
            break
    pairs.reverse()
    return tuple(pairs)


def analyze_voice_leading(
    note_evidence: Iterable,
    *,
    onset_tolerance_seconds: float = 0.09,
    transition_gap_seconds: float = 4.0,
    minimum_confidence: float = 0.35,
) -> VoiceLeadingReport:
    """Evaluate chord spacing, low-register clarity and motion between voicings.

    Results are advisory diagnostics. Parallel fifths/octaves are reported as
    observations rather than errors because their acceptability depends on style.
    """
    if onset_tolerance_seconds < 0:
        raise ValueError("onset_tolerance_seconds must not be negative")
    if transition_gap_seconds <= 0:
        raise ValueError("transition_gap_seconds must be positive")
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be between 0 and 1")

    events = _collect_voicing_events(
        note_evidence,
        onset_tolerance_seconds=onset_tolerance_seconds,
        minimum_confidence=minimum_confidence,
    )
    issues: list[PianoPlayabilityIssue] = []

    for event in events:
        pitches = event.pitches
        span = pitches[-1] - pitches[0]
        low_notes = tuple(pitch for pitch in pitches if pitch <= 48)
        if len(pitches) >= 3 and span > 24:
            issues.append(PianoPlayabilityIssue(
                "wide_voicing", "warning", event.start, event.end, pitches,
                "Hợp âm trải rộng hơn hai quãng tám; cân nhắc chia bè cho hai tay "
                "thay vì ép thành một thế tay.",
            ))
        if len(pitches) >= 5 and span <= 12:
            issues.append(PianoPlayabilityIssue(
                "dense_cluster", "warning", event.start, event.end, pitches,
                "Nhiều nốt tập trung trong một vùng hẹp; cần nghe lại để tránh "
                "chồng âm hoặc nốt bồi do mô hình nhận nhầm.",
            ))
        if len(low_notes) >= 3 and low_notes[-1] - low_notes[0] <= 7:
            issues.append(PianoPlayabilityIssue(
                "muddy_bass_cluster", "warning", event.start, event.end, low_notes,
                "Có cụm từ ba nốt trở lên trong vùng trầm hẹp; thế bass này có thể "
                "bị đục khi chơi piano.",
            ))

    transitions: list[VoiceLeadingTransition] = []
    all_motion: list[int] = []
    for previous, current in pairwise(events):
        if current.start - previous.start > transition_gap_seconds:
            continue
        pairs = _align_sorted_voices(previous.pitches, current.pitches)
        motion = tuple(abs(new - old) for old, new in pairs)
        if not motion:
            continue
        all_motion.extend(motion)
        transitions.append(VoiceLeadingTransition(
            from_time=previous.start,
            to_time=current.start,
            voice_motion=motion,
            matched_voices=len(motion),
            mean_motion=sum(motion) / len(motion),
            max_motion=max(motion),
        ))
        if max(motion) > 12:
            issues.append(PianoPlayabilityIssue(
                "large_voice_leap", "high", previous.start, current.start,
                tuple(current.pitches),
                f"Có bè cần nhảy {max(motion)} bán cung giữa hai thế hợp âm; "
                "hãy nghe lại hoặc thử đổi vị trí bè.",
            ))
        elif max(motion) > 7:
            issues.append(PianoPlayabilityIssue(
                "wide_voice_motion", "warning", previous.start, current.start,
                tuple(current.pitches),
                f"Ít nhất một bè di chuyển {max(motion)} bán cung; có thể thử "
                "đảo thế hợp âm để nối bè mượt hơn.",
            ))

        # Report parallel perfect intervals as context, not a blanket prohibition.
        matched = pairs
        parallel_found = False
        for first_index in range(len(matched)):
            for second_index in range(first_index + 1, len(matched)):
                old_a, new_a = matched[first_index]
                old_b, new_b = matched[second_index]
                move_a, move_b = new_a - old_a, new_b - old_b
                before = abs(old_b - old_a) % 12
                after = abs(new_b - new_a) % 12
                if (
                    move_a * move_b > 0
                    and before in (0, 7)
                    and after == before
                ):
                    parallel_found = True
                    break
            if parallel_found:
                break
        if parallel_found:
            issues.append(PianoPlayabilityIssue(
                "parallel_perfect_interval", "info", previous.start, current.start,
                tuple(current.pitches),
                "Có cặp bè cùng hướng giữ quãng 5/8; đây là thông tin tham khảo, "
                "không mặc nhiên là lỗi trong pop, rock hoặc nhạc đệm.",
            ))

    severity_rank = {"high": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda issue: (
        severity_rank.get(issue.severity, 3), issue.start, issue.code
    ))
    warnings = []
    if not events:
        warnings.append(
            "Chưa có đủ nốt đồng thời với độ tin cậy phù hợp để đánh giá nối bè piano."
        )
    elif not transitions:
        warnings.append(
            "Có thế hợp âm nhưng chưa đủ cặp chuyển tiếp gần nhau để đánh giá voice leading."
        )
    return VoiceLeadingReport(
        voicing_events=events,
        transitions=tuple(transitions),
        issues=tuple(issues),
        max_voice_leap=max(all_motion, default=0),
        mean_voice_motion=(
            sum(all_motion) / len(all_motion) if all_motion else 0.0
        ),
        warnings=tuple(warnings),
    )
