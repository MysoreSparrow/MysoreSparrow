from bhaashekali.application.base import Clock, ServiceBase, invalid, not_allowed
from bhaashekali.config import LimitSettings
from bhaashekali.domain.grading import grade_answer
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.learning import (
    Attempt,
    AttemptOutcome,
    EventKind,
    LearningSession,
    SessionMode,
    SessionState,
    SupportState,
)
from bhaashekali.domain.lessons import Lesson, LessonStep, RevealedAnswer, revealed_answer
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found


class AttemptService(ServiceBase):
    """Answers, hints and reveals. The answer key never leaves this class except on reveal."""

    def __init__(self, db: Database, limits: LimitSettings, clock: Clock = utc_now) -> None:
        super().__init__(db, clock)
        self._limits = limits

    def submit_answer(
        self,
        profile_id: str,
        session_id: str,
        step_id: str,
        response: str,
        idempotency_key: str,
    ) -> Attempt:
        response = response.strip()
        if not response:
            raise invalid("empty answer")
        if len(response) > self._limits.max_draft_chars:
            raise invalid("answer too long")
        if not idempotency_key or len(idempotency_key) > 80:
            raise invalid("bad idempotency key")
        with self._db.session() as session:
            store = Store(session)
            existing = store.attempt_by_key(idempotency_key)
            if existing is not None:
                if (
                    existing.session_id != session_id
                    or existing.step_id != step_id
                    or existing.answer_text != response
                ):
                    raise invalid("idempotency key already used for a different answer")
                return existing
            _, lesson, step = self._context(store, profile_id, session_id, step_id)
            if step.answer is None:
                raise not_allowed("this step takes no answer")
            outcome, rationale = grade_answer(step.answer, response)
            events = store.events(session_id, step_id)
            hints_used = len({e.hint_number for e in events if e.kind == EventKind.HINT.value})
            revealed = any(e.kind == EventKind.REVEAL.value for e in events)
            previous = store.attempts_for_step(session_id, step_id)
            attempt = Attempt(
                id=new_id(),
                session_id=session_id,
                lesson_id=lesson.id,
                step_id=step_id,
                retry_index=len(previous),
                answer_text=response,
                outcome=outcome,
                rationale=rationale,
                hints_used=hints_used,
                answer_revealed=revealed,
                rubric_version=None,
                review_flag=outcome is AttemptOutcome.UNCERTAIN,
                idempotency_key=idempotency_key,
                submitted_at=self._clock(),
            )
            store.add_attempt(attempt)
            return attempt

    def request_hint(self, profile_id: str, session_id: str, step_id: str, hint_number: int) -> str:
        """Hints come in order and are counted once, however often they are shown."""
        with self._db.session() as session:
            store = Store(session)
            _, _, step = self._context(store, profile_id, session_id, step_id)
            if not 1 <= hint_number <= len(step.hints):
                raise not_allowed("no such hint")
            taken = {
                e.hint_number
                for e in store.events(session_id, step_id)
                if e.kind == EventKind.HINT.value
            }
            if hint_number not in taken:
                if hint_number != len(taken) + 1:
                    raise not_allowed("hints are shown in order")
                store.add_event(
                    event_id=new_id(),
                    session_id=session_id,
                    step_id=step_id,
                    kind=EventKind.HINT,
                    hint_number=hint_number,
                    at=self._clock(),
                )
            return step.hints[hint_number - 1]

    def reveal(self, profile_id: str, session_id: str, step_id: str) -> RevealedAnswer:
        with self._db.session() as session:
            store = Store(session)
            _, _, step = self._context(store, profile_id, session_id, step_id)
            if step.answer is None:
                raise not_allowed("this step has no answer")
            if not any(e.kind == EventKind.REVEAL.value for e in store.events(session_id, step_id)):
                store.add_event(
                    event_id=new_id(),
                    session_id=session_id,
                    step_id=step_id,
                    kind=EventKind.REVEAL,
                    hint_number=None,
                    at=self._clock(),
                )
            return revealed_answer(step)

    def support_state(self, profile_id: str, session_id: str, step_id: str) -> SupportState:
        with self._db.session() as session:
            store = Store(session)
            self._context(store, profile_id, session_id, step_id, require_active=False)
            events = store.events(session_id, step_id)
            return SupportState(
                hints_taken=len({e.hint_number for e in events if e.kind == EventKind.HINT.value}),
                answer_revealed=any(e.kind == EventKind.REVEAL.value for e in events),
            )

    def attempts_for_step(self, profile_id: str, session_id: str, step_id: str) -> list[Attempt]:
        with self._db.session() as session:
            store = Store(session)
            self._context(store, profile_id, session_id, step_id, require_active=False)
            return store.attempts_for_step(session_id, step_id)

    @staticmethod
    def _context(
        store: Store,
        profile_id: str,
        session_id: str,
        step_id: str,
        *,
        require_active: bool = True,
    ) -> tuple[LearningSession, Lesson, LessonStep]:
        learning = store.get_session(session_id)
        if learning is None or learning.profile_id != profile_id:
            raise not_found()
        if require_active and learning.state is not SessionState.ACTIVE:
            raise not_allowed("this session has ended")
        if learning.mode is not SessionMode.LEARN or learning.lesson_id is None:
            raise not_allowed("not a lesson session")
        lesson = store.get_lesson(learning.lesson_id)
        if lesson is None:
            raise not_found()
        step = next((s for s in lesson.steps if s.id == step_id), None)
        if step is None:
            raise not_found()
        return learning, lesson, step
