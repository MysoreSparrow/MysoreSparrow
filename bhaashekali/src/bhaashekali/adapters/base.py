"""Provider interfaces (MASTER_BRIEF Appendix G2).

Services depend on these protocols, never on a concrete SDK. Every provider
declares its capabilities, and failures are raised as `BhaasheKaliError` with a
stable code, so callers never have to interpret provider-specific exceptions.
"""

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict

from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.lessons import LessonDraft
from bhaashekali.domain.sources import SourceSegment, SourceVersion


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class ChatMessage(_Frozen):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMRequest(_Frozen):
    messages: tuple[ChatMessage, ...]
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.2


class LLMResult(_Frozen):
    content: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class TranscriptSegment(_Frozen):
    start_seconds: float
    end_seconds: float
    text: str


class TranscriptionResult(_Frozen):
    text: str
    language: Language
    model: str
    segments: tuple[TranscriptSegment, ...] = ()


class SpeechResult(_Frozen):
    audio: bytes
    mime_type: str
    language: Language
    voice: str


class LLMProvider(Protocol):
    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def generate(self, request: LLMRequest) -> LLMResult: ...


class STTProvider(Protocol):
    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def transcribe(self, audio: bytes, language: Language) -> TranscriptionResult:
        """Raises AUDIO_EMPTY for silence; must never manufacture a transcript."""
        ...


class TTSProvider(Protocol):
    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def synthesize(self, text: str, language: Language) -> SpeechResult:
        """Raises UNSUPPORTED_LANGUAGE rather than substituting another language."""
        ...


class LessonBuildRequest(_Frozen):
    """A confirmed source version and its anchors; the builder never sees unconfirmed text."""

    version: SourceVersion
    segments: tuple[SourceSegment, ...]


class LessonBuilder(Protocol):
    @property
    def name(self) -> str: ...

    def build(self, request: LessonBuildRequest) -> LessonDraft:
        """Returns a draft; the service validates it before anything is stored."""
        ...
