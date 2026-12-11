# PRIME — Phase 06 Implementation Plan, Resource Budget & Approval Gates

**Product:** PRIME (`com.mrhrafi3.prime`)  
**Starting Baseline Commit:** `070f09e7c1037b00f00474378ce8b0347185f008`  
**Target Hardware:** Apple MacBook Air M1, 8 GB Unified Memory (`macOS 27.2.1`, `arm64`)  
**Status:** **PENDING USER APPROVAL AT GATES 1–3 (NO SOURCE CODE OR SYSTEM CHANGES APPLIED YET)**

---

## 1. M1 8 GB Unified Memory & CPU Budget

| Operating Mode | Active Models in RAM / Metal | Expected Process RSS | Projected Metal Active | Target Idle CPU | Target Swap Delta |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Baseline App Only (`IDLE`, Mic Off)** | None (`MLX` & `Whisper` unloaded) | `~85–140 MB` | `0.0 MB` | `< 1.0%` | `0 MB` |
| **Always-On `STANDBY` (`Hey PRIME` + `Silero VAD` + `Double-Clap`)** | `sherpa-onnx` Zipformer `3.3M` + `silero_vad.onnx` (CPU only) | **`~150–210 MB`** | **`0.0 MB`** | **`< 3.5%` (target <= 2.5% w/ VAD gate)** | **`0 MB`** |
| **Active Interaction (`TRANSCRIBING` / `THINKING`) — Option A (`whisper-small-q5_1` + `qwen2.5-1.5b-4bit`)** | Whisper Small (`~190 MB` Metal) + Qwen2.5-1.5B (`~831 MB` Metal) + Standby Wake (`~50 MB`) | Peak `< 1,250 MB` | Peak `< 1,050 MB` | Burst on turn | Zero critical pressure |
| **Active Interaction (`TRANSCRIBING` / `THINKING`) — Option B (`whisper-large-v3-turbo-q5_0` + `qwen2.5-1.5b-4bit`, Recommended Bangla+EN)** | Whisper Large-v3-Turbo (`~573 MB` Metal) + Qwen2.5-1.5B (`~831 MB` Metal) + Standby Wake (`~50 MB`) | Peak `< 1,350 MB` | Peak `< 1,450 MB` | Burst on turn | Reclaimed after idle timeout |
| **Post-Idle Reclamation (`STANDBY` after `idle_unload_seconds`)** | `Whisper` & `MLX` unloaded (`gc.collect()` + Metal cache clear); Wake KWS retained | Returns to **`~150–220 MB`** | **`0.0 MB`** | **`< 3.5%`** | Stable (`>= 40%` system free) |

> **Baseline Measured Anchor Points (Verified on this M1 8 GB host):** PySide6 import base `55.61 MB`; Phase 05 `whisper-large-v3-turbo-q5_0` + `qwen2.5-1.5b-4bit` combined `process_peak_rss_mb = 1,075.27 MB`, `mlx_peak_mb = 995.82 MB`, `44%` system-wide memory free. Always-On projections add ~30–60 MB CPU-only ONNX heap and will be measured empirically during Phase 06 verification.

---

## 2. Sequenced Engineering Work Breakdown

1. **Dependencies & Models (Blocked on Gate 1 & Gate 2):**
   - Add `sherpa-onnx` (`Apache-2.0`) via `uv add` targeting native `macosx_arm64` Python 3.12 wheel.
   - Download `sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01` (`Apache-2.0`) and `silero_vad.onnx` (`MIT`) into `~/Library/Application Support/PRIME/models/wake/`, verify SHA-256 digests, and configure `"HEY PRIME"` BPE tokens in `keywords.txt`.
2. **Configuration, Policy & State Machine (`src/prime/config/`, `src/prime/core/events.py`):**
   - Extend `AssistantState` with `STANDBY`, `WAKE_DETECTED`, `ERROR`, `CANCELLED`, `MICROPHONE_UNAVAILABLE`, `PERMISSION_DENIED`, `SUSPENDED`.
   - Update `ActivationConfig` & `save_config_toml()` so `wake_word_enabled`, `background_mic_enabled`, `double_clap_enabled`, `privacy_muted`, `wake_threshold`, `vad_silence_s`, and `launch_at_login_enabled` default to **safe `False`** and allow validated explicit opt-in.
   - Lock `AudioPolicy` security validation tests so enabling background mic requires explicit opt-in invariants cleanly.
3. **Wake-Word, VAD & Shared Standby Audio (`src/prime/voice/`):**
   - Implement `WakeModelRegistry` (allowlist + SHA-256 + path containment under `models/wake/`).
   - Implement `SherpaWakeWordEngine` + `SileroVADEndpointDetector` (`src/prime/voice/wake/`).
   - Upgrade `DoubleClapDetector` (`src/prime/voice/double_clap.py`) with onset/decay impulse validation and improved ambient noise adaptation.
   - Implement `AudioMonitorHub` (`src/prime/voice/monitor_hub.py`) with 16 kHz bounded pre-roll ring buffer, privacy mute kill-switch, permission revocation poll, audio device disconnect/reconnect recovery, and duplicate-trigger refractory cooldown.
4. **Auto-Unload, LaunchAgent & Single-Instance (`src/prime/core/`, `src/prime/system/macos/`, `src/prime/ui/`):**
   - Wire `idle_unload_seconds` inactivity monitor in `PrimeApp` to automatically reclaim Whisper/MLX Metal memory while idle in `STANDBY`.
   - Implement `SingleInstanceGuard` (`QLockFile` + `QLocalServer`/`QLocalSocket`) and `LaunchAgentManager` (`com.mrhrafi3.prime.plist`, `launchctl bootstrap/bootout gui/<uid>` — disabled until Gate 3/Settings opt-in).
   - Add `QSystemTrayIcon` + minimal HUD controls (`STANDBY`, Privacy Mic Mute switch, `Hey PRIME` / Double-Clap status, tray Show/Mute/Quit) preserving the existing JARVIS theme.
