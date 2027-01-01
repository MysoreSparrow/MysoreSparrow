"""Gemini speech: text to speech and speech to text over the Gemini API.

Remote providers: only for adult profiles and only when hybrid privacy names "gemini". Speech to
text reports what was understood and never scores pronunciation. Silence is never turned into
words. The key is sent in a header and never appears in an error message.
"""

import base64
import io
import wave
from typing import Any

import httpx

from bhaashekali.adapters.base import SpeechResult, TranscriptionResult
from bhaashekali.adapters.remote import post_json
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
NO_SPEECH = "NO_SPEECH"
_LANGUAGE_NAME = {Language.FRENCH: "French", Language.ENGLISH: "English"}
_PCM_RATE = 24_000  # Gemini speech comes back as raw 16-bit mono PCM at 24 kHz

_AUDIO_MAGIC = (
    (b"RIFF", "audio/wav"),
    (b"OggS", "audio/ogg"),
    (b"\x1a\x45\xdf\xa3", "audio/webm"),
    (b"fLaC", "audio/flac"),
    (b"ID3", "audio/mp3"),
)


def sniff_audio_type(audio: bytes) -> str:
    for magic, mime in _AUDIO_MAGIC:
        if audio.startswith(magic):
            return mime
    return "audio/wav"


def _wav(pcm: bytes, rate: int = _PCM_RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)
    return buffer.getvalue()


class _Gemini:
    def __init__(
        self, api_key: str, timeout_seconds: float, client: httpx.Client | None, base_url: str
    ) -> None:
        if not api_key.strip():
            raise BhaasheKaliError(ErrorCode.PROVIDER_NOT_CONFIGURED, "gemini api key is empty")
        self._headers = {"x-goog-api-key": api_key, "content-type": "application/json"}
        self._client = client or httpx.Client(timeout=timeout_seconds, follow_redirects=False)
        self._base = base_url.rstrip("/")

    def _generate(self, model: str, body: dict[str, Any]) -> dict[str, Any]:
        return post_json(
            self._client,
            f"{self._base}/models/{model}:generateContent",
            self._headers,
            body,
            name="gemini",
            not_found_hint="check the model name",
        )

    @staticmethod
    def _part(data: dict[str, Any]) -> dict[str, Any]:
        try:
            part = data["candidates"][0]["content"]["parts"][0]
        except (KeyError, IndexError, TypeError) as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable gemini response") from exc
        if not isinstance(part, dict):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable gemini response")
        return part


class GeminiTTS(_Gemini):
    def __init__(
        self,
        api_key: str,
        model: str,
        voice: str,
        timeout_seconds: float = 60.0,
        client: httpx.Client | None = None,
        base_url: str = GEMINI_API_BASE,
    ) -> None:
        super().__init__(api_key, timeout_seconds, client, base_url)
        self._model = model
        self._voice = voice

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=f"gemini:{self._model}",
            kind="tts",
            languages=frozenset({Language.FRENCH, Language.ENGLISH}),
            execution="remote",
        )

    def synthesize(self, text: str, language: Language) -> SpeechResult:
        if not self.capabilities.supports(language):
            raise BhaasheKaliError(ErrorCode.UNSUPPORTED_LANGUAGE, f"gemini tts: {language}")
        if not text.strip():
            raise BhaasheKaliError(ErrorCode.INVALID_INPUT, "nothing to say")
        data = self._generate(
            self._model,
            {
                "contents": [{"parts": [{"text": text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self._voice}}
                    },
                },
            },
        )
        blob = self._part(data).get("inlineData") or {}
        try:
            pcm = base64.b64decode(blob["data"], validate=True)
        except (KeyError, ValueError, TypeError) as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "gemini returned no audio") from exc
        if not pcm:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "gemini returned no audio")
        return SpeechResult(
            audio=_wav(pcm), mime_type="audio/wav", language=language, voice=self._voice
        )


class GeminiSTT(_Gemini):
    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float = 60.0,
        client: httpx.Client | None = None,
        base_url: str = GEMINI_API_BASE,
    ) -> None:
        super().__init__(api_key, timeout_seconds, client, base_url)
        self._model = model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=f"gemini:{self._model}",
            kind="stt",
            languages=frozenset({Language.FRENCH, Language.ENGLISH}),
            execution="remote",
            max_input_seconds=90,
        )

    def transcribe(self, audio: bytes, language: Language) -> TranscriptionResult:
        if not self.capabilities.supports(language):
            raise BhaasheKaliError(ErrorCode.UNSUPPORTED_LANGUAGE, f"gemini stt: {language}")
        if not audio.strip(b"\x00"):
            raise BhaasheKaliError(ErrorCode.AUDIO_EMPTY, "gemini stt: silent audio")
        prompt = (
            f"Transcribe the {_LANGUAGE_NAME[language]} speech in this audio exactly as spoken. "
            "Write only the words you hear, with no comments, no translation and no corrections. "
            f"If there is no clear speech, reply with exactly {NO_SPEECH}."
        )
        data = self._generate(
            self._model,
            {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {
                                "inlineData": {
                                    "mimeType": sniff_audio_type(audio),
                                    "data": base64.b64encode(audio).decode(),
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0},
            },
        )
        text = self._part(data).get("text")
        if not isinstance(text, str):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "gemini returned no text")
        text = text.strip()
        if not text or NO_SPEECH in text:
            raise BhaasheKaliError(ErrorCode.AUDIO_EMPTY, "gemini stt: no speech heard")
        return TranscriptionResult(text=text, language=language, model=self._model)
