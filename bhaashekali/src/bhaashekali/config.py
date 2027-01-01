"""Declarative configuration, validated at startup (MASTER_BRIEF §16, Appendix G3).

Values are proposed product defaults, not measured optima. Model identifiers stay
unset until the M0 selection gates pass; a real provider without a model ID is a
configuration error, never a reason to fall back to another provider.
"""

from enum import StrEnum
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from bhaashekali.domain.contracts import SupportLevel

MAX_DEFAULT_AUDIO_EXPIRY_HOURS = 24
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
KNOWN_REMOTE_PROVIDERS = frozenset({"runpod", "gemini"})


class PrivacyMode(StrEnum):
    LOCAL = "local"
    HYBRID = "hybrid"


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelSettings(_Section):
    llm_provider: Literal["fake", "ollama", "runpod"] = "fake"
    llm_model: str | None = None
    ollama_host: str = "http://127.0.0.1:11434"
    runpod_endpoint_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{6,40}$")
    llm_timeout_seconds: float = Field(default=300.0, gt=0)
    stt_provider: Literal["fake", "faster_whisper", "gemini"] = "fake"
    stt_model: str | None = None
    stt_device: Literal["cpu", "cuda", "auto"] = "cpu"
    stt_compute_type: str = "int8"
    tts_provider: Literal["fake", "kokoro", "piper", "gemini"] = "fake"
    tts_voice: str | None = None
    # Gemini speech (remote; adults only). Model names are settings because Google renames them.
    tts_model: str = "gemini-2.5-flash-preview-tts"

    @model_validator(mode="after")
    def _real_providers_need_exact_ids(self) -> "ModelSettings":
        missing = [
            name
            for provider, value, name in (
                (self.llm_provider, self.llm_model, "llm_model"),
                (self.stt_provider, self.stt_model, "stt_model"),
                (self.tts_provider, self.tts_voice, "tts_voice"),
            )
            if provider != "fake" and not value
        ]
        if self.llm_provider == "runpod" and not self.runpod_endpoint_id:
            missing.append("runpod_endpoint_id")
        if missing:
            raise ValueError(f"real provider selected but {', '.join(missing)} is not set")
        return self


class LimitSettings(_Section):
    max_recording_seconds: int = Field(default=90, gt=0)
    max_draft_chars: int = Field(default=5000, gt=0)
    max_video_excerpt_seconds: int = Field(default=600, gt=0)
    max_source_chars: int = Field(default=20_000, gt=0)


class LearningSettings(_Section):
    support_level: SupportLevel = SupportLevel.HIGH
    max_review_items_per_lesson: int = Field(default=3, ge=1)
    daily_review_cap: int = Field(default=10, ge=1)
    recent_turns_in_context: int = Field(default=6, ge=0)


class ReliabilitySettings(_Section):
    output_repair_attempts: int = Field(default=1, ge=0, le=1)
    provider_timeout_seconds: float = Field(default=60.0, gt=0)
    job_max_attempts: int = Field(default=3, ge=1)


class RetentionSettings(_Section):
    audio_expiry_hours: int = Field(default=24, gt=0)
    long_audio_retention_opt_in: bool = False

    @model_validator(mode="after")
    def _long_retention_needs_opt_in(self) -> "RetentionSettings":
        if (
            self.audio_expiry_hours > MAX_DEFAULT_AUDIO_EXPIRY_HOURS
            and not self.long_audio_retention_opt_in
        ):
            raise ValueError(
                f"audio_expiry_hours above {MAX_DEFAULT_AUDIO_EXPIRY_HOURS} "
                "requires long_audio_retention_opt_in"
            )
        return self


