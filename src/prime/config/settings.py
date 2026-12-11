"""Centralized, typed configuration with local file and env overrides."""

from __future__ import annotations

import json
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from prime import APP_NAME, BUNDLE_ID, GITHUB_OWNER, __version__


class ConfigError(ValueError):
    """Raised when configuration values are invalid or violate safety invariants."""


class EnvironmentMode(StrEnum):
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TEST = "test"


class MemoryProfile(StrEnum):
    ECO = "eco"
    BALANCED = "balanced"
    HEAVY = "heavy"


class LanguageMode(StrEnum):
    BANGLA_ENGLISH = "bn-en"
    ENGLISH = "en"


class ActivationMethod(StrEnum):
    PUSH_TO_TALK = "push_to_talk"
    DOUBLE_CLAP = "double_clap"


_VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
_PROFILE_CTX_DEFAULTS = {
    MemoryProfile.ECO: 2048,
    MemoryProfile.BALANCED: 4096,
    MemoryProfile.HEAVY: 2048,
}


def _default_app_support_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / APP_NAME


def _default_log_dir() -> Path:
    return Path.home() / "Library" / "Logs" / APP_NAME


def _parse_bool(value: Any, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    raise ConfigError(f"Invalid boolean for {field_name}: {value!r}")


def _parse_int(value: Any, field_name: str, minimum: int = 0) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"Invalid integer for {field_name}: {value!r}")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Invalid integer for {field_name}: {value!r}") from exc
    if parsed < minimum:
        raise ConfigError(f"{field_name} must be >= {minimum}, got {parsed}")
    return parsed


def _parse_float(value: Any, field_name: str, minimum: float = 0.0) -> float:
    if isinstance(value, bool):
        raise ConfigError(f"Invalid float for {field_name}: {value!r}")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Invalid float for {field_name}: {value!r}") from exc
    if parsed < minimum:
        raise ConfigError(f"{field_name} must be >= {minimum}, got {parsed}")
    return parsed


@dataclass(frozen=True, slots=True)
class IdentityConfig:
    app_name: str = APP_NAME
    bundle_id: str = BUNDLE_ID
    owner: str = GITHUB_OWNER
    version: str = __version__


@dataclass(frozen=True, slots=True)
class StorageConfig:
    data_dir: Path = field(default_factory=_default_app_support_dir)
    log_dir: Path = field(default_factory=_default_log_dir)
    config_path: Path = field(default_factory=lambda: _default_app_support_dir() / "config.toml")
    db_filename: str = "prime_memory.db"
    models_dir_override: Path | None = None

    @property
    def db_path(self) -> Path:
        return self.data_dir / self.db_filename

    @property
    def models_dir(self) -> Path:
        return self.models_dir_override or (self.data_dir / "models")

    @property
    def stt_models_dir(self) -> Path:
        return self.models_dir / "stt"

    @property
    def wake_models_dir(self) -> Path:
        return self.models_dir / "wake"


@dataclass(frozen=True, slots=True)
class LoggingConfig:
    level: str = "INFO"
    max_bytes: int = 5 * 1024 * 1024
    backup_count: int = 5
    log_private_content: bool = False
    json_format: bool = True

    def __post_init__(self) -> None:
        normalized = self.level.upper()
        if normalized not in _VALID_LOG_LEVELS:
            raise ConfigError(f"Invalid log level: {self.level!r}")
        object.__setattr__(self, "level", normalized)
        if self.max_bytes < 1024:
            raise ConfigError("max_bytes must be >= 1024")
        if self.backup_count < 1:
            raise ConfigError("backup_count must be >= 1")


