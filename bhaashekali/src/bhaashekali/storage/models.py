"""Table definitions. Enum columns hold plain strings; the domain layer validates them."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from bhaashekali.storage.database import UTCDateTime


class Base(DeclarativeBase):
    pass


def _pk() -> Mapped[str]:
    return mapped_column(String(32), primary_key=True)


class ProfileRow(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = _pk()
    display_name: Mapped[str] = mapped_column(String(40))
    mode: Mapped[str] = mapped_column(String(16))
    bridge_language: Mapped[str] = mapped_column(String(8))
    tutor_character: Mapped[str] = mapped_column(String(24))
    support_level: Mapped[str] = mapped_column(String(8))
    timezone: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SourceRow(Base):
    __tablename__ = "sources"

    id: Mapped[str] = _pk()
    owner_profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    original_url: Mapped[str | None] = mapped_column(String(500))
    title: Mapped[str] = mapped_column(String(120))
    creator: Mapped[str | None] = mapped_column(String(120))
    access_basis: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24))
    retention_policy: Mapped[str] = mapped_column(String(32))
    draft_text: Mapped[str | None] = mapped_column(Text)
    draft_provenance: Mapped[str | None] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SourceVersionRow(Base):
    __tablename__ = "source_versions"
    __table_args__ = (UniqueConstraint("source_id", "version_number"),)

    id: Mapped[str] = _pk()
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    version_number: Mapped[int] = mapped_column(Integer)
    confirmed_text: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    provenance_kind: Mapped[str] = mapped_column(String(24))
    edited_by_learner: Mapped[bool] = mapped_column(Boolean)
    previous_version_id: Mapped[str | None] = mapped_column(String(32))
    confirmed_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SourceSegmentRow(Base):
    __tablename__ = "source_segments"

    id: Mapped[str] = _pk()
    version_id: Mapped[str] = mapped_column(ForeignKey("source_versions.id"), index=True)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    anchor_precision: Mapped[str] = mapped_column(String(12))


class LessonRow(Base):
    __tablename__ = "lessons"

    id: Mapped[str] = _pk()
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), index=True)
    source_version_id: Mapped[str] = mapped_column(ForeignKey("source_versions.id"))
    version_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    objective: Mapped[str] = mapped_column(String(300))
    difficulty_hint: Mapped[str] = mapped_column(String(16))
    builder: Mapped[str] = mapped_column(String(64))
    # Full lesson (steps, answer keys, hints) as JSON. Server-side only.
    body_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = _pk()
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id"), index=True)
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="SET NULL"))
    mode: Mapped[str] = mapped_column(String(8))
    state: Mapped[str] = mapped_column(String(8))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class SessionEventRow(Base):
    __tablename__ = "session_events"
    __table_args__ = (Index("ix_events_session_step", "session_id", "step_id"),)

    id: Mapped[str] = _pk()
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    step_id: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(8))
    hint_number: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class AttemptRow(Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_session_step", "session_id", "step_id"),)

    id: Mapped[str] = _pk()
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    lesson_id: Mapped[str] = mapped_column(String(32))
    step_id: Mapped[str] = mapped_column(String(32))
    retry_index: Mapped[int] = mapped_column(Integer)
    answer_text: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(String(10))
    rationale: Mapped[str] = mapped_column(Text)
    hints_used: Mapped[int] = mapped_column(Integer)
    answer_revealed: Mapped[bool] = mapped_column(Boolean)
    rubric_version: Mapped[str | None] = mapped_column(String(32))
    review_flag: Mapped[bool] = mapped_column(Boolean)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime())


class LearningItemRow(Base):
    __tablename__ = "learning_items"
    __table_args__ = (UniqueConstraint("profile_id", "lesson_id", "candidate_id"),)

    id: Mapped[str] = _pk()
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id"), index=True)
    lesson_id: Mapped[str | None] = mapped_column(ForeignKey("lessons.id", ondelete="SET NULL"))
    candidate_id: Mapped[str] = mapped_column(String(32))
    skill_id: Mapped[str] = mapped_column(String(64))
    prompt: Mapped[str] = mapped_column(Text)
    target: Mapped[str] = mapped_column(Text)
    accepted_alternatives: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10))
    stage: Mapped[int] = mapped_column(Integer)
    interval_days: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    policy_version: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    last_reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ReviewAttemptRow(Base):
    __tablename__ = "review_attempts"

    id: Mapped[str] = _pk()
    item_id: Mapped[str] = mapped_column(ForeignKey("learning_items.id"), index=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    response: Mapped[str] = mapped_column(Text)
    initial_outcome: Mapped[str] = mapped_column(String(10))
    outcome: Mapped[str] = mapped_column(String(10))
    graded_by: Mapped[str] = mapped_column(String(24))
    supported: Mapped[bool] = mapped_column(Boolean)
    delayed: Mapped[bool] = mapped_column(Boolean)
    stage_before: Mapped[int] = mapped_column(Integer)
    interval_days_before: Mapped[int] = mapped_column(Integer)
    due_before: Mapped[datetime] = mapped_column(UTCDateTime())
    stage_after: Mapped[int] = mapped_column(Integer)
    interval_days_after: Mapped[int] = mapped_column(Integer)
    due_after: Mapped[datetime] = mapped_column(UTCDateTime())
    policy_version: Mapped[str] = mapped_column(String(16))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime())
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
