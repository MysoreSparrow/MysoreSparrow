from collections.abc import Callable
from datetime import datetime

from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import utc_now
from bhaashekali.domain.profiles import LearnerProfile
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found

Clock = Callable[[], datetime]


class ServiceBase:
    def __init__(self, db: Database, clock: Clock = utc_now) -> None:
        self._db = db
        self._clock = clock

    @staticmethod
    def profile_of(store: Store, profile_id: str) -> LearnerProfile:
        profile = store.get_profile(profile_id)
        if profile is None:
            raise not_found()
        return profile


def invalid(detail: str) -> BhaasheKaliError:
    return BhaasheKaliError(ErrorCode.INVALID_INPUT, detail)


def not_allowed(detail: str) -> BhaasheKaliError:
    return BhaasheKaliError(ErrorCode.ACTION_NOT_ALLOWED, detail)
