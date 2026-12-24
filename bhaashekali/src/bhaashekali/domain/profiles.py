"""Household learner profiles and the policy each mode enforces (CR-01, CR-02).

The policy lives in code so a child profile cannot gain open chat, source import or
audio retention through a UI bug or a settings change.
"""

from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from bhaashekali.domain.contracts import Language, SupportLevel

DEFAULT_TIMEZONE = "Europe/Zurich"
PLAY_SESSION_MINUTES = 10


class LearnerMode(StrEnum):
    PLAY = "play"  # child: prepared content only
    GUIDED = "guided"  # lesson companion with high support
    INDEPENDENT = "independent"  # French first, help on request


class TutorCharacter(StrEnum):
    """Original AI characters. Never a real person (CR-02)."""

    MEERA = "meera"
    PRAKASH_SIR = "prakash_sir"
    ARJUN = "arjun"
    GUBBI = "gubbi"


DEFAULT_TUTOR: dict[LearnerMode, TutorCharacter] = {
    LearnerMode.PLAY: TutorCharacter.GUBBI,
    LearnerMode.GUIDED: TutorCharacter.PRAKASH_SIR,
    LearnerMode.INDEPENDENT: TutorCharacter.MEERA,
}

DEFAULT_SUPPORT: dict[LearnerMode, SupportLevel] = {
    LearnerMode.PLAY: SupportLevel.HIGH,
    LearnerMode.GUIDED: SupportLevel.HIGH,
    LearnerMode.INDEPENDENT: SupportLevel.LOW,
}


class ProfilePolicy(BaseModel):
    model_config = ConfigDict(frozen=True)

    free_form_chat: bool
    can_import_sources: bool
    allows_audio_retention: bool
    session_limit_minutes: int | None
    parent_lock_to_exit: bool


_POLICIES = {
    LearnerMode.PLAY: ProfilePolicy(
        free_form_chat=False,
        can_import_sources=False,
        allows_audio_retention=False,
        session_limit_minutes=PLAY_SESSION_MINUTES,
        parent_lock_to_exit=True,
    ),
    LearnerMode.GUIDED: ProfilePolicy(
        free_form_chat=True,
        can_import_sources=True,
        allows_audio_retention=True,
        session_limit_minutes=None,
        parent_lock_to_exit=False,
    ),
    LearnerMode.INDEPENDENT: ProfilePolicy(
        free_form_chat=True,
        can_import_sources=True,
        allows_audio_retention=True,
        session_limit_minutes=None,
        parent_lock_to_exit=False,
    ),
}


def policy_for(mode: LearnerMode) -> ProfilePolicy:
    return _POLICIES[mode]


class LearnerProfile(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    display_name: str = Field(min_length=1, max_length=40)
    mode: LearnerMode
    bridge_language: Language
    tutor_character: TutorCharacter
    support_level: SupportLevel
    timezone: str
    created_at: datetime

    @field_validator("display_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("display_name must not be blank")
        return value

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown timezone: {value}") from exc
        return value

    @property
    def is_child(self) -> bool:
        return self.mode is LearnerMode.PLAY

    @property
    def policy(self) -> ProfilePolicy:
        return policy_for(self.mode)