@dataclass(frozen=True, slots=True)
class ActivationConfig:
    push_to_talk_enabled: bool = True
    double_clap_enabled: bool = False
    always_on_opted_in: bool = False
    wake_word_enabled: bool = False
    background_mic_enabled: bool = False
    privacy_muted: bool = False
    clap_threshold: int = 2000
    clap_min_interval_s: float = 0.1
    clap_max_interval_s: float = 0.8
    ptt_shortcut: str = "Ctrl+Space"
    wake_phrase: str = "Hey PRIME"
    wake_score: float = 2.0
    wake_threshold: float = 0.20
    vad_threshold: float = 0.50
    vad_silence_s: float = 1.2
    max_utterance_s: float = 20.0
    launch_at_login_enabled: bool = False

    def __post_init__(self) -> None:
        if self.wake_word_enabled and not self.always_on_opted_in:
            raise ConfigError(
                "Wake-word activation requires explicit user opt-in (always_on_opted_in = true)."
            )
        if self.background_mic_enabled and not self.always_on_opted_in:
            raise ConfigError(
                "Background microphone monitoring requires explicit opt-in "
                "(always_on_opted_in = true)."
            )
        if self.background_mic_enabled and not (self.wake_word_enabled or self.double_clap_enabled):
            raise ConfigError(
                "Background microphone monitoring requires wake_word_enabled or "
                "double_clap_enabled."
            )
        if self.clap_min_interval_s >= self.clap_max_interval_s:
            raise ConfigError("clap_min_interval_s must be < clap_max_interval_s")
        if not self.wake_phrase.strip():
            raise ConfigError("wake_phrase cannot be empty.")
        if self.wake_score < 0.5 or self.wake_score > 5.0:
            raise ConfigError("wake_score must be between 0.5 and 5.0.")
        if self.wake_threshold < 0.05 or self.wake_threshold > 0.95:
            raise ConfigError("wake_threshold must be between 0.05 and 0.95.")
        if self.vad_threshold < 0.1 or self.vad_threshold > 0.95:
            raise ConfigError("vad_threshold must be between 0.1 and 0.95.")
        if self.vad_silence_s < 0.3 or self.vad_silence_s > 5.0:
            raise ConfigError("vad_silence_s must be between 0.3 and 5.0.")
        if self.max_utterance_s < 3.0 or self.max_utterance_s > 60.0:
            raise ConfigError("max_utterance_s must be between 3.0 and 60.0.")


@dataclass(frozen=True, slots=True)
class HardwareAIConfig:
    memory_profile: MemoryProfile = MemoryProfile.BALANCED
    language_mode: LanguageMode = LanguageMode.BANGLA_ENGLISH
    local_only: bool = True
    max_context_tokens: int = 4096
    idle_unload_seconds: int = 300
    selected_model_slug: str = "qwen2.5-1.5b-4bit"
    memory_budget_mb: int = 3200
    max_generation_tokens: int = 512
    auto_load_model: bool = False
    # Hybrid cloud opt-in (additive; local_only remains True for the MLX path).
    cloud_enabled: bool = False
    cloud_provider: str = "nemotron"
    cloud_api_key_env: str = "PRIME_NEMOTRON_API_KEY"
    cloud_base_url: str | None = None
    cloud_cooldown_seconds: int = 300
    cloud_timeout_seconds: int = 30
    # Orb appearance (user-customizable holographic orb)
    orb_brightness: float = 1.0
    orb_animation_intensity: float = 1.0
    orb_particle_visibility: bool = True
    orb_animation_speed: float = 1.0
    orb_glow_intensity: float = 1.0

    def __post_init__(self) -> None:
        if not self.local_only:
            raise ConfigError("PRIME enforces 100% local inference; local_only must be True.")
        if self.max_context_tokens < 512 or self.max_context_tokens > 8192:
            raise ConfigError("max_context_tokens must be between 512 and 8192 for M1 8GB safety.")
        if self.idle_unload_seconds < 30:
            raise ConfigError("idle_unload_seconds must be >= 30")
        if self.memory_budget_mb < 512 or self.memory_budget_mb > 6144:
            raise ConfigError("memory_budget_mb must be between 512 and 6144 for M1 8GB safety.")
        if self.max_generation_tokens < 32 or self.max_generation_tokens > 2048:
            raise ConfigError("max_generation_tokens must be between 32 and 2048.")
        if self.cloud_cooldown_seconds < 30:
            raise ConfigError("cloud_cooldown_seconds must be >= 30.")
        if self.cloud_timeout_seconds < 5:
            raise ConfigError("cloud_timeout_seconds must be >= 5.")
        if self.orb_brightness < 0.0 or self.orb_brightness > 2.0:
            raise ConfigError("orb_brightness must be between 0.0 and 2.0.")
        if self.orb_animation_intensity < 0.0 or self.orb_animation_intensity > 2.0:
            raise ConfigError("orb_animation_intensity must be between 0.0 and 2.0.")
        if self.orb_animation_speed < 0.1 or self.orb_animation_speed > 5.0:
            raise ConfigError("orb_animation_speed must be between 0.1 and 5.0.")
        if self.orb_glow_intensity < 0.0 or self.orb_glow_intensity > 2.0:
            raise ConfigError("orb_glow_intensity must be between 0.0 and 2.0.")


