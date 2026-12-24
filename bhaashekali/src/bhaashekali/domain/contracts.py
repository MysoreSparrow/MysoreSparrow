"""Typed contracts shared across services (MASTER_BRIEF §10).

Only the contracts needed so far live here; lesson, tutor and attempt contracts
arrive with the tickets that use them.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Language(StrEnum):
    FRENCH = "fr"
    KANNADA = "kn"
    ENGLISH = "en"


class SupportLevel(StrEnum):
    """How much Kannada/English help is offered. User-controlled, never inferred."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ProviderCapabilities(BaseModel):
    """What an adapter declares about itself. Routing consults this before any call."""

    model_config = ConfigDict(frozen=True)

    name: str
    kind: Literal["llm", "stt", "tts"]
    languages: frozenset[Language]
    execution: Literal["local", "remote"]
    structured_output: bool = False
    max_input_seconds: float | None = None

    def supports(self, language: Language) -> bool:
        return language in self.languages
