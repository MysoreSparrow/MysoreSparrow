"""Lesson contract (MASTER_BRIEF §5.5, Appendix G1).

Every step has two physically separate parts: `learner` (what the browser may see) and
the server-only `answer` and `hints`. Learner payloads are built from the `learner`
part alone, so an answer key cannot leak by serialising the wrong object.
A valid structure does not establish linguistic correctness.
"""

import unicodedata
from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from bhaashekali.domain.contracts import Language


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StepType(StrEnum):
    EXPLANATION = "explanation"
    COMPREHENSION_CHECK = "comprehension_check"
    GUIDED_PRACTICE = "guided_practice"
    INDEPENDENT_PRODUCTION = "independent_production"
    SWISS_TRANSFER = "swiss_transfer"
    REVIEW_CANDIDATE = "review_candidate"


# Step types that ask the learner to answer, and therefore need a server-side key.
ANSWER_REQUIRED = frozenset(
    {
        StepType.COMPREHENSION_CHECK,
        StepType.GUIDED_PRACTICE,
        StepType.INDEPENDENT_PRODUCTION,
        StepType.SWISS_TRANSFER,
    }
)


class ContentOrigin(StrEnum):
    """Keeps the teacher's content, adapted explanations and generated examples distinct."""

    SOURCE_DERIVED = "source_derived"
    ADAPTED_EXPLANATION = "adapted_explanation"
    REVIEWED_CARD = "reviewed_card"
    GENERATED_ADDITION = "generated_addition"


class ReviewStatus(StrEnum):
    REVIEWED = "reviewed"
    PROVISIONAL = "provisional"  # generated or unreviewed; shown as such


class GradingPolicy(StrEnum):
    EXACT = "exact"
    ACCEPTED_ALTERNATIVES = "accepted_alternatives"
    RUBRIC = "rubric"  # open production; needs a rubric grader, not string matching


class LessonStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    NEEDS_REVIEW = "needs_review"
    STALE = "stale"  # the source text was corrected after this lesson was built


class DifficultyHint(StrEnum):
    """Describes the task, never certifies proficiency."""

    A1_TASK = "a1_task"
    A2_TASK = "a2_task"


# Typographic apostrophes (U+2018, U+2019) match the plain one a keyboard types.
# Written with chr() so the invisible-looking characters survive any editor.
_APOSTROPHES = str.maketrans({chr(0x2018): "'", chr(0x2019): "'"})


def normalise_answer(text: str) -> str:
    """Case, punctuation and spacing are ignored; accents and Kannada signs are kept.

    Letters (L*), marks (M*, which include Kannada vowel signs) and numbers (N*) survive.
    Punctuation, including hyphens and underscores, becomes a space.
    """
    text = unicodedata.normalize("NFC", text).casefold().translate(_APOSTROPHES)
    kept = "".join(ch if unicodedata.category(ch)[0] in "LMN" or ch == "'" else " " for ch in text)
    return " ".join(kept.split())


class HelpText(_Model):
    language: Language
    text: str = Field(min_length=1)
    review_status: ReviewStatus


class SourceReference(_Model):
    """Segment ID plus absolute offsets into that source version's confirmed text."""

    segment_id: str = Field(min_length=1)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_offset <= self.start_offset:
            raise ValueError("end_offset must be greater than start_offset")
        return self