class ServerSettings(_Section):
    """Where the web app listens. Loopback only, unless exposure is deliberately allowed.

    The intended deployment is a trusted TLS reverse proxy in front of an app bound to
    loopback (MASTER_BRIEF §13.3). Binding to a LAN address needs an explicit opt-in so it
    cannot happen by accident or through a typo in an environment variable.
    """

    host: str = "127.0.0.1"
    port: int = Field(default=7860, ge=1, le=65535)
    allow_lan_bind: bool = False
    # True only behind a trusted platform proxy that terminates HTTPS (it sets X-Forwarded-*).
    trust_proxy: bool = False

    @model_validator(mode="after")
    def _non_loopback_needs_opt_in(self) -> "ServerSettings":
        if self.host not in LOOPBACK_HOSTS and not self.allow_lan_bind:
            raise ValueError(
                f"host {self.host!r} is not loopback; set allow_lan_bind to expose the app"
            )
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BHK_",
        env_nested_delimiter="__",
        env_file=".env",
        extra="forbid",
        frozen=True,
    )

    privacy_mode: PrivacyMode = PrivacyMode.LOCAL
    # Remote adapters must be named explicitly; there is no implicit cloud fallback.
    enabled_remote_providers: tuple[str, ...] = ()
    data_dir: Path = Path("data")
    # Secret: read from BHK_RUNPOD_API_KEY or .env, never stored in code or printed.
    runpod_api_key: SecretStr | None = None
    # Household login. Give either a plain password (easiest on a hosting dashboard; it is hashed
    # in memory at start) or a hash made with `python -m bhaashekali.auth`. Never committed.
    gemini_api_key: SecretStr | None = None
    auth_password: SecretStr | None = None
    auth_password_hash: SecretStr | None = None

    server: ServerSettings = ServerSettings()
    models: ModelSettings = ModelSettings()
    limits: LimitSettings = LimitSettings()
    learning: LearningSettings = LearningSettings()
    reliability: ReliabilitySettings = ReliabilitySettings()
    retention: RetentionSettings = RetentionSettings()

    @property
    def login_enabled(self) -> bool:
        return self.auth_password is not None or self.auth_password_hash is not None

    @model_validator(mode="after")
    def _local_mode_has_no_remote_providers(self) -> "Settings":
        if self.privacy_mode is PrivacyMode.LOCAL and self.enabled_remote_providers:
            raise ValueError("local privacy mode cannot enable remote providers")
        if self.privacy_mode is PrivacyMode.LOCAL and self.models.llm_provider == "ollama":
            host = urlsplit(self.models.ollama_host).hostname or ""
            if host not in LOOPBACK_HOSTS:
                raise ValueError("local privacy mode needs Ollama on this computer (loopback)")
        if self.auth_password is not None and len(self.auth_password.get_secret_value()) < 10:
            raise ValueError("auth_password must have at least 10 characters")
        if self.server.host not in LOOPBACK_HOSTS and not self.login_enabled:
            raise ValueError("a login password is required when the app is not loopback only")
        if "gemini" in (self.models.stt_provider, self.models.tts_provider):
            if self.privacy_mode is not PrivacyMode.HYBRID:
                raise ValueError("gemini speech needs hybrid privacy mode")
            if "gemini" not in self.enabled_remote_providers:
                raise ValueError("gemini must be named in enabled_remote_providers")
            if self.gemini_api_key is None or not self.gemini_api_key.get_secret_value().strip():
                raise ValueError("gemini is selected but gemini_api_key is not set")
        unknown = set(self.enabled_remote_providers) - KNOWN_REMOTE_PROVIDERS
        if unknown:
            raise ValueError(f"unknown remote provider(s): {', '.join(sorted(unknown))}")
        if self.models.llm_provider == "runpod":
            if self.privacy_mode is not PrivacyMode.HYBRID:
                raise ValueError("the runpod language model needs hybrid privacy mode")
            if "runpod" not in self.enabled_remote_providers:
                raise ValueError("runpod must be named in enabled_remote_providers")
            if self.runpod_api_key is None or not self.runpod_api_key.get_secret_value().strip():
                raise ValueError("runpod is selected but runpod_api_key is not set")
        return self