@dataclass(frozen=True, slots=True)
class SecurityConfig:
    require_tier2_confirmation: bool = True
    sandbox_root: Path = field(default_factory=lambda: Path.home() / "Desktop")
    allowed_apps: tuple[str, ...] = ("Safari", "Google Chrome", "Finder", "Terminal", "Notes")
    allowed_url_schemes: tuple[str, ...] = ("https", "http")
    allow_network_plugins: bool = False
    allow_arbitrary_shell: bool = False

    def __post_init__(self) -> None:
        if self.allow_arbitrary_shell:
            raise ConfigError("Arbitrary shell execution is prohibited by PRIME security policy.")
        if not self.require_tier2_confirmation:
            raise ConfigError("Tier 2 confirmation cannot be globally disabled.")


@dataclass(frozen=True, slots=True)
class VoiceConfig:
    stt_model_slug: str = "whisper-small-q5_1"
    tts_enabled: bool = True
    tts_english_voice: str = "Daniel"
    tts_bangla_voice: str = "Piya"
    tts_rate: float = 0.5
    tts_volume: float = 0.9

    def __post_init__(self) -> None:
        if not self.stt_model_slug.strip():
            raise ConfigError("stt_model_slug cannot be empty.")
        if self.tts_rate < 0.1 or self.tts_rate > 1.0:
            raise ConfigError("tts_rate must be between 0.1 and 1.0.")
        if self.tts_volume < 0.0 or self.tts_volume > 1.0:
            raise ConfigError("tts_volume must be between 0.0 and 1.0.")