class AnswerKey(_Model):
    """Server-only. Never part of a learner payload before reveal."""

    expected: str = Field(min_length=1)
    accepted_alternatives: tuple[str, ...] = ()
    grading_policy: GradingPolicy
    rubric: tuple[str, ...] = ()
    rationale: str = Field(min_length=1)
    reveal_help: tuple[HelpText, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if not normalise_answer(self.expected):
            raise ValueError("expected answer is blank")
        if self.grading_policy is GradingPolicy.RUBRIC and not self.rubric:
            raise ValueError("rubric grading needs rubric criteria")
        if self.grading_policy is GradingPolicy.EXACT and self.accepted_alternatives:
            raise ValueError("exact grading takes no alternatives")
        return self

    def matches(self, answer: str) -> bool:
        """Deterministic check for exact and alternatives policies only."""
        if self.grading_policy is GradingPolicy.RUBRIC:
            raise ValueError("rubric answers need a rubric grader, not string matching")
        candidates = {normalise_answer(self.expected)}
        if self.grading_policy is GradingPolicy.ACCEPTED_ALTERNATIVES:
            candidates |= {normalise_answer(alt) for alt in self.accepted_alternatives}
        return normalise_answer(answer) in candidates


class LearnerStep(_Model):
    """Everything a learner may see before answering. Has no answer or hint text."""

    id: str = Field(min_length=1)
    position: int = Field(ge=1)
    type: StepType
    origin: ContentOrigin
    prompt: str = Field(min_length=1)
    context_text: str | None = None
    explanation: str | None = None
    help: tuple[HelpText, ...] = ()
    hint_count: int = Field(default=0, ge=0)
    requires_answer: bool = False
    source_refs: tuple[SourceReference, ...] = ()


class LessonStep(_Model):
    learner: LearnerStep
    answer: AnswerKey | None = None
    hints: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _learner_part_matches_server_part(self) -> Self:
        if self.learner.hint_count != len(self.hints):
            raise ValueError("hint_count must equal the number of hints")
        if self.learner.requires_answer != (self.answer is not None):
            raise ValueError("requires_answer must match whether an answer key exists")
        return self

    @property
    def id(self) -> str:
        return self.learner.id

    @property
    def position(self) -> int:
        return self.learner.position

    @property
    def type(self) -> StepType:
        return self.learner.type


class ReviewCandidate(_Model):
    id: str = Field(min_length=1)
    skill_id: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    target: str = Field(min_length=1)
    accepted_alternatives: tuple[str, ...] = ()


class LessonDraft(_Model):
    """What a lesson builder returns, before the service assigns identity and status."""

    objective: str = Field(min_length=1, max_length=300)
    prerequisites: tuple[str, ...] = ()
    difficulty_hint: DifficultyHint
    steps: tuple[LessonStep, ...] = Field(min_length=1)
    review_candidates: tuple[ReviewCandidate, ...] = ()
    builder: str = Field(min_length=1, max_length=64)

    @field_validator("objective")
    @classmethod
    def _objective_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("objective must not be blank")
        return value.strip()


class LearnerLesson(_Model):
    id: str
    objective: str
    prerequisites: tuple[str, ...]
    difficulty_hint: DifficultyHint
    steps: tuple[LearnerStep, ...]


class Lesson(LessonDraft):
    id: str
    source_id: str
    source_version_id: str
    version_number: int = Field(ge=1)
    status: LessonStatus
    created_at: datetime
    updated_at: datetime

    def learner_view(self) -> LearnerLesson:
        return LearnerLesson(
            id=self.id,
            objective=self.objective,
            prerequisites=self.prerequisites,
            difficulty_hint=self.difficulty_hint,
            steps=tuple(step.learner for step in self.steps),
        )


class DraftReviewStep(_Model):
    position: int
    kind: str
    prompt: str
    context_text: str | None
    expected: str | None
    accepted_alternatives: tuple[str, ...]
    grading: str | None
    rubric: tuple[str, ...]
    hints: tuple[str, ...]
    rationale: str | None


class DraftReview(_Model):
    """Answer keys shown to an adult who decides whether a generated lesson may be used.

    The one place where keys leave the server without a learner asking: only for a DRAFT
    lesson, only on an explicit request, never for a child profile.
    """

    lesson_id: str
    objective: str
    steps: tuple[DraftReviewStep, ...]


def draft_review(lesson: "Lesson") -> DraftReview:
    return DraftReview(
        lesson_id=lesson.id,
        objective=lesson.objective,
        steps=tuple(
            DraftReviewStep(
                position=step.position,
                kind=step.learner.type.value,
                prompt=step.learner.prompt,
                context_text=step.learner.context_text,
                expected=step.answer.expected if step.answer else None,
                accepted_alternatives=step.answer.accepted_alternatives if step.answer else (),
                grading=step.answer.grading_policy.value if step.answer else None,
                rubric=step.answer.rubric if step.answer else (),
                hints=step.hints,
                rationale=step.answer.rationale if step.answer else None,
            )
            for step in lesson.steps
        ),
    )


class LessonSummary(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    source_id: str
    source_version_id: str
    version_number: int
    objective: str
    status: LessonStatus
    difficulty_hint: DifficultyHint
    builder: str
    created_at: datetime


class RevealedAnswer(_Model):
    step_id: str
    expected: str
    accepted_alternatives: tuple[str, ...]
    grading_policy: GradingPolicy
    rubric: tuple[str, ...]
    rationale: str
    reveal_help: tuple[HelpText, ...]


def revealed_answer(step: LessonStep) -> RevealedAnswer:
    """The server-side key of one step, as released on request. Raises if it has none."""
    if step.answer is None:
        raise ValueError("this step has no answer to reveal")
    return RevealedAnswer(
        step_id=step.id,
        expected=step.answer.expected,
        accepted_alternatives=step.answer.accepted_alternatives,
        grading_policy=step.answer.grading_policy,
        rubric=step.answer.rubric,
        rationale=step.answer.rationale,
        reveal_help=step.answer.reveal_help,
    )
