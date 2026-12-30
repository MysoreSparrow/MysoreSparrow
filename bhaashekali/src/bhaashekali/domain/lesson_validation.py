"""Code-level lesson checks (MASTER_BRIEF §5.3, §12.1, Appendix G1).

These verify shape, anchors and answer-key hygiene. They cannot establish that the
French or Kannada is correct; that needs a reviewer.
"""

import re
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from bhaashekali.domain.lessons import (
    ANSWER_REQUIRED,
    ContentOrigin,
    GradingPolicy,
    LearnerStep,
    LessonDraft,
    StepType,
    normalise_answer,
)
from bhaashekali.domain.sources import SourceSegment, SourceVersion

# Shorter normalised answers (e.g. "a") would match inside ordinary words.
_MIN_LEAK_LENGTH = 3
_BLANK = re.compile(r"_{3,}")
_CLOZE_CONTEXT_WORDS = 2
_NEVER_SHOWN_ELSEWHERE = frozenset({StepType.INDEPENDENT_PRODUCTION, StepType.SWISS_TRANSFER})


class LessonIssueCode(StrEnum):
    DUPLICATE_STEP_ID = "duplicate_step_id"
    STEP_ORDER = "step_order"
    MISSING_ANSWER = "missing_answer"
    UNEXPECTED_ANSWER = "unexpected_answer"
    MISSING_SOURCE_REF = "missing_source_ref"
    BAD_SOURCE_REF = "bad_source_ref"
    NO_SOURCE_LINK = "no_source_link"
    NO_TRANSFER_STEP = "no_transfer_step"
    ANSWER_LEAK = "answer_leak"
    CLOZE_KEY_MISMATCH = "cloze_key_mismatch"
    EXACT_WITHOUT_BLANK = "exact_without_blank"
    MISSING_HINT = "missing_hint"
    HINT_REVEALS_ANSWER = "hint_reveals_answer"
    CROSS_STEP_LEAK = "cross_step_leak"
    TOO_MANY_REVIEW_CANDIDATES = "too_many_review_candidates"
    REVIEW_PROMPT_REVEALS_TARGET = "review_prompt_reveals_target"


class LessonIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: LessonIssueCode
    step_id: str | None
    message: str


def _contains(haystack: str, needle: str) -> bool:
    """Whole-word containment on normalised text."""
    normalised_needle = normalise_answer(needle)
    if len(normalised_needle) < _MIN_LEAK_LENGTH:
        return False
    return f" {normalised_needle} " in f" {normalise_answer(haystack)} "


def _cloze_key_restores_source(
    texts: Sequence[str], expected: str, source_text: str
) -> bool | None:
    """For a fill-in-the-blank, filling the blank with the key must reproduce the source text.

    Looks at the words next to the blank (text after a ':' is the sentence itself, the part
    before is an instruction). Returns None when there is no blank to check.
    """
    source = f" {normalise_answer(source_text)} "
    checked = False
    for text in texts:
        match = _BLANK.search(text)
        if match is None:
            continue
        checked = True
        before = normalise_answer(text[: match.start()].rsplit(":", 1)[-1]).split()
        after = normalise_answer(text[match.end() :]).split()
        words = [
            *before[-_CLOZE_CONTEXT_WORDS:],
            *normalise_answer(expected).split(),
            *after[:_CLOZE_CONTEXT_WORDS],
        ]
        if f" {' '.join(words)} " in source:
            return True
    return False if checked else None


def _visible_texts(step: LearnerStep) -> list[str]:
    texts = [step.prompt]
    if step.context_text:
        texts.append(step.context_text)
    if step.explanation:
        texts.append(step.explanation)
    texts.extend(help_text.text for help_text in step.help)
    return texts