@dataclass(frozen=True, slots=True)
class PrimeConfig:
    environment: EnvironmentMode = EnvironmentMode.DEVELOPMENT
    identity: IdentityConfig = field(default_factory=IdentityConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    activation: ActivationConfig = field(default_factory=ActivationConfig)
    ai: HardwareAIConfig = field(default_factory=HardwareAIConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)

    def to_safe_dict(self) -> dict[str, Any]:
        """Return a non-sensitive dictionary view of runtime configuration."""
        return {
            "environment": self.environment.value,
            "identity": {
                "app_name": self.identity.app_name,
                "bundle_id": self.identity.bundle_id,
                "owner": self.identity.owner,
                "version": self.identity.version,
            },
            "storage": {
                "data_dir": str(self.storage.data_dir),
                "log_dir": str(self.storage.log_dir),
                "config_path": str(self.storage.config_path),
                "db_filename": self.storage.db_filename,
                "models_dir": str(self.storage.models_dir),
            },
            "logging": {
                "level": self.logging.level,
                "max_bytes": self.logging.max_bytes,
                "backup_count": self.logging.backup_count,
                "log_private_content": self.logging.log_private_content,
                "json_format": self.logging.json_format,
            },
            "activation": {
                "push_to_talk_enabled": self.activation.push_to_talk_enabled,
                "double_clap_enabled": self.activation.double_clap_enabled,
                "always_on_opted_in": self.activation.always_on_opted_in,
                "wake_word_enabled": self.activation.wake_word_enabled,
                "background_mic_enabled": self.activation.background_mic_enabled,
                "privacy_muted": self.activation.privacy_muted,
                "ptt_shortcut": self.activation.ptt_shortcut,
                "wake_phrase": self.activation.wake_phrase,
                "wake_score": self.activation.wake_score,
                "wake_threshold": self.activation.wake_threshold,
                "vad_threshold": self.activation.vad_threshold,
                "vad_silence_s": self.activation.vad_silence_s,
                "max_utterance_s": self.activation.max_utterance_s,
                "launch_at_login_enabled": self.activation.launch_at_login_enabled,
            },
            "voice": {
                "stt_model_slug": self.voice.stt_model_slug,
                "tts_enabled": self.voice.tts_enabled,
                "tts_english_voice": self.voice.tts_english_voice,
                "tts_bangla_voice": self.voice.tts_bangla_voice,
                "tts_rate": self.voice.tts_rate,
                "tts_volume": self.voice.tts_volume,
            },
            "ai": {
                "memory_profile": self.ai.memory_profile.value,
                "language_mode": self.ai.language_mode.value,
                "local_only": self.ai.local_only,
                "max_context_tokens": self.ai.max_context_tokens,
                "idle_unload_seconds": self.ai.idle_unload_seconds,
                "selected_model_slug": self.ai.selected_model_slug,
                "memory_budget_mb": self.ai.memory_budget_mb,
                "max_generation_tokens": self.ai.max_generation_tokens,
                "auto_load_model": self.ai.auto_load_model,
                "cloud_enabled": self.ai.cloud_enabled,
                "cloud_provider": self.ai.cloud_provider,
                "cloud_api_key_env": self.ai.cloud_api_key_env,
                "cloud_base_url": self.ai.cloud_base_url,
                "cloud_cooldown_seconds": self.ai.cloud_cooldown_seconds,
                "cloud_timeout_seconds": self.ai.cloud_timeout_seconds,
                # Whether an API key is present in the environment (never the key itself).
                "cloud_api_key_configured": bool(
                    os.environ.get(self.ai.cloud_api_key_env, "").strip()
                ),
                # Orb appearance settings
                "orb_brightness": self.ai.orb_brightness,
                "orb_animation_intensity": self.ai.orb_animation_intensity,
                "orb_particle_visibility": self.ai.orb_particle_visibility,
                "orb_animation_speed": self.ai.orb_animation_speed,
                "orb_glow_intensity": self.ai.orb_glow_intensity,
            },
            "security": {
                "require_tier2_confirmation": self.security.require_tier2_confirmation,
                "sandbox_root": str(self.security.sandbox_root),
                "allowed_apps": list(self.security.allowed_apps),
                "allowed_url_schemes": list(self.security.allowed_url_schemes),
                "allow_network_plugins": self.security.allow_network_plugins,
                "allow_arbitrary_shell": self.security.allow_arbitrary_shell,
            },
        }


def _read_config_file(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    raw_bytes = path.read_bytes()
    if suffix == ".toml":
        data = tomllib.loads(raw_bytes.decode("utf-8"))
    elif suffix == ".json":
        data = json.loads(raw_bytes.decode("utf-8"))
    else:
        raise ConfigError(f"Unsupported configuration file format: {path.suffix}")
    if not isinstance(data, dict):
        raise ConfigError("Top-level configuration structure must be a mapping/table.")
    return data


def _merge_section(file_data: Mapping[str, Any], key: str) -> dict[str, Any]:
    val = file_data.get(key, {})
    if not isinstance(val, Mapping):
        raise ConfigError(f"Config section '{key}' must be a mapping.")
    return dict(val)


def load_config(
    config_path: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> PrimeConfig:
    """Load PRIME configuration from defaults, optional local file, and PRIME_* env vars."""
    environ = os.environ if env is None else env

    base_data_dir = (
        Path(environ["PRIME_DATA_DIR"]).expanduser()
        if environ.get("PRIME_DATA_DIR")
        else _default_app_support_dir()
    )
    resolved_config_path = config_path
    if resolved_config_path is None and environ.get("PRIME_CONFIG_PATH"):
        resolved_config_path = Path(environ["PRIME_CONFIG_PATH"]).expanduser()
    elif resolved_config_path is None:
        default_toml = base_data_dir / "config.toml"
        if default_toml.exists():
            resolved_config_path = default_toml

    file_data: dict[str, Any] = {}
    if resolved_config_path is not None:
        if not resolved_config_path.exists():
            raise ConfigError(f"Configuration file not found: {resolved_config_path}")
        file_data = _read_config_file(resolved_config_path)

    env_str = str(environ.get("PRIME_ENVIRONMENT") or file_data.get("environment") or "development")
    try:
        environment = EnvironmentMode(env_str.strip().lower())
    except ValueError as exc:
        raise ConfigError(f"Invalid environment mode: {env_str!r}") from exc

    storage_sec = _merge_section(file_data, "storage")
    data_dir = Path(
        environ.get("PRIME_DATA_DIR") or storage_sec.get("data_dir") or _default_app_support_dir()
    ).expanduser()
    log_dir = Path(
        environ.get("PRIME_LOG_DIR") or storage_sec.get("log_dir") or _default_log_dir()
    ).expanduser()
    db_filename = str(storage_sec.get("db_filename", "prime_memory.db")).strip()
    if not db_filename or "/" in db_filename or "\\" in db_filename or ".." in db_filename:
        raise ConfigError(f"Invalid db_filename: {db_filename!r}")
    models_dir_override = (
        Path(environ["PRIME_MODELS_DIR"]).expanduser()
        if environ.get("PRIME_MODELS_DIR")
        else (
            Path(storage_sec["models_dir"]).expanduser() if storage_sec.get("models_dir") else None
        )
    )
    storage = StorageConfig(
        data_dir=data_dir,
        log_dir=log_dir,
        config_path=resolved_config_path or (data_dir / "config.toml"),
        db_filename=db_filename,
        models_dir_override=models_dir_override,
    )

    log_sec = _merge_section(file_data, "logging")
    log_level = str(environ.get("PRIME_LOG_LEVEL") or log_sec.get("level") or "INFO")
    log_private_raw = environ.get(
        "PRIME_LOG_PRIVATE_CONTENT", log_sec.get("log_private_content", False)
    )
    logging_cfg = LoggingConfig(
        level=log_level,
        max_bytes=_parse_int(log_sec.get("max_bytes", 5 * 1024 * 1024), "logging.max_bytes", 1024),
        backup_count=_parse_int(log_sec.get("backup_count", 5), "logging.backup_count", 1),
        log_private_content=_parse_bool(log_private_raw, "logging.log_private_content"),
        json_format=_parse_bool(log_sec.get("json_format", True), "logging.json_format"),
    )

    act_sec = _merge_section(file_data, "activation")
    activation = ActivationConfig(
        push_to_talk_enabled=_parse_bool(
            act_sec.get("push_to_talk_enabled", True), "activation.push_to_talk_enabled"
        ),
        double_clap_enabled=_parse_bool(
            act_sec.get("double_clap_enabled", False), "activation.double_clap_enabled"
        ),
        always_on_opted_in=_parse_bool(
            act_sec.get("always_on_opted_in", False), "activation.always_on_opted_in"
        ),
        wake_word_enabled=_parse_bool(
            act_sec.get("wake_word_enabled", False), "activation.wake_word_enabled"
        ),
        background_mic_enabled=_parse_bool(
            act_sec.get("background_mic_enabled", False), "activation.background_mic_enabled"
        ),
        privacy_muted=_parse_bool(act_sec.get("privacy_muted", False), "activation.privacy_muted"),
        clap_threshold=_parse_int(act_sec.get("clap_threshold", 2000), "clap_threshold", 100),
        clap_min_interval_s=_parse_float(
            act_sec.get("clap_min_interval_s", 0.1), "clap_min_interval_s", 0.01
        ),
        clap_max_interval_s=_parse_float(
            act_sec.get("clap_max_interval_s", 0.8), "clap_max_interval_s", 0.05
        ),
        ptt_shortcut=str(act_sec.get("ptt_shortcut", "Ctrl+Space")).strip() or "Ctrl+Space",
        wake_phrase=str(act_sec.get("wake_phrase", "Hey PRIME")).strip() or "Hey PRIME",
        wake_score=_parse_float(act_sec.get("wake_score", 2.0), "activation.wake_score", 0.5),
        wake_threshold=_parse_float(
            act_sec.get("wake_threshold", 0.20), "activation.wake_threshold", 0.05
        ),
        vad_threshold=_parse_float(
            act_sec.get("vad_threshold", 0.50), "activation.vad_threshold", 0.1
        ),
        vad_silence_s=_parse_float(
            act_sec.get("vad_silence_s", 1.2), "activation.vad_silence_s", 0.3
        ),
        max_utterance_s=_parse_float(
            act_sec.get("max_utterance_s", 20.0), "activation.max_utterance_s", 3.0
        ),
        launch_at_login_enabled=_parse_bool(
            act_sec.get("launch_at_login_enabled", False), "activation.launch_at_login_enabled"
        ),
    )

    voice_sec = _merge_section(file_data, "voice")
    voice_cfg = VoiceConfig(
        stt_model_slug=str(
            environ.get("PRIME_STT_MODEL_SLUG")
            or voice_sec.get("stt_model_slug")
            or "whisper-small-q5_1"
        ).strip(),
        tts_enabled=_parse_bool(voice_sec.get("tts_enabled", True), "voice.tts_enabled"),
        tts_english_voice=str(voice_sec.get("tts_english_voice", "Daniel")).strip() or "Daniel",
        tts_bangla_voice=str(voice_sec.get("tts_bangla_voice", "Piya")).strip() or "Piya",
        tts_rate=_parse_float(voice_sec.get("tts_rate", 0.5), "voice.tts_rate", 0.1),
        tts_volume=_parse_float(voice_sec.get("tts_volume", 0.9), "voice.tts_volume", 0.0),
    )

    ai_sec = _merge_section(file_data, "ai")
    profile_raw = str(
        environ.get("PRIME_MEMORY_PROFILE") or ai_sec.get("memory_profile") or "balanced"
    )
    try:
        profile = MemoryProfile(profile_raw.strip().lower())
    except ValueError as exc:
        raise ConfigError(f"Invalid memory profile: {profile_raw!r}") from exc

    lang_raw = str(environ.get("PRIME_LANGUAGE_MODE") or ai_sec.get("language_mode") or "bn-en")
    try:
        language = LanguageMode(lang_raw.strip().lower())
    except ValueError as exc:
        raise ConfigError(f"Invalid language mode: {lang_raw!r}") from exc

    default_ctx = _PROFILE_CTX_DEFAULTS[profile]
    budget_defaults = {
        MemoryProfile.ECO: 2200,
        MemoryProfile.BALANCED: 3200,
        MemoryProfile.HEAVY: 5200,
    }
    cloud_cooldown_default = _parse_int(
        ai_sec.get("cloud_cooldown_seconds", 300), "ai.cloud_cooldown_seconds", 30
    )
    cloud_timeout_default = _parse_float(
        ai_sec.get("cloud_timeout_seconds", 30), "ai.cloud_timeout_seconds", 5.0
    )
    ai_cfg = HardwareAIConfig(
        memory_profile=profile,
        language_mode=language,
        local_only=_parse_bool(ai_sec.get("local_only", True), "ai.local_only"),
        max_context_tokens=_parse_int(
            ai_sec.get("max_context_tokens", default_ctx), "ai.max_context_tokens", 512
        ),
        idle_unload_seconds=_parse_int(
            ai_sec.get("idle_unload_seconds", 300), "ai.idle_unload_seconds", 30
        ),
        selected_model_slug=str(
            environ.get("PRIME_MODEL_SLUG")
            or ai_sec.get("selected_model_slug")
            or "qwen2.5-1.5b-4bit"
        ).strip(),
        memory_budget_mb=_parse_int(
            ai_sec.get("memory_budget_mb", budget_defaults[profile]), "ai.memory_budget_mb", 512
        ),
        max_generation_tokens=_parse_int(
            ai_sec.get("max_generation_tokens", 512), "ai.max_generation_tokens", 32
        ),
        auto_load_model=_parse_bool(ai_sec.get("auto_load_model", False), "ai.auto_load_model"),
        cloud_enabled=_parse_bool(
            environ.get("PRIME_CLOUD_ENABLED")
            or ai_sec.get("cloud_enabled", False),
            "ai.cloud_enabled",
        ),
        cloud_provider=str(
            environ.get("PRIME_CLOUD_PROVIDER") or ai_sec.get("cloud_provider") or "nemotron"
        ).strip(),
        cloud_api_key_env=str(
            environ.get("PRIME_CLOUD_API_KEY_ENV")
            or ai_sec.get("cloud_api_key_env")
            or "PRIME_NEMOTRON_API_KEY"
        ).strip(),
        cloud_base_url=str(
            environ.get("PRIME_CLOUD_BASE_URL") or ai_sec.get("cloud_base_url") or ""
        ).strip() or None,
        cloud_cooldown_seconds=_parse_int(
            environ.get("PRIME_CLOUD_COOLDOWN_SECONDS")
            or ai_sec.get("cloud_cooldown_seconds", cloud_cooldown_default),
            "ai.cloud_cooldown_seconds",
            30,
        ),
        cloud_timeout_seconds=_parse_int(
            environ.get("PRIME_CLOUD_TIMEOUT_SECONDS")
            or ai_sec.get("cloud_timeout_seconds", cloud_timeout_default),
            "ai.cloud_timeout_seconds",
            5,
        ),
        orb_brightness=_parse_float(
            environ.get("PRIME_ORB_BRIGHTNESS") or ai_sec.get("orb_brightness", 1.0),
            "ai.orb_brightness",
            0.0,
        ),
        orb_animation_intensity=_parse_float(
            environ.get("PRIME_ORB_ANIMATION_INTENSITY")
            or ai_sec.get("orb_animation_intensity", 1.0),
            "ai.orb_animation_intensity",
            0.0,
        ),
        orb_particle_visibility=_parse_bool(
            ai_sec.get("orb_particle_visibility", True), "ai.orb_particle_visibility"
        ),
        orb_animation_speed=_parse_float(
            environ.get("PRIME_ORB_ANIMATION_SPEED")
            or ai_sec.get("orb_animation_speed", 1.0),
            "ai.orb_animation_speed",
            0.1,
        ),
        orb_glow_intensity=_parse_float(
            environ.get("PRIME_ORB_GLOW_INTENSITY") or ai_sec.get("orb_glow_intensity", 1.0),
            "ai.orb_glow_intensity",
            0.0,
        ),
    )

    sec_sec = _merge_section(file_data, "security")
    allowed_apps_raw = sec_sec.get(
        "allowed_apps", ("Safari", "Google Chrome", "Finder", "Terminal", "Notes")
    )
    if not isinstance(allowed_apps_raw, (list, tuple)) or not all(
        isinstance(x, str) and x.strip() for x in allowed_apps_raw
    ):
        raise ConfigError("security.allowed_apps must be a list of non-empty strings.")
    allowed_schemes_raw = sec_sec.get("allowed_url_schemes", ("https", "http"))
    if not isinstance(allowed_schemes_raw, (list, tuple)) or not all(
        isinstance(x, str) and x.strip() for x in allowed_schemes_raw
    ):
        raise ConfigError("security.allowed_url_schemes must be a list of non-empty strings.")

    security = SecurityConfig(
        require_tier2_confirmation=_parse_bool(
            sec_sec.get("require_tier2_confirmation", True),
            "security.require_tier2_confirmation",
        ),
        sandbox_root=Path(sec_sec.get("sandbox_root") or (Path.home() / "Desktop")).expanduser(),
        allowed_apps=tuple(x.strip() for x in allowed_apps_raw),
        allowed_url_schemes=tuple(x.strip().lower() for x in allowed_schemes_raw),
        allow_network_plugins=_parse_bool(
            sec_sec.get("allow_network_plugins", False), "security.allow_network_plugins"
        ),
        allow_arbitrary_shell=_parse_bool(
            sec_sec.get("allow_arbitrary_shell", False), "security.allow_arbitrary_shell"
        ),
    )

    return PrimeConfig(
        environment=environment,
        identity=IdentityConfig(),
        storage=storage,
        logging=logging_cfg,
        activation=activation,
        ai=ai_cfg,
        voice=voice_cfg,
        security=security,
    )


def _toml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def save_config_toml(config: PrimeConfig, path: Path | None = None) -> Path:
    """Persist non-sensitive PRIME configuration atomically to TOML (0700/0600)."""
    target = (path or config.storage.config_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(target.parent, 0o700)

    allowed_apps = ", ".join(_toml_quote(a) for a in config.security.allowed_apps)
    allowed_schemes = ", ".join(_toml_quote(s) for s in config.security.allowed_url_schemes)
    lines = [
        f"environment = {_toml_quote(config.environment.value)}",
        "",
        "[storage]",
        f"data_dir = {_toml_quote(str(config.storage.data_dir))}",
        f"log_dir = {_toml_quote(str(config.storage.log_dir))}",
        f"db_filename = {_toml_quote(config.storage.db_filename)}",
        "",
        "[logging]",
        f"level = {_toml_quote(config.logging.level)}",
        f"max_bytes = {config.logging.max_bytes}",
        f"backup_count = {config.logging.backup_count}",
        f"log_private_content = {'true' if config.logging.log_private_content else 'false'}",
        f"json_format = {'true' if config.logging.json_format else 'false'}",
        "",
        "[activation]",
        f"push_to_talk_enabled = {'true' if config.activation.push_to_talk_enabled else 'false'}",
        f"double_clap_enabled = {'true' if config.activation.double_clap_enabled else 'false'}",
        f"always_on_opted_in = {'true' if config.activation.always_on_opted_in else 'false'}",
        f"wake_word_enabled = {'true' if config.activation.wake_word_enabled else 'false'}",
        (
            "background_mic_enabled = "
            f"{'true' if config.activation.background_mic_enabled else 'false'}"
        ),
        f"privacy_muted = {'true' if config.activation.privacy_muted else 'false'}",
        f"clap_threshold = {config.activation.clap_threshold}",
        f"clap_min_interval_s = {config.activation.clap_min_interval_s}",
        f"clap_max_interval_s = {config.activation.clap_max_interval_s}",
        f"ptt_shortcut = {_toml_quote(config.activation.ptt_shortcut)}",
        f"wake_phrase = {_toml_quote(config.activation.wake_phrase)}",
        f"wake_score = {config.activation.wake_score}",
        f"wake_threshold = {config.activation.wake_threshold}",
        f"vad_threshold = {config.activation.vad_threshold}",
        f"vad_silence_s = {config.activation.vad_silence_s}",
        f"max_utterance_s = {config.activation.max_utterance_s}",
        (
            "launch_at_login_enabled = "
            f"{'true' if config.activation.launch_at_login_enabled else 'false'}"
        ),
        "",
        "[voice]",
        f"stt_model_slug = {_toml_quote(config.voice.stt_model_slug)}",
        f"tts_enabled = {'true' if config.voice.tts_enabled else 'false'}",
        f"tts_english_voice = {_toml_quote(config.voice.tts_english_voice)}",
        f"tts_bangla_voice = {_toml_quote(config.voice.tts_bangla_voice)}",
        f"tts_rate = {config.voice.tts_rate}",
        f"tts_volume = {config.voice.tts_volume}",
        "",
        "[ai]",
        f"memory_profile = {_toml_quote(config.ai.memory_profile.value)}",
        f"language_mode = {_toml_quote(config.ai.language_mode.value)}",
        "local_only = true",
        f"max_context_tokens = {config.ai.max_context_tokens}",
        f"idle_unload_seconds = {config.ai.idle_unload_seconds}",
        f"selected_model_slug = {_toml_quote(config.ai.selected_model_slug)}",
        f"memory_budget_mb = {config.ai.memory_budget_mb}",
        f"max_generation_tokens = {config.ai.max_generation_tokens}",
        f"auto_load_model = {'true' if config.ai.auto_load_model else 'false'}",
        "",
        # Hybrid cloud opt-in (additive; local_only remains True for the MLX path).
        f"cloud_enabled = {'true' if config.ai.cloud_enabled else 'false'}",
        f"cloud_provider = {_toml_quote(config.ai.cloud_provider)}",
        f"cloud_api_key_env = {_toml_quote(config.ai.cloud_api_key_env)}",
        (
            f"cloud_base_url = {_toml_quote(config.ai.cloud_base_url)}"
            if config.ai.cloud_base_url
            else "cloud_base_url = \"\""
        ),
        f"cloud_cooldown_seconds = {config.ai.cloud_cooldown_seconds}",
        f"cloud_timeout_seconds = {config.ai.cloud_timeout_seconds}",
        "",
        # Orb appearance settings
        f"orb_brightness = {config.ai.orb_brightness}",
        f"orb_animation_intensity = {config.ai.orb_animation_intensity}",
        f"orb_particle_visibility = {'true' if config.ai.orb_particle_visibility else 'false'}",
        f"orb_animation_speed = {config.ai.orb_animation_speed}",
        f"orb_glow_intensity = {config.ai.orb_glow_intensity}",
        "",
        "[security]",
        "require_tier2_confirmation = true",
        f"sandbox_root = {_toml_quote(str(config.security.sandbox_root))}",
        f"allowed_apps = [{allowed_apps}]",
        f"allowed_url_schemes = [{allowed_schemes}]",
        f"allow_network_plugins = {'true' if config.security.allow_network_plugins else 'false'}",
        "allow_arbitrary_shell = false",
        "",
    ]
    tmp_path = target.with_suffix(".toml.tmp")
    tmp_path.write_text("\n".join(lines), encoding="utf-8")
    os.chmod(tmp_path, 0o600)
    tmp_path.replace(target)
    os.chmod(target, 0o600)
    return target
