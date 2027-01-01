"""Listening and speaking for adult profiles.

Reading aloud only ever speaks text the learner can already see on the step. Speaking turns a
short recording into text to put in the answer box ("I understood ..."): it never judges
pronunciation, and the recording is not stored. A cloud speech provider is refused for the child
profile before any request leaves the server.
"""

import hashlib
from pathlib import Path

from bhaashekali.adapters.base import SpeechResult, STTProvider, TTSProvider
from bhaashekali.application.base import Clock, ServiceBase, invalid, not_allowed
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.domain.contracts import Language
from bhaashekali.domain.ids import utc_now
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store

MAX_AUDIO_BYTES = 8 * 1024 * 1024
MAX_SPOKEN_CHARS = 600


def is_real(provider: STTProvider | TTSProvider) -> bool:
    return not provider.capabilities.name.startswith("fake")


class SpeechService(ServiceBase):
    def __init__(
        self,
        db: Database,
        lessons: LessonService,
        stt: STTProvider,
        tts: TTSProvider,
        cache_dir: Path,
        clock: Clock = utc_now,
    ) -> None:
        super().__init__(db, clock)
        self._lessons = lessons
        self._stt = stt
        self._tts = tts
        self._cache = cache_dir

    def features(self, profile_id: str) -> tuple[bool, bool]:
        """(can listen, can speak) for this profile. A fake provider offers nothing to the user."""
        with self._db.session() as session:
            child = self.profile_of(Store(session), profile_id).is_child
        return (
            self._usable(self._tts, child=child),
            self._usable(self._stt, child=child),
        )

    @staticmethod
    def _usable(provider: STTProvider | TTSProvider, *, child: bool) -> bool:
        remote = provider.capabilities.execution == "remote"
        return is_real(provider) and not (child and remote)

    def say(self, profile_id: str, lesson_id: str, index: int) -> SpeechResult:
        self._lessons.require_startable(profile_id, lesson_id)
        if not self.features(profile_id)[0]:
            raise not_allowed("reading aloud is not available for this profile")
        steps = self._lessons.learner_lesson(profile_id, lesson_id).steps
        text = (steps[index].context_text or "").strip() if 0 <= index < len(steps) else ""
        if not text:
            raise invalid("this step has nothing to read aloud")
        text = text[:MAX_SPOKEN_CHARS]
        caps = self._tts.capabilities
        key = hashlib.sha256(f"{caps.name}\0{text}".encode()).hexdigest()[:40]
        cached = self._cache / f"{key}.wav"
        if cached.exists():
            return SpeechResult(
                audio=cached.read_bytes(),
                mime_type="audio/wav",
                language=Language.FRENCH,
                voice=caps.name,
            )
        result = self._tts.synthesize(text, Language.FRENCH)
        if result.mime_type == "audio/wav":
            self._cache.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(result.audio)
        return result

    def listen(self, profile_id: str, audio: bytes) -> str:
        """What was understood, as text. The audio is neither stored nor logged."""
        if not self.features(profile_id)[1]:
            raise not_allowed("speaking is not available for this profile")
        if not audio:
            raise invalid("no recording was received")
        if len(audio) > MAX_AUDIO_BYTES:
            raise invalid("the recording is too long")
        return self._stt.transcribe(audio, Language.FRENCH).text