def validate_draft(
    draft: LessonDraft,
    version: SourceVersion,
    segments: Sequence[SourceSegment],
    *,
    max_review_candidates: int,
) -> list[LessonIssue]:
    issues: list[LessonIssue] = []

    def add(code: LessonIssueCode, step_id: str | None, message: str) -> None:
        issues.append(LessonIssue(code=code, step_id=step_id, message=message))

    by_id = {segment.id: segment for segment in segments if segment.version_id == version.id}

    ids = [step.id for step in draft.steps]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        add(LessonIssueCode.DUPLICATE_STEP_ID, duplicate, "step id used more than once")
    if [step.position for step in draft.steps] != list(range(1, len(draft.steps) + 1)):
        add(LessonIssueCode.STEP_ORDER, None, "step positions must run 1..n in order")

    for step in draft.steps:
        learner = step.learner

        if step.type in ANSWER_REQUIRED and step.answer is None:
            add(LessonIssueCode.MISSING_ANSWER, step.id, f"{step.type.value} needs an answer key")
        if step.type not in ANSWER_REQUIRED and step.answer is not None:
            add(LessonIssueCode.UNEXPECTED_ANSWER, step.id, f"{step.type.value} takes no answer")

        if learner.origin is ContentOrigin.SOURCE_DERIVED and not learner.source_refs:
            add(LessonIssueCode.MISSING_SOURCE_REF, step.id, "source-derived step has no anchor")
        for ref in learner.source_refs:
            segment = by_id.get(ref.segment_id)
            if segment is None:
                add(LessonIssueCode.BAD_SOURCE_REF, step.id, f"unknown segment {ref.segment_id}")
            elif not (
                segment.start_offset <= ref.start_offset
                and ref.end_offset <= segment.end_offset
                and ref.end_offset <= len(version.confirmed_text)
            ):
                add(LessonIssueCode.BAD_SOURCE_REF, step.id, "offsets outside the segment")

        if step.answer is not None:
            secrets = [step.answer.expected, *step.answer.accepted_alternatives]
            for text in _visible_texts(learner):
                if any(_contains(text, secret) for secret in secrets):
                    add(LessonIssueCode.ANSWER_LEAK, step.id, "answer appears in learner text")
                    break
            has_blank = any(
                _BLANK.search(text)
                for text in [
                    learner.prompt,
                    *([learner.context_text] if learner.context_text else []),
                ]
            )
            if step.answer.grading_policy is GradingPolicy.EXACT and not has_blank:
                add(
                    LessonIssueCode.EXACT_WITHOUT_BLANK,
                    step.id,
                    "exact grading only fits a fill-in-the-blank answer",
                )
            if not step.hints:
                add(LessonIssueCode.MISSING_HINT, step.id, "an answer step needs at least one hint")
            if learner.origin is ContentOrigin.SOURCE_DERIVED:
                restored = _cloze_key_restores_source(
                    [learner.prompt, *([learner.context_text] if learner.context_text else [])],
                    step.answer.expected,
                    version.confirmed_text,
                )
                if restored is False:
                    add(
                        LessonIssueCode.CLOZE_KEY_MISMATCH,
                        step.id,
                        "the answer key does not restore the source sentence when put in the blank",
                    )
            for hint in step.hints:
                if any(_contains(hint, secret) for secret in secrets):
                    add(LessonIssueCode.HINT_REVEALS_ANSWER, step.id, "a hint states the answer")
                    break

    # Production and transfer answers are never part of the shown passage, so they must not
    # appear in any other step either: the whole lesson travels in one payload.
    for step in draft.steps:
        if step.answer is None or step.type not in _NEVER_SHOWN_ELSEWHERE:
            continue
        secrets = [step.answer.expected, *step.answer.accepted_alternatives]
        for other in draft.steps:
            if other.id == step.id:
                continue
            if any(
                _contains(text, secret)
                for text in _visible_texts(other.learner)
                for secret in secrets
            ):
                add(
                    LessonIssueCode.CROSS_STEP_LEAK,
                    step.id,
                    f"answer appears in the text of step {other.position}",
                )
                break

    if not any(step.learner.origin is ContentOrigin.SOURCE_DERIVED for step in draft.steps):
        add(LessonIssueCode.NO_SOURCE_LINK, None, "no step is derived from the source")
    if not any(step.type is StepType.SWISS_TRANSFER for step in draft.steps):
        add(LessonIssueCode.NO_TRANSFER_STEP, None, "no Swiss-context transfer step")

    if len(draft.review_candidates) > max_review_candidates:
        add(
            LessonIssueCode.TOO_MANY_REVIEW_CANDIDATES,
            None,
            f"{len(draft.review_candidates)} candidates exceeds {max_review_candidates}",
        )
    for candidate in draft.review_candidates:
        if _contains(candidate.prompt, candidate.target):
            add(
                LessonIssueCode.REVIEW_PROMPT_REVEALS_TARGET,
                None,
                f"review prompt {candidate.id} shows its own answer",
            )

    return issues
