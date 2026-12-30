from bhaashekali.application.base import ServiceBase
from bhaashekali.domain.contracts import Language, SupportLevel
from bhaashekali.domain.ids import new_id
from bhaashekali.domain.profiles import (
    DEFAULT_SUPPORT,
    DEFAULT_TIMEZONE,
    DEFAULT_TUTOR,
    LearnerMode,
    LearnerProfile,
    TutorCharacter,
)
from bhaashekali.storage.repositories import Store


class ProfileService(ServiceBase):
    def create(
        self,
        *,
        display_name: str,
        mode: LearnerMode,
        bridge_language: Language = Language.KANNADA,
        tutor_character: TutorCharacter | None = None,
        support_level: SupportLevel | None = None,
        timezone: str = DEFAULT_TIMEZONE,
    ) -> LearnerProfile:
        profile = LearnerProfile(
            id=new_id(),
            display_name=display_name,
            mode=mode,
            bridge_language=bridge_language,
            tutor_character=tutor_character or DEFAULT_TUTOR[mode],
            support_level=support_level or DEFAULT_SUPPORT[mode],
            timezone=timezone,
            created_at=self._clock(),
        )
        with self._db.session() as session:
            Store(session).add_profile(profile)
        return profile

    def get(self, profile_id: str) -> LearnerProfile:
        with self._db.session() as session:
            return self.profile_of(Store(session), profile_id)

    def list(self) -> list[LearnerProfile]:
        with self._db.session() as session:
            return Store(session).list_profiles()
