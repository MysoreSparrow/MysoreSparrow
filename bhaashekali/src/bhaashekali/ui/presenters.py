"""Presenters: decide what each screen shows. They call services directly and never hold or
return an answer key; the teacher's sentence is held back until the learner has earned it."""

import io
import logging
import wave
from collections.abc import Callable
from typing import TypeVar

from pydantic import ValidationError

from bhaashekali.bootstrap import Services
from bhaashekali.domain.contracts import Language, SupportLevel
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.learning import AttemptOutcome, ReviewAttempt
from bhaashekali.domain.lessons import HelpText, LearnerStep, LessonStatus, RevealedAnswer
from bhaashekali.domain.profiles import LearnerMode, LearnerProfile
from bhaashekali.domain.sources import (
    AccessBasis,
    SourceImportRequest,
    SourceKind,
    SourceStatus,
)
from bhaashekali.ui import copy
from bhaashekali.ui.views import (
    DraftChoice,
    DraftReviewView,
    DraftStepView,
    ErrorView,
    FeedbackView,
    HelpView,
    HubView,
    LearnScreen,
    LessonCard,
    ProgressRow,
    ProgressView,
    Result,
    RevealView,
    ReviewFeedback,
    ReviewScreen,
    SettingsView,
    SourceCard,
    SpokenAudio,
    StepView,
)

log = logging.getLogger("bhaashekali")
T = TypeVar("T")

BASIS_CHOICES: dict[str, tuple[SourceKind, AccessBasis]] = {
    "I typed my own notes": (SourceKind.LEARNER_NOTES, AccessBasis.LEARNER_NOTES),
    "The creator gave me this text": (SourceKind.PASTED_TEXT, AccessBasis.CREATOR_PROVIDED),
    "I have permission to use this text": (
        SourceKind.PASTED_TEXT,
        AccessBasis.LICENSED_OR_AUTHORISED,
    ),
}


def guarded(action: Callable[[], T]) -> Result[T]:
    """Turn any failure into a plain message. Nothing technical reaches the screen."""
    try:
        return Result(value=action())
    except BhaasheKaliError as error:
        log.warning("%s %s %s", error.correlation_id, error.code.value, error.detail)
        return Result(
            error=ErrorView(
                message=error.user_message,
                retryable=error.retryable,
                reference=error.correlation_id,
            )
        )
    except ValidationError as error:
        first = error.errors()[0]["msg"].removeprefix("Value error, ")
        return Result(
            error=ErrorView(
                message=copy.FRIENDLY_VALIDATION.get(first, copy.GENERIC_PROBLEM),
                retryable=True,
                reference="",
            )
        )
    except Exception:
        wrapped = BhaasheKaliError(ErrorCode.INTERNAL_ERROR)
        log.exception("%s unexpected error", wrapped.correlation_id)
        return Result(
            error=ErrorView(
                message=wrapped.user_message, retryable=False, reference=wrapped.correlation_id
            )
        )


def _help(items: tuple[HelpText, ...], profile: LearnerProfile) -> tuple[HelpView, ...]:
    shown = [h for h in items if h.language is profile.bridge_language]
    label = {Language.KANNADA: "ಕನ್ನಡ", Language.ENGLISH: "English", Language.FRENCH: "Français"}
    return tuple(
        HelpView(
            language=label[h.language],
            text=h.text,
            provisional=h.review_status.value == "provisional",
        )
        for h in shown
    )


class HubPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def view(self, profile_id: str) -> Result[HubView]:
        def run() -> HubView:
            profile = self._s.profiles.get(profile_id)
            headline, sub = copy.GREETING[profile.mode]
            lessons = tuple(
                LessonCard(
                    lesson_id=item.id,
                    title=item.objective,
                    status=copy.LESSON_STATUS[item.status],
                    startable=item.status is LessonStatus.READY,
                )
                for item in self._s.lessons.list(profile_id)
            )
            return HubView(
                name=profile.display_name,
                headline=headline,
                sub=sub,
                chips=(
                    {LearnerMode.PLAY: "Play", LearnerMode.GUIDED: "Guided"}.get(
                        profile.mode, "Independent"
                    ),
                    f"Help: {profile.support_level.value}",
                ),
                tutor=profile.tutor_character.value,
                due_count=len(self._s.reviews.due(profile_id)),
                lessons=lessons,
                note=copy.PLAY_NOTE if profile.is_child else None,
            )

        return guarded(run)


class LibraryPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def cards(self, profile_id: str) -> Result[tuple[SourceCard, ...]]:
        def run() -> tuple[SourceCard, ...]:
            lessons = self._s.lessons.list(profile_id)
            out = []
            for source in self._s.sources.list(profile_id):
                out.append(
                    SourceCard(
                        source_id=source.id,
                        title=source.title,
                        status=copy.SOURCE_STATUS[source.status],
                        can_confirm=source.status is SourceStatus.NEEDS_CONFIRMATION,
                        can_build=source.status
                        in {SourceStatus.CONFIRMED, SourceStatus.READY, SourceStatus.NEEDS_REVIEW},
                        draft_text=source.draft_text,
                        lesson_count=sum(1 for item in lessons if item.source_id == source.id),
                    )
                )
            return tuple(out)

        return guarded(run)

    def can_import(self, profile_id: str) -> bool:
        return self._s.profiles.get(profile_id).policy.can_import_sources

    def add(
        self, profile_id: str, title: str, text: str, basis_choice: str, url: str
    ) -> Result[str]:
        def run() -> str:
            if text.strip():
                kind, basis = BASIS_CHOICES[basis_choice]
                request = SourceImportRequest(
                    kind=kind,
                    title=title,
                    text=text,
                    access_basis=basis,
                    original_url=url.strip() or None,
                )
            else:
                request = SourceImportRequest(
                    kind=SourceKind.LINK,
                    title=title,
                    original_url=url.strip() or None,
                    access_basis=AccessBasis.LINK_ONLY,
                )
            source = self._s.sources.import_source(profile_id, request)
            return source.id

        return guarded(run)

    def confirm(self, profile_id: str, source_id: str, text: str) -> Result[str]:
        def run() -> str:
            self._s.sources.confirm(profile_id, source_id, text=text)
            return "Text confirmed. You can build a lesson from it now."

        return guarded(run)

    def build(self, profile_id: str, source_id: str) -> Result[str]:
        def run() -> str:
            lesson = self._s.lessons.build(profile_id, source_id)
            status = self._s.lessons.summary(profile_id, lesson.id).status
            if status is LessonStatus.DRAFT:
                return f"{copy.BUILT_AS_DRAFT} ({lesson.objective})"
            return f"Lesson built: {lesson.objective}"

        return guarded(run)

    def drafts(self, profile_id: str) -> Result[tuple[DraftChoice, ...]]:
        def run() -> tuple[DraftChoice, ...]:
            if self._s.profiles.get(profile_id).is_child:
                return ()
            return tuple(
                DraftChoice(lesson_id=item.id, title=item.objective)
                for item in self._s.lessons.list(profile_id)
                if item.status is LessonStatus.DRAFT
            )

        return guarded(run)

    def review(self, profile_id: str, lesson_id: str) -> Result[DraftReviewView]:
        def run() -> DraftReviewView:
            review = self._s.lessons.draft_review(profile_id, lesson_id)
            return DraftReviewView(
                lesson_id=review.lesson_id,
                objective=review.objective,
                warning=copy.REVIEW_WARNING,
                steps=tuple(
                    DraftStepView(
                        position=s.position,
                        kind=s.kind.replace("_", " "),
                        prompt=s.prompt,
                        context_text=s.context_text,
                        expected=s.expected or "",
                        accepted_alternatives=s.accepted_alternatives,
                        grading=(s.grading or "").replace("_", " "),
                        rubric=s.rubric,
                        hints=s.hints,
                        rationale=s.rationale or "",
                    )
                    for s in review.steps
                ),
            )

        return guarded(run)

    def approve(self, profile_id: str, lesson_id: str) -> Result[str]:
        def run() -> str:
            self._s.lessons.approve(profile_id, lesson_id)
            return copy.APPROVED

        return guarded(run)

    def discard(self, profile_id: str, lesson_id: str) -> Result[str]:
        def run() -> str:
            self._s.lessons.discard_draft(profile_id, lesson_id)
            return copy.DISCARDED

        return guarded(run)

    def delete(self, profile_id: str, source_id: str) -> Result[str]:
        def run() -> str:
            self._s.sources.delete(profile_id, source_id)
            return "Source deleted."

        return guarded(run)


class VoicePresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def features(self, profile_id: str) -> tuple[bool, bool]:
        """(listen, speak) for this profile; never raises."""
        try:
            return self._s.speech.features(profile_id)
        except BhaasheKaliError:
            return (False, False)

    def say(self, profile_id: str, lesson_id: str, index: int) -> Result[SpokenAudio]:
        def run() -> SpokenAudio:
            speech = self._s.speech.say(profile_id, lesson_id, index)
            with wave.open(io.BytesIO(speech.audio)) as wav:
                if wav.getsampwidth() != 2 or wav.getnchannels() != 1:
                    raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unexpected audio format")
                return SpokenAudio(
                    sample_rate=wav.getframerate(), samples=wav.readframes(wav.getnframes())
                )

        return guarded(run)

    def understood(self, profile_id: str, audio: bytes) -> Result[str]:
        return guarded(lambda: self._s.speech.listen(profile_id, audio))


class LearnPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def start(self, profile_id: str, lesson_id: str) -> Result[LearnScreen]:
        def run() -> LearnScreen:
            session = self._s.sessions.start_learn(profile_id, lesson_id)
            return self._screen(profile_id, session.id, lesson_id, 0)

        return guarded(run)

    def view(
        self, profile_id: str, session_id: str, lesson_id: str, index: int
    ) -> Result[LearnScreen]:
        return guarded(lambda: self._screen(profile_id, session_id, lesson_id, index))

    def submit(
        self, profile_id: str, session_id: str, lesson_id: str, index: int, text: str
    ) -> Result[LearnScreen]:
        def run() -> LearnScreen:
            step = self._step(profile_id, lesson_id, index)
            self._s.attempts.submit_answer(profile_id, session_id, step.id, text, new_id())
            return self._screen(profile_id, session_id, lesson_id, index)

        return guarded(run)

    def hint(
        self, profile_id: str, session_id: str, lesson_id: str, index: int
    ) -> Result[LearnScreen]:
        def run() -> LearnScreen:
            step = self._step(profile_id, lesson_id, index)
            taken = self._s.attempts.support_state(profile_id, session_id, step.id).hints_taken
            self._s.attempts.request_hint(profile_id, session_id, step.id, taken + 1)
            return self._screen(profile_id, session_id, lesson_id, index)

        return guarded(run)

    def reveal(
        self, profile_id: str, session_id: str, lesson_id: str, index: int
    ) -> Result[LearnScreen]:
        def run() -> LearnScreen:
            step = self._step(profile_id, lesson_id, index)
            self._s.attempts.reveal(profile_id, session_id, step.id)
            return self._screen(profile_id, session_id, lesson_id, index)

        return guarded(run)

    def advance(
        self, profile_id: str, session_id: str, lesson_id: str, index: int
    ) -> Result[LearnScreen]:
        def run() -> LearnScreen:
            step = self._step(profile_id, lesson_id, index)
            if not step.requires_answer:
                self._s.sessions.mark_watched(profile_id, session_id, step.id)
            return self._screen(profile_id, session_id, lesson_id, index + 1)

        return guarded(run)

    def _step(self, profile_id: str, lesson_id: str, index: int) -> LearnerStep:
        lesson = self._s.lessons.learner_lesson(profile_id, lesson_id)
        if not 0 <= index < len(lesson.steps):
            raise BhaasheKaliError(ErrorCode.INVALID_INPUT, "step out of range")
        return lesson.steps[index]

    def _screen(self, profile_id: str, session_id: str, lesson_id: str, index: int) -> LearnScreen:
        lesson = self._s.lessons.learner_lesson(profile_id, lesson_id)
        total = len(lesson.steps)
        if index >= total:
            added = self._s.sessions.finish_lesson(profile_id, session_id)
            summary = (
                f"{copy.LESSON_DONE} We saved {added} thing{'s' if added != 1 else ''} "
                "for tomorrow's review."
                if added
                else copy.LESSON_DONE
            )
            return LearnScreen(
                session_id=session_id,
                lesson_id=lesson_id,
                objective=lesson.objective,
                index=index,
                total=total,
                step=None,
                finished=True,
                summary=summary,
            )
        profile = self._s.profiles.get(profile_id)
        step = lesson.steps[index]
        return LearnScreen(
            session_id=session_id,
            lesson_id=lesson_id,
            objective=lesson.objective,
            index=index,
            total=total,
            step=self._step_view(profile, session_id, lesson_id, step, total),
            finished=False,
            summary=None,
        )

    def _step_view(
        self,
        profile: LearnerProfile,
        session_id: str,
        lesson_id: str,
        step: LearnerStep,
        total: int,
    ) -> StepView:
        feedback: FeedbackView | None = None
        reveal: RevealView | None = None
        hints_shown: tuple[str, ...] = ()
        answered = revealed = False
        latest_uncertain = False
        if step.requires_answer:
            state = self._s.attempts.support_state(profile.id, session_id, step.id)
            attempts = self._s.attempts.attempts_for_step(profile.id, session_id, step.id)
            revealed = state.answer_revealed
            answered = any(a.outcome is AttemptOutcome.CORRECT for a in attempts)
            hints_shown = tuple(
                self._s.attempts.request_hint(profile.id, session_id, step.id, n)
                for n in range(1, state.hints_taken + 1)
            )
            if attempts:
                last = attempts[-1]
                latest_uncertain = last.outcome is AttemptOutcome.UNCERTAIN
                feedback = FeedbackView(
                    tone=last.outcome.value,
                    headline=copy.feedback_headline(
                        last.outcome.value,
                        retry=last.retry_index > 0,
                        with_help=bool(last.hints_used or last.answer_revealed),
                    ),
                    detail=last.rationale,
                )
            if revealed:
                reveal = self._reveal_view(
                    profile, self._s.attempts.reveal(profile.id, session_id, step.id)
                )
        unlocked = not step.requires_answer or answered or revealed
        excerpt: str | None = None
        locked_note: str | None = None
        if step.source_refs:
            if unlocked:
                excerpt = " ".join(self._s.lessons.source_excerpts(profile.id, lesson_id, step.id))
            else:
                locked_note = copy.SOURCE_LOCKED  # the excerpt can contain the answer
        return StepView(
            step_id=step.id,
            position=step.position,
            total=total,
            kind=copy.STEP_KIND[step.type],
            prompt=step.prompt,
            context_text=step.context_text,
            explanation=step.explanation,
            help=_help(step.help, profile),
            help_open=profile.support_level is SupportLevel.HIGH,
            requires_answer=step.requires_answer,
            hints_total=step.hint_count,
            hints_shown=hints_shown,
            can_ask_hint=step.requires_answer
            and len(hints_shown) < step.hint_count
            and not answered,
            answered=answered,
            revealed=revealed,
            can_continue=(not step.requires_answer) or answered or revealed or latest_uncertain,
            source_excerpt=excerpt,
            source_locked_note=locked_note,
            feedback=feedback,
            reveal=reveal,
            is_last=step.position == total,
        )

    @staticmethod
    def _reveal_view(profile: LearnerProfile, answer: RevealedAnswer) -> RevealView:
        return RevealView(
            expected=answer.expected,
            alternatives=answer.accepted_alternatives,
            rationale=answer.rationale,
            rubric=answer.rubric,
            help=_help(answer.reveal_help, profile),
        )


class ReviewPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def start(self, profile_id: str) -> Result[ReviewScreen]:
        def run() -> ReviewScreen:
            session = self._s.sessions.start_review(profile_id)
            return self._next(profile_id, session.id, ())

        return guarded(run)

    def next_item(
        self, profile_id: str, session_id: str, skip: tuple[str, ...]
    ) -> Result[ReviewScreen]:
        return guarded(lambda: self._next(profile_id, session_id, skip))

    def _next(self, profile_id: str, session_id: str, skip: tuple[str, ...]) -> ReviewScreen:
        due = [d for d in self._s.reviews.due(profile_id) if d.item_id not in skip]
        if not due:
            message = copy.ALL_DONE_REVIEW if skip else copy.NOTHING_DUE
            return ReviewScreen(
                session_id=session_id, item_id=None, prompt=None, remaining=0, message=message
            )
        return ReviewScreen(
            session_id=session_id,
            item_id=due[0].item_id,
            prompt=due[0].prompt,
            remaining=len(due),
            message=None,
        )

    def prompt_for(self, profile_id: str, item_id: str) -> str | None:
        item = self._s.reviews.item_prompt(profile_id, item_id)
        return item

    def show_answer_first(self, profile_id: str, item_id: str) -> Result[str]:
        return guarded(lambda: self._s.reviews.reveal_target(profile_id, item_id)[0])

    def submit(
        self,
        profile_id: str,
        session_id: str,
        item_id: str,
        text: str,
        *,
        revealed_first: bool,
    ) -> Result[ReviewFeedback]:
        def run() -> ReviewFeedback:
            profile = self._s.profiles.get(profile_id)
            attempt = self._s.reviews.submit(
                profile_id, session_id, item_id, text, new_id(), revealed_first=revealed_first
            )
            if attempt.resolved_at is None:  # uncertain: wait for the learner's own judgement
                target, alternatives = self._s.reviews.target_for_comparison(profile_id, attempt.id)
                return ReviewFeedback(
                    tone="uncertain",
                    headline=copy.UNCERTAIN_HEAD,
                    detail="Compare your answer with the model answer, then tell me honestly.",
                    model_answer=target,
                    alternatives=alternatives,
                    attempt_id=attempt.id,
                    needs_self_assessment=True,
                )
            return self._finished(profile, attempt)

        return guarded(run)

    def resolve(
        self, profile_id: str, attempt_id: str, *, recalled: bool
    ) -> Result[ReviewFeedback]:
        def run() -> ReviewFeedback:
            profile = self._s.profiles.get(profile_id)
            attempt = self._s.reviews.resolve(profile_id, attempt_id, recalled=recalled)
            return self._finished(profile, attempt)

        return guarded(run)

    @staticmethod
    def _finished(profile: LearnerProfile, attempt: ReviewAttempt) -> ReviewFeedback:
        outcome = attempt.outcome.value
        return ReviewFeedback(
            tone="correct" if outcome == "correct" else "incorrect",
            headline=copy.review_headline(
                outcome, delayed=attempt.delayed, supported=attempt.supported
            ),
            detail=copy.review_next(
                delayed=attempt.delayed,
                due=attempt.due_after,
                now=utc_now(),
                timezone=profile.timezone,
            ),
            model_answer=None,
            alternatives=(),
            attempt_id=attempt.id,
            needs_self_assessment=False,
        )


class ProgressPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def lessons(self, profile_id: str) -> list[tuple[str, str]]:
        return [(item.objective, item.id) for item in self._s.lessons.list(profile_id)]

    def view(self, profile_id: str, lesson_id: str) -> Result[ProgressView]:
        def run() -> ProgressView:
            lesson = self._s.lessons.learner_lesson(profile_id, lesson_id)
            progress = self._s.progress.lesson_progress(profile_id, lesson_id)
            by_id = {s.id: s for s in lesson.steps}
            rows = tuple(
                ProgressRow(
                    position=row.position,
                    label=by_id[row.step_id].prompt,
                    level=copy.LEVEL[row.level],
                )
                for row in progress.steps
            )
            return ProgressView(
                lesson_title=lesson.objective,
                rows=rows,
                items_total=progress.items_total,
                items_recalled_later=progress.items_recalled_later,
                note=copy.PROGRESS_NOTE,
            )

        return guarded(run)


class SettingsPresenter:
    def __init__(self, services: Services) -> None:
        self._s = services

    def view(self) -> Result[SettingsView]:
        def run() -> SettingsView:
            settings = self._s.settings
            m = settings.models
            report = self._s.health.report()
            return SettingsView(
                privacy=(
                    "Local only: nothing leaves this computer."
                    if settings.privacy_mode.value == "local"
                    else "Hybrid: lesson text from adult profiles may be sent to "
                    + ", ".join(settings.enabled_remote_providers or ("no cloud service",))
                    + ". The child profile never uses a cloud service."
                ),
                providers=(
                    f"Language model: {m.llm_provider}",
                    f"Speech to text: {m.stt_provider}",
                    f"Text to speech: {m.tts_provider}",
                ),
                checks=tuple((c.name, c.status.value, c.message) for c in report.checks),
            )

        return guarded(run)
