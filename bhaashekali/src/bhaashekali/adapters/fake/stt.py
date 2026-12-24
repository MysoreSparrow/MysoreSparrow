from collections.abc import Mapping

from bhaashekali.adapters.base import TranscriptionResult, TranscriptSegment
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode


class FakeSTT:
    """Maps known audio payloads to fixture transcripts.

    Empty or all-zero audio counts as silence and raises AUDIO_EMPTY, matching the
    contract that a transcription provider never manufactures text for silence.
    """

    model = "fake-stt"

    def __init__(
        self,
        transcripts: Mapping[bytes, str] | None = None,
        default: str = "Bonjour, je voudrais prendre rendez-vous.",
    ) -> None:
        self._transcripts = dict(transcripts or {})
        self._default = default

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.model,
            kind="stt",
            languages=frozenset({Language.FRENCH}),
            execution="local",
            max_input_seconds=90,
        )

    def transcribe(self, audio: bytes, language: Language) -> TranscriptionResult:
        if not self.capabilities.supports(language):
            raise BhaasheKaliError(ErrorCode.UNSUPPORTED_LANGUAGE, f"fake STT: {language}")
        if not audio.strip(b"\x00"):
            raise BhaasheKaliError(ErrorCode.AUDIO_EMPTY, "fake STT: silent audio")
        text = self._transcripts.get(audio, self._default)
        return TranscriptionResult(
            text=text,
            language=language,
            model=self.model,
            segments=(TranscriptSegment(start_seconds=0.0, end_seconds=1.0, text=text),),
        )
