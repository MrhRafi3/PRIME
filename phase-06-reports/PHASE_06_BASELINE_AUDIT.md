# PRIME — Phase 06 Baseline Architecture & Codebase Audit

**Product:** PRIME (`com.mrhrafi3.prime`)  
**Repository:** `/Users/rafi/Documents/PROJECTS/AI DEVELOPMENT/PRIME`  
**Git Branch & HEAD:** `main` at `070f09e7c1037b00f00474378ce8b0347185f008` (in sync with `origin/main` -> `https://github.com/MrhRafi3/PRIME.git`, clean working tree)  
**Target Platform & Hardware:** macOS `27.2.1` (`arm64`), Apple MacBook Air M1, 8 GB Unified Memory  
**Audit Date:** 2026-11-26  

---

## 1. Existing Working Capabilities (Phases 02 – 05)

Direct inspection of `src/prime/`, `tests/`, `pyproject.toml`, and `phase-03..05-reports/` confirms the following verified subsystems:

1. **Core Lifecycle & Event Bus (`src/prime/core/`):**
   - `PrimeApp` ([app.py](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/core/app.py)) coordinates configuration, SQLite initialization, logging, security, MLX runtime, and voice services with `bootstrap()` and `shutdown()`.
   - Synchronous in-process `EventBus` and `AssistantState` (`STOPPED`, `STARTING`, `IDLE`, `LISTENING`, `TRANSCRIBING`, `THINKING`, `SPEAKING`, `SHUTTING_DOWN`) live in [events.py](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/core/events.py).
2. **Typed Configuration & Persistence (`src/prime/config/settings.py`):**
   - Dataclass configs (`IdentityConfig`, `StorageConfig`, `LoggingConfig`, `ActivationConfig`, `HardwareAIConfig`, `VoiceConfig`, `SecurityConfig`) loaded from TOML/JSON + `PRIME_*` environment variables, saved atomically (`0700`/`0600`) via `save_config_toml()`.
3. **Security & Redacted Logging (`src/prime/security/`, `src/prime/logging/`):**
   - `SecurityManager` enforces Tier 0/1/2 rules, `PermissionScope`, path traversal validation, URL validation, and app allowlists.
   - Rotating JSON/text logger (`0700`/`0600`) scrubs secrets and suppresses private fields (`prompt`, `response`, `transcript`, `raw_audio`) by default.
4. **Platform Abstraction (`src/prime/system/`):**
   - OS-neutral `SystemController` ABC and `MacOSSystemController` ([controller.py](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/system/macos/controller.py)) reading system info, CPU, unified memory, battery, volume, allowlisted apps/URLs, and non-prompting TCC permission state.
5. **Local MLX Intelligence & Memory (`src/prime/intelligence/`):**
   - `MLXProvider` (`mlx==0.32.5`, `mlx-lm==0.32.2`, `HF_HUB_OFFLINE=1`), `ModelRegistry`, `LocalAIRuntime`, `GenerationService`, SQLite+FTS5 `MemoryStore`, and `ContextAssembler`.
   - Local models verified on disk under `~/Library/Application Support/PRIME/models/`: `qwen2.5-1.5b-4bit` and `qwen3-1.7b-4bit`.
6. **Offline Voice Pipeline (`src/prime/voice/`):**
   - `AudioCaptureSession` (`sounddevice 0.5.6`), `DoubleClapDetector` & `DoubleClapMonitor` (disabled by default), `STTModelRegistry` & `WhisperCppSTTProvider` (`pywhispercpp 1.5.1`), `AVSpeechTTSProvider` (`pyobjc-framework-AVFoundation 13.1`), non-prompting `check_microphone_permission()`, and `VoiceCoordinator`.
   - Local STT models verified on disk under `~/Library/Application Support/PRIME/models/stt/`: `ggml-small-q5_1.bin` and `ggml-large-v3-turbo-q5_0.bin`.
7. **Desktop HUD (`src/prime/ui/`):**
   - Dark navy/cyan Qt Quick/QML HUD (`PySide6-Essentials 6.10.3`) with `Main.qml`, `JarvisHud.qml`, `SettingsDialog.qml`, and `PrimeUIBridge` running off-thread `MetricsWorker`, `InferenceWorker`, and `VoiceWorker` `QThread`s. Verified `QSystemTrayIcon`, `QLockFile`, and `QLocalServer` classes are already bundled in `PySide6-Essentials`.

---

## 2. Explicit Always-On Restrictions Audited in Code

