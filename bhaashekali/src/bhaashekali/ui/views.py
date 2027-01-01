"""Frozen view models: exactly what a screen may draw. None of them can hold an answer key."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class _V(BaseModel):
    model_config = ConfigDict(frozen=True)


class ErrorView(_V):
    message: str
    retryable: bool
    reference: str


class Result(_V, Generic[T]):
    value: T | None = None
    error: ErrorView | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class HelpView(_V):
    language: str
    text: str
    provisional: bool


class FeedbackView(_V):
    tone: str  # correct | incorrect | partial | uncertain
    headline: str
    detail: str


class RevealView(_V):
    expected: str
    alternatives: tuple[str, ...]
    rationale: str
    rubric: tuple[str, ...]
    help: tuple[HelpView, ...]


class StepView(_V):
    step_id: str
    position: int
    total: int
    kind: str
    prompt: str
    context_text: str | None
    explanation: str | None
    help: tuple[HelpView, ...]
    help_open: bool
    requires_answer: bool
    hints_total: int
    hints_shown: tuple[str, ...]
    can_ask_hint: bool
    answered: bool
    revealed: bool
    can_continue: bool
    source_excerpt: str | None
    source_locked_note: str | None
    feedback: FeedbackView | None
    reveal: RevealView | None
    is_last: bool


class LearnScreen(_V):
    session_id: str
    lesson_id: str
    objective: str
    index: int
    total: int
    step: StepView | None
    finished: bool
    summary: str | None


class LessonCard(_V):
    lesson_id: str
    title: str
    status: str
    startable: bool


class SourceCard(_V):
    source_id: str
    title: str
    status: str
    can_confirm: bool
    can_build: bool
    draft_text: str | None
    lesson_count: int


class DraftChoice(_V):
    lesson_id: str
    title: str


class DraftStepView(_V):
    """Holds an answer key on purpose: only built for an adult reviewing a DRAFT lesson."""

    position: int
    kind: str
    prompt: str
    context_text: str | None
    expected: str
    accepted_alternatives: tuple[str, ...]
    grading: str
    rubric: tuple[str, ...]
    hints: tuple[str, ...]
    rationale: str


class DraftReviewView(_V):
    lesson_id: str
    objective: str
    steps: tuple[DraftStepView, ...]
    warning: str


class SpokenAudio(_V):
    """16-bit mono samples ready to play."""

    sample_rate: int
    samples: bytes


class HubView(_V):
    name: str
    headline: str
    sub: str
    chips: tuple[str, ...]
    tutor: str  # stored tutor id; the screen draws the face
    due_count: int
    lessons: tuple[LessonCard, ...]
    note: str | None


class ReviewScreen(_V):
    session_id: str
    item_id: str | None
    prompt: str | None
    remaining: int
    message: str | None


class ReviewFeedback(_V):
    tone: str
    headline: str
    detail: str
    model_answer: str | None
    alternatives: tuple[str, ...]
    attempt_id: str | None
    needs_self_assessment: bool


class ProgressRow(_V):
    position: int
    label: str
    level: str


class ProgressView(_V):
    lesson_title: str
    rows: tuple[ProgressRow, ...]
    items_total: int
    items_recalled_later: int
    note: str


class SettingsView(_V):
    privacy: str
    providers: tuple[str, ...]
    checks: tuple[tuple[str, str, str], ...]
