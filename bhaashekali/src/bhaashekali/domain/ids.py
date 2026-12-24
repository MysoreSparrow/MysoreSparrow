import uuid
from datetime import UTC, datetime


def new_id() -> str:
    """Stable opaque identifier (32 hex characters)."""
    return uuid.uuid4().hex


def utc_now() -> datetime:
    """Timezone-aware UTC. All timestamps are stored in UTC."""
    return datetime.now(UTC)
