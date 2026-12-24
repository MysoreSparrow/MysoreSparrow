"""Sessions, attempts and review items (MASTER_BRIEF §8.4, §9, §10, §11).

Attempts are immutable records of what was shown and answered. The five progress levels
(watched, practised, succeeded with help, succeeded independently, recalled later) stay
separate; there is deliberately no overall percentage.
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", from_attributes=True)


class SessionMode(StrEnum):
    LEARN = "learn"
    REVIEW = "review"


class SessionState(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"


class EventKind(StrEnum):
    WATCHED = "watched"
    HINT = "hint"
    REVEAL = "reveal"


class AttemptOutcome(StrEnum):
    CORRECT = "correct"
    PARTIAL = "partial"
    INCORRECT = "incorrect"
    UNCERTAIN = "uncertain"  # never counted as success


class GradedBy(StrEnum):
    DETERMINISTIC = "deterministic"
    LEARNER_SELF_ASSESSMENT = "learner_self_assessment"


class ItemStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class ProgressLevel(StrEnum):
    NOT_STARTED = "not_started"
    PRACTISED = "practised"
    SUCCEEDED_WITH_HELP = "succeeded_with_help"
    SUCCEEDED_INDEPENDENTLY = "succeeded_independently"


class LearningSession(_Model):
    id: str
    profile_id: str
    lesson_id: str | None
    mode: SessionMode
    state: SessionState
    started_at: datetime
    ended_at: datetime | None


class AttemptResult(_Model):
    outcome: AttemptOutcome
    rationale: str
    hints_used: int = Field(ge=0)
    answer_revealed: bool
    rubric_version: str | None  # None: no rubric grader ran
    review_flag: bool  # true when a person should look at it (uncertain results)


class Attempt(AttemptResult):
    id: str
    session_id: str
    lesson_id: str
    step_id: str
    retry_index: int = Field(ge=0)  # 0 is the first attempt; retries are 1, 2, ...
    answer_text: str
    idempotency_key: str
    submitted_at: datetime


class LearningItem(_Model):
    id: str
    profile_id: str
    lesson_id: str | None  # None once provenance is unavailable (source deleted)
    candidate_id: str
    skill_id: str
    prompt: str
    target: str
    accepted_alternatives: tuple[str, ...]
    status: ItemStatus
    stage: int = Field(ge=0)
    interval_days: int = Field(ge=1)
    due_at: datetime
    policy_version: str
    created_at: datetime
    updated_at: datetime
    last_reviewed_at: datetime | None


class SupportState(_Model):
    """Help released so far for one step in one session."""

    hints_taken: int = Field(ge=0)
    answer_revealed: bool


class ReviewPrompt(_Model):
    """All a learner sees before answering. No target, no alternatives."""

    item_id: str
    prompt: str


class ReviewAttempt(_Model):
    id: str
    item_id: str
    session_id: str
    response: str
    initial_outcome: AttemptOutcome
    outcome: AttemptOutcome
    graded_by: GradedBy
    supported: bool  # the answer was revealed before responding
    delayed: bool  # on or after the due time; an immediate retry is not recall
    stage_before: int
    interval_days_before: int
    due_before: datetime
    stage_after: int
    interval_days_after: int
    due_after: datetime
    policy_version: str
    idempotency_key: str
    reviewed_at: datetime
    resolved_at: datetime | None


class StepProgress(_Model):
    step_id: str
    position: int
    level: ProgressLevel


class LessonProgress(_Model):
    lesson_id: str
    watched: bool
    steps: tuple[StepProgress, ...]
    items_total: int
    items_recalled_later: int