| Location | Exact Restriction / Behavior | Impact on Phase 06 |
| :--- | :--- | :--- |
| [settings.py#L144-L160](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/config/settings.py#L144-L160) | `ActivationConfig.__post_init__()` raises `ConfigError` whenever `wake_word_enabled=True` or `background_mic_enabled=True`. | Must remain `False` by default, and may only be unlocked behind explicit opt-in consent, microphone TCC readiness, and manual privacy mute controls. |
| [settings.py#L536-L537](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/config/settings.py#L536-L537) | `save_config_toml()` hardcodes `"wake_word_enabled = false"` and `"background_mic_enabled = false"` when writing `config.toml`. | Prevents persisting user-approved always-on wake preferences until updated cleanly. |
| [test_config.py#L75-L76](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/tests/unit/test_config.py#L75-L76) | Parametrized test asserts `[activation] wake_word_enabled = true` and `background_mic_enabled = true` raise `ConfigError`. | Tests must be updated alongside the Phase 06 opt-in policy so unsafe silent activation without opt-in/privacy controls still fails closed. |
| [contracts.py#L40-L49](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/voice/contracts.py#L40-L49) | `AudioPolicy` contract sets `wake_word_enabled = False`, `background_recording_allowed = False`, and stale default `double_clap_enabled = True`. | Sync `AudioPolicy` defaults (`double_clap_enabled = False`) and add wake/standby policy fields cleanly. |

---

## 3. Technical Debt, Architectural Gaps & Known Limitations

1. **No Speech Endpointing / VAD for Hands-Free Listening (`audio_capture.py`):**
   - Current Push-to-Talk relies on the user releasing `Hold to Talk` or pressing `Ctrl+Space` to call `stop_and_transcribe()`.
   - When activated hands-free by `"Hey PRIME"` or Double-Clap, PRIME needs automatic **voice activity endpointing** (trailing silence detection + max utterance timeout) and a **pre-roll RAM ring buffer** (~`1.5s–2.0s`) so words immediately following `"Hey PRIME"` are never clipped while CoreAudio initializes.
2. **Duplicate CoreAudio `InputStream` Contention (`audio_capture.py` vs `double_clap.py`):**
   - `DoubleClapMonitor` and `AudioCaptureSession` open separate `sounddevice.InputStream` handles, requiring `VoiceCoordinator.start_recording()` to stop/restart the monitor stream.
   - Running Always-On wake detection + opt-in Double-Clap + capture through **one supervised shared `AudioMonitorHub`** eliminates stream restart gaps, CoreAudio contention, and duplicate trigger races.
3. **Unwired `idle_unload_seconds` Timer (`settings.py` vs `app.py`):**
   - `HardwareAIConfig.idle_unload_seconds = 300` exists in configuration, but neither `LocalAIRuntime` nor `VoiceCoordinator` automatically unloads Whisper/MLX models after idle standby. On M1 8 GB always-on operation, leaving both loaded 24/7 consumes ~`1.1–1.8 GB` unnecessarily.
4. **Incomplete Phase 06 Lifecycle States (`events.py`):**
   - Missing `STANDBY`, `WAKE_DETECTED`, `CANCELLED`, `ERROR`, `MICROPHONE_UNAVAILABLE`, `PERMISSION_DENIED`, and `SUSPENDED` in `AssistantState`.
5. **Double-Clap False-Positive Exposure (`double_clap.py`):**
   - `DoubleClapDetector` relies purely on RMS frame amplitude (`rms > max(0.061, floor * 3.0)`) without impulse attack/decay validation; sustained loud speech or music can occasionally cross twice within `[0.1s, 0.8s]`.
6. **No Single-Instance Lock, Tray Mode, or Login Session Agent (`main.py`, `ui/app.py`):**
   - Running `prime ui` twice spawns duplicate processes competing for SQLite WAL locks, microphone streams, and RAM.
   - No `LaunchAgent` manager or menu-bar (`QSystemTrayIcon`) minimize/close-to-tray behavior exists yet.
7. **Bangla & Banglish STT Reality (Verified in Phase 05):**
   - `whisper-small-q5_1` fails Bangla (`RTF 5.6`, English hallucinations); `whisper-large-v3-turbo-q5_0` transcribes Bangla reliably (`~2.4–2.7s`) when `language="bn"` is hinted, while pure ASCII Banglish splits across Latin/Bengali/Devanagari scripts depending on speaker accent.
