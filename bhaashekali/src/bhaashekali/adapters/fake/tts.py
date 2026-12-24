import io
import wave
from collections.abc import Iterable

from bhaashekali.adapters.base import SpeechResult
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode

_SAMPLE_RATE = 16_000


class FakeTTS:
    """Returns a short silent WAV whose length depends only on the text.

    French only by default, mirroring the baseline: Kannada speech is an optional
    extension, so a Kannada segment raises UNSUPPORTED_LANGUAGE instead of being
    read out by a French voice.
    """

    model = "fake-tts"
    voice = "fake-fr"

    def __init__(self, languages: Iterable[Language] = (Language.FRENCH,)) -> None:
        self._languages = frozenset(languages)

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.model, kind="tts", languages=self._languages, execution="local"
        )

    def synthesize(self, text: str, language: Language) -> SpeechResult:
        if not self.capabilities.supports(language):
            raise BhaasheKaliError(ErrorCode.UNSUPPORTED_LANGUAGE, f"fake TTS: {language}")
        frames = _SAMPLE_RATE // 100 * max(1, len(text))  # 10 ms of silence per character
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(_SAMPLE_RATE)
            wav.writeframes(b"\x00\x00" * frames)
        return SpeechResult(
            audio=buffer.getvalue(), mime_type="audio/wav", language=language, voice=self.voice
        )
