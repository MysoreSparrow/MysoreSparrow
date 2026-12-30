from bhaashekali.application.base import Clock, ServiceBase, invalid, not_allowed
from bhaashekali.config import LimitSettings
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.sources import (
    CONFIRMED_STATUSES,
    DEFAULT_RETENTION_POLICY,
    AnchorPrecision,
    ProvenanceKind,
    Source,
    SourceImportRequest,
    SourceKind,
    SourceSegment,
    SourceStatus,
    SourceVersion,
    content_hash,
    normalise_text,
    segment_text,
)
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found


class SourceService(ServiceBase):
    def __init__(self, db: Database, limits: LimitSettings, clock: Clock = utc_now) -> None:
        super().__init__(db, clock)
        self._limits = limits

    def import_source(self, profile_id: str, request: SourceImportRequest) -> Source:
        return self._import(profile_id, request, prepared=False)

    def install_prepared(self, profile_id: str, request: SourceImportRequest) -> Source:
        """Content installed by the household for a profile, e.g. prepared child lessons.

        A child profile cannot import its own sources; an adult installs prepared material.
        """
        return self._import(profile_id, request, prepared=True)

    def _import(self, profile_id: str, request: SourceImportRequest, *, prepared: bool) -> Source:
        with self._db.session() as session:
            store = Store(session)
            profile = self.profile_of(store, profile_id)
            if not prepared and not profile.policy.can_import_sources:
                raise not_allowed("this profile cannot import sources")
            if request.text is not None and len(request.text) > self._limits.max_source_chars:
                raise BhaasheKaliError(ErrorCode.MEDIA_LIMIT_EXCEEDED, "source text too long")
            now = self._clock()
            is_link = request.kind is SourceKind.LINK
            source = Source(
                id=new_id(),
                owner_profile_id=profile_id,
                kind=request.kind,
                original_url=request.original_url,
                title=request.title,
                creator=request.creator,
                access_basis=request.access_basis,
                status=SourceStatus.REGISTERED if is_link else SourceStatus.NEEDS_CONFIRMATION,
                retention_policy=DEFAULT_RETENTION_POLICY,
                draft_text=None if is_link else request.text,
                draft_provenance=None if is_link else request.provenance,
                created_at=now,
                updated_at=now,
            )
            store.add_source(source)
            return source

    def get(self, profile_id: str, source_id: str) -> Source:
        with self._db.session() as session:
            source = Store(session).get_source(profile_id, source_id)
            if source is None or source.status is SourceStatus.DELETED:
                raise not_found()
            return source

    def list(self, profile_id: str) -> list[Source]:
        with self._db.session() as session:
            return Store(session).list_sources(profile_id)

    def latest_version(self, profile_id: str, source_id: str) -> SourceVersion | None:
        with self._db.session() as session:
            store = Store(session)
            if store.get_source(profile_id, source_id) is None:
                raise not_found()
            return store.latest_version(source_id)

    def confirm(self, profile_id: str, source_id: str, *, text: str | None = None) -> SourceVersion:
        """Confirm the draft (optionally edited by the learner) as version 1."""
        with self._db.session() as session:
            store = Store(session)
            source = store.get_source(profile_id, source_id)
            if source is None or source.status is SourceStatus.DELETED:
                raise not_found()
            if source.status is not SourceStatus.NEEDS_CONFIRMATION or source.draft_text is None:
                raise BhaasheKaliError(ErrorCode.SOURCE_NOT_CONFIRMED, "nothing to confirm")
            if source.draft_provenance is None:
                raise invalid("draft has no provenance")
            chosen = source.draft_text if text is None else text
            edited = normalise_text(chosen) != normalise_text(source.draft_text)
            version = self._new_version(
                store, source, chosen, source.draft_provenance, edited, number=1, previous=None
            )
            store.update_source(
                source_id,
                status=SourceStatus.CONFIRMED.value,
                draft_text=None,
                updated_at=self._clock(),
            )
            return version

    def correct(self, profile_id: str, source_id: str, new_text: str) -> SourceVersion:
        """A later correction creates a new version and marks existing lessons stale."""
        with self._db.session() as session:
            store = Store(session)
            source = store.get_source(profile_id, source_id)
            if source is None or source.status not in CONFIRMED_STATUSES:
                raise BhaasheKaliError(
                    ErrorCode.SOURCE_NOT_CONFIRMED, "no confirmed text to correct"
                )
            current = store.latest_version(source_id)
            if current is None:
                raise BhaasheKaliError(ErrorCode.SOURCE_NOT_CONFIRMED, "no confirmed version")
            if normalise_text(new_text) == current.confirmed_text:
                raise invalid("the corrected text is the same as the confirmed text")
            version = self._new_version(
                store,
                source,
                new_text,
                current.provenance_kind,
                True,
                number=current.version_number + 1,
                previous=current.id,
            )
            now = self._clock()
            store.mark_lessons_stale(source_id, now)
            store.update_source(source_id, status=SourceStatus.CONFIRMED.value, updated_at=now)
            return version

    def delete(self, profile_id: str, source_id: str) -> None:
        with self._db.session() as session:
            store = Store(session)
            if store.get_source(profile_id, source_id) is None:
                raise not_found()
            store.delete_source_content(source_id)
            store.update_source(
                source_id,
                status=SourceStatus.DELETED.value,
                draft_text=None,
                original_url=None,
                updated_at=self._clock(),
            )

    def _new_version(
        self,
        store: Store,
        source: Source,
        text: str,
        provenance: ProvenanceKind,
        edited: bool,
        *,
        number: int,
        previous: str | None,
    ) -> SourceVersion:
        normalised = normalise_text(text)
        if not normalised:
            raise invalid("the text is empty")
        if len(normalised) > self._limits.max_source_chars:
            raise BhaasheKaliError(ErrorCode.MEDIA_LIMIT_EXCEEDED, "source text too long")
        version = SourceVersion(
            id=new_id(),
            source_id=source.id,
            version_number=number,
            confirmed_text=normalised,
            content_hash=content_hash(normalised),
            provenance_kind=provenance,
            edited_by_learner=edited,
            previous_version_id=previous,
            confirmed_at=self._clock(),
        )
        segments = [
            SourceSegment(
                id=new_id(),
                version_id=version.id,
                start_offset=start,
                end_offset=end,
                anchor_precision=AnchorPrecision.EXACT,
            )
            for start, end in segment_text(normalised)
        ]
        store.add_version(version, segments)
        return version
