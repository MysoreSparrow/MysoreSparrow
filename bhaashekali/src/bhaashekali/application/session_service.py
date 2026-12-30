from bhaashekali.application.base import Clock, ServiceBase, invalid, not_allowed
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.learning import (
    EventKind,
    ItemStatus,
    LearningItem,
    LearningSession,
    SessionMode,
    SessionState,
)
from bhaashekali.domain.lessons import LessonStatus
from bhaashekali.domain.schedule import POLICY_VERSION, initial_state
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found


class SessionService(ServiceBase):
    def __init__(self, db: Database, clock: Clock = utc_now) -> None:
        super().__init__(db, clock)

    def start_learn(self, profile_id: str, lesson_id: str) -> LearningSession:
        with self._db.session() as session:
            store = Store(session)
            self.profile_of(store, profile_id)
            if store.lesson_owner(lesson_id) != profile_id:
                raise not_found()
            lesson = store.get_lesson(lesson_id)
            if lesson is None:
                raise not_found()
            if lesson.status is not LessonStatus.READY:
                raise not_allowed("this lesson needs to be rebuilt from the corrected text first")
            return self._start(store, profile_id, lesson_id, SessionMode.LEARN)

    def start_review(self, profile_id: str) -> LearningSession:
        with self._db.session() as session:
            store = Store(session)
            self.profile_of(store, profile_id)
            return self._start(store, profile_id, None, SessionMode.REVIEW)

    def _start(
        self, store: Store, profile_id: str, lesson_id: str | None, mode: SessionMode
    ) -> LearningSession:
        learning = LearningSession(
            id=new_id(),
            profile_id=profile_id,
            lesson_id=lesson_id,
            mode=mode,
            state=SessionState.ACTIVE,
            started_at=self._clock(),
            ended_at=None,
        )
        store.add_session(learning)
        return learning

    def get(self, profile_id: str, session_id: str) -> LearningSession:
        with self._db.session() as session:
            found = Store(session).get_session(session_id)
            if found is None or found.profile_id != profile_id:
                raise not_found()
            return found

    def mark_watched(self, profile_id: str, session_id: str, step_id: str) -> None:
        """Explanation steps have no answer; reading them is recorded once."""
        with self._db.session() as session:
            store = Store(session)
            learning = self._active(store, profile_id, session_id)
            lesson = store.get_lesson(learning.lesson_id) if learning.lesson_id else None
            if lesson is None or step_id not in {s.id for s in lesson.steps}:
                raise not_found()
            if any(e.kind == EventKind.WATCHED.value for e in store.events(session_id, step_id)):
                return
            store.add_event(
                event_id=new_id(),
                session_id=session_id,
                step_id=step_id,
                kind=EventKind.WATCHED,
                hint_number=None,
                at=self._clock(),
            )

    def finish_lesson(self, profile_id: str, session_id: str) -> int:
        """End a learn session and queue the lesson's review items. Returns items added."""
        with self._db.session() as session:
            store = Store(session)
            profile = self.profile_of(store, profile_id)
            learning = self._active(store, profile_id, session_id)
            if learning.mode is not SessionMode.LEARN or learning.lesson_id is None:
                raise invalid("only a lesson session can finish a lesson")
            lesson = store.get_lesson(learning.lesson_id)
            if lesson is None:
                raise not_found()
            now = self._clock()
            start = initial_state(now, profile.timezone)
            added = 0
            for candidate in lesson.review_candidates:
                item = LearningItem(
                    id=new_id(),
                    profile_id=profile_id,
                    lesson_id=lesson.id,
                    candidate_id=candidate.id,
                    skill_id=candidate.skill_id,
                    prompt=candidate.prompt,
                    target=candidate.target,
                    accepted_alternatives=candidate.accepted_alternatives,
                    status=ItemStatus.ACTIVE,
                    stage=start.stage,
                    interval_days=start.interval_days,
                    due_at=start.due_at,
                    policy_version=POLICY_VERSION,
                    created_at=now,
                    updated_at=now,
                    last_reviewed_at=None,
                )
                added += 1 if store.add_item(item) else 0
            store.end_session(session_id, now)
            return added

    def end(self, profile_id: str, session_id: str) -> None:
        with self._db.session() as session:
            store = Store(session)
            self._active(store, profile_id, session_id)
            store.end_session(session_id, self._clock())

    @staticmethod
    def _active(store: Store, profile_id: str, session_id: str) -> LearningSession:
        found = store.get_session(session_id)
        if found is None or found.profile_id != profile_id:
            raise not_found()
        if found.state is not SessionState.ACTIVE:
            raise not_allowed("this session has ended")
        return found
