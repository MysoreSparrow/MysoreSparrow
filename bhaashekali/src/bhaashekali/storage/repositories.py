"""Row <-> domain conversion and queries. One `Store` per unit of work (database session)."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.learning import (
    Attempt,
    AttemptOutcome,
    EventKind,
    LearningItem,
    LearningSession,
    ReviewAttempt,
)
from bhaashekali.domain.lessons import Lesson, LessonDraft, LessonStatus, LessonSummary
from bhaashekali.domain.profiles import LearnerProfile
from bhaashekali.domain.sources import (
    Source,
    SourceSegment,
    SourceStatus,
    SourceVersion,
)
from bhaashekali.storage import models as m


def not_found() -> BhaasheKaliError:
    return BhaasheKaliError(ErrorCode.CONTENT_UNAVAILABLE, "no such record for this profile")


class Store:
    def __init__(self, session: Session) -> None:
        self.s = session

    # ---- profiles -------------------------------------------------------------------
    def add_profile(self, profile: LearnerProfile) -> None:
        self.s.add(m.ProfileRow(**profile.model_dump(mode="python")))

    def get_profile(self, profile_id: str) -> LearnerProfile | None:
        row = self.s.get(m.ProfileRow, profile_id)
        return None if row is None else LearnerProfile.model_validate(row)

    def list_profiles(self) -> list[LearnerProfile]:
        rows = self.s.scalars(select(m.ProfileRow).order_by(m.ProfileRow.created_at))
        return [LearnerProfile.model_validate(r) for r in rows]

    def rename_profile(self, profile_id: str, name: str) -> None:
        self.s.execute(
            update(m.ProfileRow).where(m.ProfileRow.id == profile_id).values(display_name=name)
        )

    # ---- sources --------------------------------------------------------------------
    def add_source(self, source: Source) -> None:
        self.s.add(m.SourceRow(**source.model_dump(mode="python")))

    def get_source(self, profile_id: str, source_id: str) -> Source | None:
        row = self.s.get(m.SourceRow, source_id)
        if row is None or row.owner_profile_id != profile_id:
            return None
        return Source.model_validate(row)

    def list_sources(self, profile_id: str) -> list[Source]:
        rows = self.s.scalars(
            select(m.SourceRow)
            .where(m.SourceRow.owner_profile_id == profile_id)
            .where(m.SourceRow.status != SourceStatus.DELETED.value)
            .order_by(m.SourceRow.created_at.desc())
        )
        return [Source.model_validate(r) for r in rows]

    def update_source(self, source_id: str, **values: object) -> None:
        self.s.execute(update(m.SourceRow).where(m.SourceRow.id == source_id).values(**values))

    def add_version(self, version: SourceVersion, segments: Sequence[SourceSegment]) -> None:
        self.s.add(m.SourceVersionRow(**version.model_dump(mode="python")))
        self.s.flush()
        for segment in segments:
            self.s.add(m.SourceSegmentRow(**segment.model_dump(mode="python")))

    def latest_version(self, source_id: str) -> SourceVersion | None:
        row = self.s.scalars(
            select(m.SourceVersionRow)
            .where(m.SourceVersionRow.source_id == source_id)
            .order_by(m.SourceVersionRow.version_number.desc())
            .limit(1)
        ).first()
        return None if row is None else SourceVersion.model_validate(row)

    def get_version(self, version_id: str) -> SourceVersion | None:
        row = self.s.get(m.SourceVersionRow, version_id)
        return None if row is None else SourceVersion.model_validate(row)

    def segments_for(self, version_id: str) -> list[SourceSegment]:
        rows = self.s.scalars(
            select(m.SourceSegmentRow)
            .where(m.SourceSegmentRow.version_id == version_id)
            .order_by(m.SourceSegmentRow.start_offset)
        )
        return [SourceSegment.model_validate(r) for r in rows]

    def delete_source_content(self, source_id: str) -> None:
        """Remove versions, segments and lessons of a source; items keep no provenance."""
        lesson_ids = list(
            self.s.scalars(select(m.LessonRow.id).where(m.LessonRow.source_id == source_id))
        )
        version_ids = list(
            self.s.scalars(
                select(m.SourceVersionRow.id).where(m.SourceVersionRow.source_id == source_id)
            )
        )
        if lesson_ids:
            for table in (m.SessionRow, m.LearningItemRow):
                self.s.execute(
                    update(table).where(table.lesson_id.in_(lesson_ids)).values(lesson_id=None)
                )
            self.s.execute(delete(m.LessonRow).where(m.LessonRow.id.in_(lesson_ids)))
        if version_ids:
            self.s.execute(
                delete(m.SourceSegmentRow).where(m.SourceSegmentRow.version_id.in_(version_ids))
            )
            self.s.execute(delete(m.SourceVersionRow).where(m.SourceVersionRow.id.in_(version_ids)))

    # ---- lessons --------------------------------------------------------------------
    def add_lesson(self, lesson: Lesson) -> None:
        body = lesson.model_dump(mode="json", include=set(LessonDraft.model_fields))
        self.s.add(
            m.LessonRow(
                id=lesson.id,
                source_id=lesson.source_id,
                source_version_id=lesson.source_version_id,
                version_number=lesson.version_number,
                status=lesson.status.value,
                objective=lesson.objective,
                difficulty_hint=lesson.difficulty_hint.value,
                builder=lesson.builder,
                body_json=body,
                created_at=lesson.created_at,
                updated_at=lesson.updated_at,
            )
        )

    @staticmethod
    def _lesson(row: m.LessonRow) -> Lesson:
        return Lesson.model_validate(
            {
                **row.body_json,
                "id": row.id,
                "source_id": row.source_id,
                "source_version_id": row.source_version_id,
                "version_number": row.version_number,
                "status": row.status,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }
        )

    def get_lesson(self, lesson_id: str) -> Lesson | None:
        row = self.s.get(m.LessonRow, lesson_id)
        return None if row is None else self._lesson(row)

    def lesson_owner(self, lesson_id: str) -> str | None:
        return self.s.scalars(
            select(m.SourceRow.owner_profile_id)
            .join(m.LessonRow, m.LessonRow.source_id == m.SourceRow.id)
            .where(m.LessonRow.id == lesson_id)
        ).first()

    def list_lessons(self, profile_id: str) -> list[LessonSummary]:
        rows = self.s.scalars(
            select(m.LessonRow)
            .join(m.SourceRow, m.LessonRow.source_id == m.SourceRow.id)
            .where(m.SourceRow.owner_profile_id == profile_id)
            .order_by(m.LessonRow.created_at.desc())
        )
        return [LessonSummary.model_validate(r) for r in rows]

    def lesson_count_for_source(self, source_id: str) -> int:
        return (
            self.s.scalar(
                select(func.count())
                .select_from(m.LessonRow)
                .where(m.LessonRow.source_id == source_id)
            )
            or 0
        )

    def mark_lessons_stale(self, source_id: str, now: datetime) -> None:
        self.s.execute(
            update(m.LessonRow)
            .where(m.LessonRow.source_id == source_id)
            .where(m.LessonRow.status != LessonStatus.STALE.value)
            .values(status=LessonStatus.STALE.value, updated_at=now)
        )

    def set_lesson_status(self, lesson_id: str, status: LessonStatus, now: datetime) -> None:
        self.s.execute(
            update(m.LessonRow)
            .where(m.LessonRow.id == lesson_id)
            .values(status=status.value, updated_at=now)
        )

    def delete_lesson(self, lesson_id: str) -> None:
        self.s.execute(delete(m.LessonRow).where(m.LessonRow.id == lesson_id))

    # ---- sessions and events --------------------------------------------------------
    def add_session(self, session: LearningSession) -> None:
        self.s.add(m.SessionRow(**session.model_dump(mode="python")))

    def get_session(self, session_id: str) -> LearningSession | None:
        row = self.s.get(m.SessionRow, session_id)
        return None if row is None else LearningSession.model_validate(row)

    def end_session(self, session_id: str, ended_at: datetime) -> None:
        self.s.execute(
            update(m.SessionRow)
            .where(m.SessionRow.id == session_id)
            .values(state="ended", ended_at=ended_at)
        )

    def add_event(
        self,
        *,
        event_id: str,
        session_id: str,
        step_id: str,
        kind: EventKind,
        hint_number: int | None,
        at: datetime,
    ) -> None:
        self.s.add(
            m.SessionEventRow(
                id=event_id,
                session_id=session_id,
                step_id=step_id,
                kind=kind.value,
                hint_number=hint_number,
                created_at=at,
            )
        )

    def events(self, session_id: str, step_id: str | None = None) -> list[m.SessionEventRow]:
        query = select(m.SessionEventRow).where(m.SessionEventRow.session_id == session_id)
        if step_id is not None:
            query = query.where(m.SessionEventRow.step_id == step_id)
        return list(self.s.scalars(query.order_by(m.SessionEventRow.created_at)))

    # ---- attempts -------------------------------------------------------------------
    def add_attempt(self, attempt: Attempt) -> None:
        data = attempt.model_dump(mode="python")
        self.s.add(m.AttemptRow(**data))

    def attempt_by_key(self, key: str) -> Attempt | None:
        row = self.s.scalars(
            select(m.AttemptRow).where(m.AttemptRow.idempotency_key == key)
        ).first()
        return None if row is None else Attempt.model_validate(row)

    def attempts_for_step(self, session_id: str, step_id: str) -> list[Attempt]:
        rows = self.s.scalars(
            select(m.AttemptRow)
            .where(m.AttemptRow.session_id == session_id)
            .where(m.AttemptRow.step_id == step_id)
            .order_by(m.AttemptRow.retry_index)
        )
        return [Attempt.model_validate(r) for r in rows]

    def attempts_for_lesson(self, profile_id: str, lesson_id: str) -> list[Attempt]:
        rows = self.s.scalars(
            select(m.AttemptRow)
            .join(m.SessionRow, m.AttemptRow.session_id == m.SessionRow.id)
            .where(m.SessionRow.profile_id == profile_id)
            .where(m.AttemptRow.lesson_id == lesson_id)
            .order_by(m.AttemptRow.submitted_at)
        )
        return [Attempt.model_validate(r) for r in rows]

    def watched_steps(self, profile_id: str, lesson_id: str) -> set[str]:
        rows = self.s.scalars(
            select(m.SessionEventRow.step_id)
            .join(m.SessionRow, m.SessionEventRow.session_id == m.SessionRow.id)
            .where(m.SessionRow.profile_id == profile_id)
            .where(m.SessionRow.lesson_id == lesson_id)
            .where(m.SessionEventRow.kind == EventKind.WATCHED.value)
        )
        return set(rows)

    # ---- learning items and reviews -------------------------------------------------
    def add_item(self, item: LearningItem) -> bool:
        """Insert unless this profile already holds the candidate. Returns True if added."""
        exists = self.s.scalars(
            select(m.LearningItemRow.id)
            .where(m.LearningItemRow.profile_id == item.profile_id)
            .where(m.LearningItemRow.lesson_id == item.lesson_id)
            .where(m.LearningItemRow.candidate_id == item.candidate_id)
        ).first()
        if exists is not None:
            return False
        data = item.model_dump(mode="python")
        data["accepted_alternatives"] = list(item.accepted_alternatives)
        self.s.add(m.LearningItemRow(**data))
        return True

    @staticmethod
    def _item(row: m.LearningItemRow) -> LearningItem:
        return LearningItem.model_validate(
            {
                **{c.name: getattr(row, c.name) for c in m.LearningItemRow.__table__.columns},
                "accepted_alternatives": tuple(row.accepted_alternatives),
            }
        )

    def get_item(self, profile_id: str, item_id: str) -> LearningItem | None:
        row = self.s.get(m.LearningItemRow, item_id)
        if row is None or row.profile_id != profile_id:
            return None
        return self._item(row)

    def due_items(self, profile_id: str, now: datetime, limit: int) -> list[LearningItem]:
        if limit <= 0:  # a negative LIMIT in SQLite means "no limit"
            return []
        rows = self.s.scalars(
            select(m.LearningItemRow)
            .where(m.LearningItemRow.profile_id == profile_id)
            .where(m.LearningItemRow.status == "active")
            .where(m.LearningItemRow.due_at <= now)
            .order_by(m.LearningItemRow.due_at)
            .limit(limit)
        )
        return [self._item(r) for r in rows]

    def items_for_profile(self, profile_id: str) -> list[LearningItem]:
        rows = self.s.scalars(
            select(m.LearningItemRow)
            .where(m.LearningItemRow.profile_id == profile_id)
            .where(m.LearningItemRow.status != "deleted")
            .order_by(m.LearningItemRow.due_at)
        )
        return [self._item(r) for r in rows]

    def update_item(self, item_id: str, **values: object) -> None:
        self.s.execute(
            update(m.LearningItemRow).where(m.LearningItemRow.id == item_id).values(**values)
        )

    def add_review_attempt(self, attempt: ReviewAttempt) -> None:
        self.s.add(m.ReviewAttemptRow(**attempt.model_dump(mode="python")))

    def get_review_attempt(self, attempt_id: str) -> ReviewAttempt | None:
        row = self.s.get(m.ReviewAttemptRow, attempt_id)
        return None if row is None else ReviewAttempt.model_validate(row)

    def review_by_key(self, key: str) -> ReviewAttempt | None:
        row = self.s.scalars(
            select(m.ReviewAttemptRow).where(m.ReviewAttemptRow.idempotency_key == key)
        ).first()
        return None if row is None else ReviewAttempt.model_validate(row)

    def update_review_attempt(self, attempt_id: str, **values: object) -> None:
        self.s.execute(
            update(m.ReviewAttemptRow).where(m.ReviewAttemptRow.id == attempt_id).values(**values)
        )

    def reviews_between(self, profile_id: str, start: datetime, end: datetime) -> int:
        return (
            self.s.scalar(
                select(func.count())
                .select_from(m.ReviewAttemptRow)
                .join(m.LearningItemRow, m.ReviewAttemptRow.item_id == m.LearningItemRow.id)
                .where(m.LearningItemRow.profile_id == profile_id)
                .where(m.ReviewAttemptRow.delayed.is_(True))
                .where(m.ReviewAttemptRow.reviewed_at >= start)
                .where(m.ReviewAttemptRow.reviewed_at < end)
            )
            or 0
        )

    def recalled_later_count(self, profile_id: str, lesson_id: str) -> tuple[int, int]:
        """(items from this lesson, items recalled on a delayed, unsupported, correct review)."""
        total = (
            self.s.scalar(
                select(func.count())
                .select_from(m.LearningItemRow)
                .where(m.LearningItemRow.profile_id == profile_id)
                .where(m.LearningItemRow.lesson_id == lesson_id)
            )
            or 0
        )
        recalled = (
            self.s.scalar(
                select(func.count(func.distinct(m.ReviewAttemptRow.item_id)))
                .join(m.LearningItemRow, m.ReviewAttemptRow.item_id == m.LearningItemRow.id)
                .where(m.LearningItemRow.profile_id == profile_id)
                .where(m.LearningItemRow.lesson_id == lesson_id)
                .where(m.ReviewAttemptRow.delayed.is_(True))
                .where(m.ReviewAttemptRow.supported.is_(False))
                .where(m.ReviewAttemptRow.outcome == AttemptOutcome.CORRECT.value)
            )
            or 0
        )
        return total, recalled
