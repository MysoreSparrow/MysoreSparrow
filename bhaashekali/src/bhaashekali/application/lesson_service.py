from bhaashekali.adapters.base import LessonBuilder, LessonBuildRequest
from bhaashekali.application.base import Clock, ServiceBase, not_allowed
from bhaashekali.config import LearningSettings
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.lesson_validation import validate_draft
from bhaashekali.domain.lessons import (
    DraftReview,
    LearnerLesson,
    Lesson,
    LessonStatus,
    LessonSummary,
    draft_review,
)
from bhaashekali.domain.sources import CONFIRMED_STATUSES, SourceStatus
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found


class LessonService(ServiceBase):
    def __init__(
        self,
        db: Database,
        builder: LessonBuilder,
        learning: LearningSettings,
        clock: Clock = utc_now,
        builder_is_remote: bool = False,
        needs_approval: bool = False,
    ) -> None:
        super().__init__(db, clock)
        self._builder = builder
        self._learning = learning
        self._builder_is_remote = builder_is_remote
        # A model-written lesson stays a draft until an adult has looked at its answer keys.
        self._needs_approval = needs_approval

    def build(self, profile_id: str, source_id: str) -> LearnerLesson:
        """Build from the latest confirmed version. Nothing is stored unless it validates."""
        with self._db.session() as session:
            store = Store(session)
            profile = store.get_profile(profile_id)
            if profile is None:
                raise not_found()
            if self._builder_is_remote and profile.is_child:
                # Child (play) profile: no remote service ever sees its content.
                raise not_allowed("this profile cannot use a remote service")
            source = store.get_source(profile_id, source_id)
            if source is None or source.status is SourceStatus.DELETED:
                raise not_found()
            if source.status not in CONFIRMED_STATUSES:
                raise BhaasheKaliError(ErrorCode.SOURCE_NOT_CONFIRMED, f"status {source.status}")
            version = store.latest_version(source_id)
            if version is None:
                raise BhaasheKaliError(ErrorCode.SOURCE_NOT_CONFIRMED, "no confirmed version")
            segments = store.segments_for(version.id)
            draft = self._builder.build(
                LessonBuildRequest(version=version, segments=tuple(segments))
            )
            issues = validate_draft(
                draft,
                version,
                segments,
                max_review_candidates=self._learning.max_review_items_per_lesson,
            )
            if issues:
                detail = "; ".join(f"{i.code.value}: {i.message}" for i in issues)
                raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, detail)
            now = self._clock()
            lesson = Lesson(
                **draft.model_dump(),
                id=new_id(),
                source_id=source_id,
                source_version_id=version.id,
                version_number=store.lesson_count_for_source(source_id) + 1,
                status=LessonStatus.DRAFT if self._needs_approval else LessonStatus.READY,
                created_at=now,
                updated_at=now,
            )
            store.add_lesson(lesson)
            store.update_source(source_id, status=SourceStatus.READY.value, updated_at=now)
            return lesson.learner_view()

    def learner_lesson(self, profile_id: str, lesson_id: str) -> LearnerLesson:
        """The only lesson shape a screen may receive: no answers, no hints."""
        return self._owned(profile_id, lesson_id).learner_view()

    def summary(self, profile_id: str, lesson_id: str) -> LessonSummary:
        with self._db.session() as session:
            store = Store(session)
            self._owned_in(store, profile_id, lesson_id)
            for item in store.list_lessons(profile_id):
                if item.id == lesson_id:
                    return item
            raise not_found()

    def list(self, profile_id: str) -> list[LessonSummary]:
        with self._db.session() as session:
            return Store(session).list_lessons(profile_id)

    def source_excerpts(self, profile_id: str, lesson_id: str, step_id: str) -> tuple[str, ...]:
        """The teacher's text a step refers to. Callers decide when it may be shown."""
        with self._db.session() as session:
            store = Store(session)
            lesson = self._owned_in(store, profile_id, lesson_id)
            version = store.get_version(lesson.source_version_id)
            step = next((s for s in lesson.steps if s.id == step_id), None)
            if version is None or step is None:
                raise not_found()
            return tuple(
                version.confirmed_text[ref.start_offset : ref.end_offset]
                for ref in step.learner.source_refs
            )

    def draft_review(self, profile_id: str, lesson_id: str) -> DraftReview:
        """Answer keys of a draft, for an adult to check. Refused for a child profile."""
        with self._db.session() as session:
            store = Store(session)
            return draft_review(self._draft_for_adult(store, profile_id, lesson_id))

    def approve(self, profile_id: str, lesson_id: str) -> LessonSummary:
        with self._db.session() as session:
            store = Store(session)
            self._draft_for_adult(store, profile_id, lesson_id)
            store.set_lesson_status(lesson_id, LessonStatus.READY, self._clock())
        return self.summary(profile_id, lesson_id)

    def discard_draft(self, profile_id: str, lesson_id: str) -> None:
        with self._db.session() as session:
            store = Store(session)
            self._draft_for_adult(store, profile_id, lesson_id)
            store.delete_lesson(lesson_id)

    def _draft_for_adult(self, store: Store, profile_id: str, lesson_id: str) -> Lesson:
        if self.profile_of(store, profile_id).is_child:
            raise not_allowed("this profile cannot review lessons")
        lesson = self._owned_in(store, profile_id, lesson_id)
        if lesson.status is not LessonStatus.DRAFT:
            raise not_allowed("only a draft lesson waits for approval")
        return lesson

    def require_startable(self, profile_id: str, lesson_id: str) -> None:
        if self._owned(profile_id, lesson_id).status is not LessonStatus.READY:
            raise not_allowed("this lesson needs to be rebuilt from the corrected text first")

    def _owned(self, profile_id: str, lesson_id: str) -> Lesson:
        with self._db.session() as session:
            return self._owned_in(Store(session), profile_id, lesson_id)

    @staticmethod
    def _owned_in(store: Store, profile_id: str, lesson_id: str) -> Lesson:
        if store.lesson_owner(lesson_id) != profile_id:
            raise not_found()
        lesson = store.get_lesson(lesson_id)
        if lesson is None:
            raise not_found()
        return lesson
