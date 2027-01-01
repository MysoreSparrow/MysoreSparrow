"""Builds the object graph. Providers come only from settings: a provider that is configured
but not built raises a visible error, and there is never a silent fallback to another one."""

from dataclasses import dataclass

from bhaashekali.adapters.base import LessonBuilder, LLMProvider, STTProvider, TTSProvider
from bhaashekali.adapters.fake import FakeLLM, FakeSTT, FakeTTS, FixtureLessonBuilder
from bhaashekali.adapters.gemini import GeminiSTT, GeminiTTS
from bhaashekali.adapters.llm_lesson_builder import LLMLessonBuilder
from bhaashekali.adapters.ollama import OllamaLLM
from bhaashekali.adapters.runpod import RunpodLLM
from bhaashekali.application.attempt_service import AttemptService
from bhaashekali.application.base import Clock
from bhaashekali.application.health_service import HealthService
from bhaashekali.application.lesson_service import LessonService
from bhaashekali.application.profile_service import ProfileService
from bhaashekali.application.progress_service import ProgressService
from bhaashekali.application.review_service import ReviewService
from bhaashekali.application.session_service import SessionService
from bhaashekali.application.source_service import SourceService
from bhaashekali.application.speech_service import SpeechService
from bhaashekali.config import Settings
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import utc_now
from bhaashekali.domain.profiles import LearnerMode, LearnerProfile
from bhaashekali.domain.sources import AccessBasis, SourceImportRequest, SourceKind
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import upgrade_to_head

DB_FILENAME = "bhaashekali.db"


@dataclass(frozen=True)
class Providers:
    llm: LLMProvider
    stt: STTProvider
    tts: TTSProvider
    lesson_builder: LessonBuilder


@dataclass(frozen=True)
class Services:
    settings: Settings
    db: Database
    providers: Providers
    profiles: ProfileService
    sources: SourceService
    lessons: LessonService
    sessions: SessionService
    attempts: AttemptService
    reviews: ReviewService
    progress: ProgressService
    health: HealthService
    speech: SpeechService


def build_providers(settings: Settings) -> Providers:
    m = settings.models
    for kind, provider in (("stt", m.stt_provider), ("tts", m.tts_provider)):
        if provider not in ("fake", "gemini"):
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED,
                f"{kind} provider {provider!r} is selected but its adapter is not built yet",
            )
    stt: STTProvider = FakeSTT()
    tts: TTSProvider = FakeTTS()
    gemini_key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    if m.stt_provider == "gemini":
        assert m.stt_model  # guaranteed by settings validation
        stt = GeminiSTT(gemini_key, m.stt_model, settings.reliability.provider_timeout_seconds)
    if m.tts_provider == "gemini":
        assert m.tts_voice  # guaranteed by settings validation
        tts = GeminiTTS(
            gemini_key, m.tts_model, m.tts_voice, settings.reliability.provider_timeout_seconds
        )
    llm: LLMProvider
    builder: LessonBuilder
    if m.llm_provider == "ollama":
        assert m.llm_model  # guaranteed by settings validation
        llm = OllamaLLM(m.ollama_host, m.llm_model, m.llm_timeout_seconds)
        builder = LLMLessonBuilder(llm, repair_attempts=settings.reliability.output_repair_attempts)
    elif m.llm_provider == "runpod":
        assert m.llm_model and m.runpod_endpoint_id  # guaranteed by settings validation
        assert settings.runpod_api_key is not None
        llm = RunpodLLM(
            m.runpod_endpoint_id,
            m.llm_model,
            settings.runpod_api_key.get_secret_value(),
            m.llm_timeout_seconds,
        )
        builder = LLMLessonBuilder(llm, repair_attempts=settings.reliability.output_repair_attempts)
    else:
        llm, builder = FakeLLM(), FixtureLessonBuilder()
    return Providers(llm=llm, stt=stt, tts=tts, lesson_builder=builder)


def open_database(settings: Settings) -> Database:
    db = Database.for_file(settings.data_dir / DB_FILENAME)
    upgrade_to_head(db.engine)
    return db


def build_services(
    settings: Settings, db: Database | None = None, clock: Clock = utc_now
) -> Services:
    database = db or open_database(settings)
    providers = build_providers(settings)
    lessons = LessonService(
        database,
        providers.lesson_builder,
        settings.learning,
        clock,
        builder_is_remote=providers.llm.capabilities.execution == "remote",
        needs_approval=settings.models.llm_provider != "fake",
    )
    return Services(
        settings=settings,
        db=database,
        providers=providers,
        profiles=ProfileService(database, clock),
        sources=SourceService(database, settings.limits, clock),
        lessons=lessons,
        sessions=SessionService(database, clock),
        attempts=AttemptService(database, settings.limits, clock),
        reviews=ReviewService(database, settings.learning, settings.limits, clock),
        progress=ProgressService(database, clock),
        health=HealthService(database, settings),
        speech=SpeechService(
            database, lessons, providers.stt, providers.tts, settings.data_dir / "tts-cache", clock
        ),
    )


DEMO_TITLE = "Appointments (demo lesson)"


def ensure_demo_content(services: Services, profile: LearnerProfile) -> None:
    """Give a profile one prepared demo lesson if it has no sources yet.

    Illustrative fixture content for trying the app, installed by the household. It is always
    built by the built-in builder, never by the configured model: starting the app must not call
    a cloud service, and a prepared lesson needs no adult approval.
    """
    from bhaashekali.adapters.fake.lesson_builder import FIXTURE_TEXT

    if services.sources.list(profile.id):
        return
    source = services.sources.install_prepared(
        profile.id,
        SourceImportRequest(
            kind=SourceKind.LEARNER_NOTES,
            title=DEMO_TITLE,
            text=FIXTURE_TEXT,
            access_basis=AccessBasis.LEARNER_NOTES,
        ),
    )
    services.sources.confirm(profile.id, source.id)
    prepared = LessonService(services.db, FixtureLessonBuilder(), services.settings.learning)
    prepared.build(profile.id, source.id)


DEFAULT_HOUSEHOLD = (
    ("Adult (independent)", LearnerMode.INDEPENDENT),
    ("Adult (guided)", LearnerMode.GUIDED),
    ("Child (play)", LearnerMode.PLAY),
)


def ensure_household(services: Services) -> list[LearnerProfile]:
    """First run: three placeholder profiles, each with the prepared demo lesson."""
    profiles = services.profiles.list()
    if not profiles:
        profiles = [
            services.profiles.create(display_name=name, mode=mode)
            for name, mode in DEFAULT_HOUSEHOLD
        ]
    for profile in profiles:
        ensure_demo_content(services, profile)
    return profiles