5. **Benchmarks, Acceptance Tests & Phase 06 Documentation (`tests/`, `phase-06-reports/`):**
   - Unit, integration, security, UI, offline audio-injection wake-word/double-clap tests, and M1 standby/latency/memory benchmarks.
   - Author full Phase 06 audit, architecture, benchmark, security, privacy, troubleshooting, setup, and completion reports.

---

## 3. Measurable Phase 06 Acceptance Criteria

| ID | Criterion | Measurable Target |
| :--- | :--- | :--- |
| **AC-01** | **Safe Defaults & Zero Silent Activation** | Fresh config has `wake_word_enabled=False`, `background_mic_enabled=False`, `double_clap_enabled=False`, and `launch_at_login_enabled=False`; cold start triggers **0 TCC prompts** and **0 InputStreams**. |
| **AC-02** | **Offline Wake-Word Detection (`"Hey PRIME"`)** | `SherpaWakeWordEngine` detects `"Hey PRIME"` offline with `socket.create_connection` blocked (`<= 350 ms` post-phrase trigger latency, tunable threshold avoiding false triggers on 60s ambient speech/silence fixture). |
| **AC-03** | **Hands-Free End-to-End Voice Flow** | `STANDBY -> WAKE_DETECTED -> LISTENING -> TRANSCRIBING -> THINKING -> SPEAKING -> STANDBY` completes Bangla & English commands automatically via VAD endpointing without keypresses, including barge-in interruption and zero duplicate triggers. |
| **AC-04** | **Improved Double-Clap (Opt-In)** | Rejects steady loud speech/noise spikes; triggers reliably on `0.1s–0.8s` clap impulse pairs; immediately closes audio stream when disabled or muted. |
| **AC-05** | **Standby Resource Discipline (M1 8 GB)** | Standby CPU `<= 5%` (target `~1–3.5%` w/ VAD gate), standby RSS `<= 250 MB`, Metal active `0.0 MB` after idle-unload timeout, swap delta `~0 MB` during 10-minute standby soak. |
| **AC-06** | **Resilience & Revocation Safety** | Simulated mic disconnect triggers `MICROPHONE_UNAVAILABLE` and auto-recovers upon reconnect; simulated TCC revocation immediately stops stream -> `PERMISSION_DENIED`; privacy mute instantly stops callbacks (`0` audio buffered). |
| **AC-07** | **LaunchAgent & Single-Instance** | Valid `com.mrhrafi3.prime.plist` passes `plutil -lint`, loads/unloads cleanly in `gui/<uid>` session ONLY upon approval, restarts on crash (`SuccessfulExit=false`), exits cleanly on Quit (`0`), and second `prime ui` focuses existing window without duplicate process. |
| **AC-08** | **Zero Cloud / Zero Audio Persistence / Full CI** | `0` network calls for wake/VAD/STT/LLM/TTS; `0` `.wav`/raw audio files persisted on disk; `ruff check`, `ruff format --check`, `pytest -v`, and `prime doctor` pass 100%. |

---

## 4. Explicit Phase 06 Approval Gates (Action Required Before Coding)

Per Section 2.4 & Section 13 rules, source modifications, dependency installs, asset downloads, macOS TCC/LaunchAgent registrations, and Git pushes are paused pending explicit approval:

### Gate 1 — New Runtime Dependency
- **Package:** `sherpa-onnx==1.12.40` (Apache License 2.0, compiled C++/ONNX Runtime wheel for `cp312-macosx_arm64`).
- **Why Required:** Provides both offline streaming open-vocabulary Keyword Spotting (`"Hey PRIME"`) and built-in `SileroVAD` streaming voice-activity endpointing without `torch` or `tflite-runtime` breakage.
- **Disk / RAM Impact:** `~20 MB` disk in `.venv`; `~30–60 MB` RAM when active in Standby.
- **macOS Settings Changed:** None. Reversible cleanly via `uv remove sherpa-onnx`.

### Gate 2 — Offline Model Weights Download
- **Assets (into `~/Library/Application Support/PRIME/models/wake/`, outside Git):**
  1. `sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01` (Apache 2.0, `k2-fsa/sherpa-onnx` GitHub Releases, `~5–10 MB` extracted ONNX + `tokens.txt` + `bpe.model`).
  2. `silero_vad.onnx` (MIT License, `k2-fsa/sherpa-onnx` / `snakers4/silero-vad`, `~2 MB`).
- **Why Required:** Acoustic encoder/decoder/joiner + BPE tokenizer for `"Hey PRIME"` and lightweight VAD gate / end-of-speech endpointing.
- **Disk / RAM Impact:** `~10–15 MB` total disk; `0` impact until standby is enabled. Fully reversible by deleting `models/wake/`.

### Gate 3 — Live Hardware TCC & LaunchAgent Testing Scope
- **Code/Tests Scope:** Safe to implement and verify LaunchAgent plist generation/validation (`plutil -lint` + unit tests) and isolated `AudioMonitorHub` / UI tray / wake engine tests offline without touching host LaunchAgents or triggering hardware TCC dialogs automatically.
- **Explicit Approval Needed Only If/When:** You want us to (a) run live microphone wake-word hardware verification (`AVCaptureDevice`), or (b) actually register `launchctl bootstrap gui/<uid> ~/Library/LaunchAgents/com.mrhrafi3.prime.plist` into your macOS login session (keeping it reversible via `bootout` + removal). *(You may approve Code + Gate 1 + Gate 2 first, and approve live LaunchAgent registration separately at verification time!)*
