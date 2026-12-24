"""Sources, versions and anchors (MASTER_BRIEF §5, §9, §12.1).

A link alone is metadata. Lesson building needs a *confirmed* source version, and
text offsets always refer to the normalised text stored in that version.
"""

import hashlib
import re
import unicodedata
from datetime import datetime
from enum import StrEnum
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Hosts a learner may register as a lesson link. The server never fetches these.
ALLOWED_LINK_HOSTS = frozenset({"www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be"})
DEFAULT_RETENTION_POLICY = "keep_until_deleted"


class SourceKind(StrEnum):
    LINK = "link"
    PASTED_TEXT = "pasted_text"
    LEARNER_NOTES = "learner_notes"


class AccessBasis(StrEnum):
    LINK_ONLY = "link_only"
    LEARNER_NOTES = "learner_notes"
    CREATOR_PROVIDED = "creator_provided"
    LICENSED_OR_AUTHORISED = "licensed_or_authorised"


class ProvenanceKind(StrEnum):
    """What the stored text is. Notes are never presented as a teacher's transcript."""

    PASTED_TEXT = "pasted_text"
    LEARNER_NOTES = "learner_notes"


class SourceStatus(StrEnum):
    REGISTERED = "registered"
    EXTRACTING = "extracting"
    NEEDS_CONFIRMATION = "needs_confirmation"
    CONFIRMED = "confirmed"
    BUILDING = "building"
    READY = "ready"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"
    DELETED = "deleted"


# Statuses in which a confirmed version exists and is the one in force.
CONFIRMED_STATUSES = frozenset(
    {
        SourceStatus.CONFIRMED,
        SourceStatus.BUILDING,
        SourceStatus.READY,
        SourceStatus.NEEDS_REVIEW,
    }
)

_BASIS_FOR_PROVENANCE: dict[ProvenanceKind, frozenset[AccessBasis]] = {
    ProvenanceKind.PASTED_TEXT: frozenset(
        {AccessBasis.CREATOR_PROVIDED, AccessBasis.LICENSED_OR_AUTHORISED}
    ),
    ProvenanceKind.LEARNER_NOTES: frozenset({AccessBasis.LEARNER_NOTES}),
}


def check_basis(provenance: ProvenanceKind, basis: AccessBasis) -> None:
    if basis not in _BASIS_FOR_PROVENANCE[provenance]:
        raise ValueError(f"access basis {basis.value!r} does not fit {provenance.value!r} text")


def normalise_text(text: str) -> str:
    """NFC, LF newlines, trimmed. Offsets and hashes refer to this form."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def content_hash(normalised_text: str) -> str:
    return hashlib.sha256(normalised_text.encode("utf-8")).hexdigest()


_SENTENCE_BREAK = re.compile(r"(?<=[.!?…])\s+|\n+")


def segment_text(normalised_text: str) -> list[tuple[int, int]]:
    """Sentence/line spans as (start, end) offsets into the normalised text."""
    spans: list[tuple[int, int]] = []
    start = 0
    for match in _SENTENCE_BREAK.finditer(normalised_text):
        if match.start() > start:
            spans.append((start, match.start()))
        start = match.end()
    if start < len(normalised_text):
        spans.append((start, len(normalised_text)))
    return spans


def validate_link_url(url: str) -> str:
    """HTTPS to an allowlisted host, no credentials. Returns the trimmed URL."""
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise ValueError("only https links are accepted")
    if parts.username is not None or parts.password is not None:
        raise ValueError("links must not contain credentials")
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError("invalid port in link") from exc
    if port not in (None, 443):
        raise ValueError("unexpected port in link")
    if (parts.hostname or "") not in ALLOWED_LINK_HOSTS:
        raise ValueError("link host is not on the allowlist")
    return url


class SourceImportRequest(BaseModel):
    """Learner-supplied registration of a source (MASTER_BRIEF §10)."""

    model_config = ConfigDict(frozen=True)

    kind: SourceKind
    title: str = Field(min_length=1, max_length=120)
    creator: str | None = Field(default=None, max_length=120)
    original_url: str | None = None
    text: str | None = None
    access_basis: AccessBasis

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @field_validator("original_url")
    @classmethod
    def _url_allowed(cls, value: str | None) -> str | None:
        return None if value is None else validate_link_url(value)

    @model_validator(mode="after")
    def _compatible_fields(self) -> Self:
        has_text = self.text is not None and bool(self.text.strip())
        if self.kind is SourceKind.LINK:
            if self.original_url is None:
                raise ValueError("a link source needs original_url")
            if self.text is not None:
                raise ValueError("a link source carries no text; submit notes or text separately")
            if self.access_basis is not AccessBasis.LINK_ONLY:
                raise ValueError("a link source has access basis 'link_only'")
        else:
            if not has_text:
                raise ValueError(f"a {self.kind.value} source needs text")
            check_basis(self.provenance, self.access_basis)
        return self

    @property
    def provenance(self) -> ProvenanceKind:
        if self.kind is SourceKind.PASTED_TEXT:
            return ProvenanceKind.PASTED_TEXT
        if self.kind is SourceKind.LEARNER_NOTES:
            return ProvenanceKind.LEARNER_NOTES
        raise ValueError("a link source has no text provenance")


class Source(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    owner_profile_id: str
    kind: SourceKind
    original_url: str | None
    title: str
    creator: str | None
    access_basis: AccessBasis
    status: SourceStatus
    retention_policy: str
    draft_text: str | None
    draft_provenance: ProvenanceKind | None
    created_at: datetime
    updated_at: datetime


class SourceVersion(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    source_id: str
    version_number: int
    confirmed_text: str
    content_hash: str
    provenance_kind: ProvenanceKind
    edited_by_learner: bool
    previous_version_id: str | None
    confirmed_at: datetime


class AnchorPrecision(StrEnum):
    EXACT = "exact"
    APPROXIMATE = "approximate"


class SourceSegment(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    version_id: str
    start_offset: int
    end_offset: int
    anchor_precision: AnchorPrecision

    def text_in(self, version: SourceVersion) -> str:
        return version.confirmed_text[self.start_offset : self.end_offset]
