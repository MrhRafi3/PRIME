# PRIME — Always-On Architecture, LaunchAgent Design & Risk Matrix (Phase 06)

**Bundle ID:** `com.mrhrafi3.prime`  
**Scope:** Always-On Standby Lifecycle, Shared Audio Hub, Privacy Switch, macOS LaunchAgent (`Aqua`), Security & Permission Matrix  

---

## 1. Phase 06 State Machine (`AssistantState`)

Extending `src/prime/core/events.py` while keeping backwards compatibility for `IDLE`:

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> STARTING : bootstrap()
    STARTING --> IDLE : Standby / always-on opted-out or mic muted
    STARTING --> STANDBY : Always-on opted-in & mic granted
    STARTING --> PERMISSION_DENIED : Mic TCC denied / not_determined
    STARTING --> MICROPHONE_UNAVAILABLE : No input device / stream error

    STANDBY --> WAKE_DETECTED : "Hey PRIME" or Double-Clap
    IDLE --> WAKE_DETECTED : Opt-in Double-Clap (if enabled)
    IDLE --> LISTENING : Push-to-Talk pressed
    WAKE_DETECTED --> LISTENING : Pre-roll + active capture (< 150ms)

    LISTENING --> TRANSCRIBING : VAD end-of-speech / PTT release
    LISTENING --> CANCELLED : Escape / Cancel / Silence-timeout
    TRANSCRIBING --> THINKING : Non-empty transcript
    TRANSCRIBING --> CANCELLED : Empty audio / cancelled
    THINKING --> SPEAKING : Reply complete & TTS enabled
    SPEAKING --> WAKE_DETECTED : Barge-in / Interrupt trigger
    SPEAKING --> STANDBY : TTS finished / stopped (always-on active)
    SPEAKING --> IDLE : TTS finished / stopped (PTT mode)

    CANCELLED --> STANDBY : Reset cleanly
    STANDBY --> SUSPENDED : Manual privacy mute / sleep
    SUSPENDED --> STANDBY : Unmute / wake recovery
    STANDBY --> ERROR : Unrecoverable runtime failure
    MICROPHONE_UNAVAILABLE --> STANDBY : Audio device reconnected
```

### Duplicate-Trigger & Debounce Protections
- **Wake Cooldown Lock:** After transitioning `STANDBY -> WAKE_DETECTED`, further wake or double-clap events are ignored until returning to `STANDBY`/`IDLE` plus a `1.5s` post-interaction refractory window (preventing PRIME's own TTS echo `"Hey PRIME..."` from re-triggering activation).
- **STT/LLM Lazy Warmup & Idle-Unload:** Wire `idle_unload_seconds` (configurable, default `300s`; optional faster standby reclaim e.g. `120s`) so Whisper STT and MLX LLM automatically unload after standby inactivity while returning `STANDBY` RAM cleanly to baseline.

---

## 2. Shared Standby Audio Architecture (`AudioMonitorHub`)

```text
CoreAudio / PortAudio (16 kHz mono float32, 512-frame / 32 ms or 1024-frame blocks, RAM-only)
   │
   ├──[privacy_muted == True OR opt-in disabled]──▶ InputStream STOPPED / CLOSED (0% mic access)
   │
   ▼ (Only when explicit user opt-in == True AND macOS Mic TCC == GRANTED)
┌─────────────────────────────────────────────────────────────────────────┐
│                    AudioMonitorHub (Single InputStream)                 │
│  • Ring Pre-Roll Buffer (2.0s max float32 RAM; zeroed on mute/shutdown) │
│  • Device Health Watchdog + Permission Poll (no TCC popup!)             │
└───────┬──────────────────────────┬───────────────────────────┬──────────┘
        │ (Standby / Active)       │ (Standby, if opted in)    │ (LISTENING)
        ▼                          ▼                           ▼
 Silero VAD Gate (~2 MB ONNX)   DoubleClapDetector         Active Command Buffer
   │ (if wake_word_enabled)       (impulse attack/decay     + VAD Endpointing
   ▼                               & noise-floor filter)    (min_silence ~1.2s,
 sherpa-onnx KWS Spotter                                     max_utterance 20s)
   ("Hey PRIME" keywords.txt)
```

### Microphone Interruption, Disconnection & Revocation Recovery
1. **Live Input Stream Callback Status / Watchdog:** If macOS interrupts audio (sleep/wake, Bluetooth HFP switch, USB mic unplug, PortAudio error), `AudioMonitorHub` catches the failure, tears down the broken stream cleanly, scrubs RAM buffers, emits `MICROPHONE_UNAVAILABLE` (or `SUSPENDED` on macOS sleep), and runs bounded exponential-backoff checks (`2s -> 5s -> 15s`, zero hardware prompt) querying `sounddevice.query_devices()` until a valid input device returns.
2. **Permission Revocation Enforcement:** Periodic non-prompting checks via `AVCaptureDevice.authorizationStatusForMediaType_` detect if the user revokes Mic access in macOS System Settings; `AudioMonitorHub` immediately closes the `InputStream`, clears buffers, disables standby, and enters `PERMISSION_DENIED` with an explicit UI notice.
3. **Manual Privacy Mute Switch:** Hardware mic access is physically released (stream stopped & closed, `0` callbacks) immediately whenever **Mute Microphone** is toggled in the HUD header, Voice panel, or tray menu.

---

## 3. macOS `LaunchAgent` & Single-Instance Lifecycle

### LaunchAgent Plist (`~/Library/LaunchAgents/com.mrhrafi3.prime.plist`)
- **User-Session Only (Zero Root / Zero LaunchDaemon):** Runs strictly inside user GUI `Aqua` domain (`LimitLoadToSessionType = Aqua`, `ProcessType = Interactive`).
- **Crash-Only Restart Policy:**
  - `RunAtLoad = true`
  - `KeepAlive = {"SuccessfulExit": false}` (restarts automatically ONLY on crash/non-zero exit; stays exited when user clicks **Quit PRIME** cleanly!)
  - `ThrottleInterval = 10` (prevents tight crash-restart loops)
- **Invocation Command:**
  - `<venv>/bin/python -m prime ui --tray --standby` (or `--background` so it starts silently in menu bar tray if user enables auto-start at login, without stealing focus on login).
- **Single-Instance Coordination (`SingleInstanceGuard`):**
  - Uses `QLockFile` (`~/Library/Application Support/PRIME/prime.lock`) + `QLocalServer` UNIX domain socket (`~/Library/Application Support/PRIME/prime.ipc`, `0700` dir / `0600` socket).
  - If a second `prime ui` launches while LaunchAgent instance is active, the new client sends `"SHOW"` over `QLocalSocket` to focus the running HUD and exits `0` immediately — preventing duplicate CoreAudio streams, duplicate model loads, or SQLite contention.
- **Explicit Approval & Easy Removal (`LaunchAgentManager`):**
  - Strictly CLI/UI opt-in **after** explicit user approval:
    - Install/Enable: `launchctl bootstrap gui/<uid> ~/Library/LaunchAgents/com.mrhrafi3.prime.plist`
    - Disable/Uninstall: `launchctl bootout gui/<uid> ~/Library/LaunchAgents/com.mrhrafi3.prime.plist` + delete plist file.

---

## 4. Phase 06 Risk & Permission Matrix

| Feature / Operation | Risk Tier | Permission Scope | Default State | Approval / Safeguard | Reversible? |
| :--- | :---: | :--- | :---: | :--- | :--- |
| Continuous Mic Standby Monitoring (`background_mic_enabled`) | **Tier 2** | `MICROPHONE` | **Disabled (`False`)** | Requires explicit opt-in toggle + macOS Mic TCC `GRANTED` + visible tray/HUD indicator + one-click Privacy Mute | Yes (instant stop/mute) |
| Wake-Word Detection (`"Hey PRIME"`) (`wake_word_enabled`) | **Tier 1/2** | `MICROPHONE` (shared hub) | **Disabled (`False`)** | Only runs locally in RAM when `background_mic_enabled=True` + unmuted; zero cloud audio | Yes |
| Double-Clap Detection (`double_clap_enabled`) | **Tier 1/2** | `MICROPHONE` (shared hub) | **Disabled (`False`)** | Improved attack/decay filter; immediately stops stream on opt-out or mute | Yes |
| macOS Login LaunchAgent (`com.mrhrafi3.prime.plist`) | **Tier 2** | User `~/Library/LaunchAgents/` (`Aqua`, non-root) | **Not Installed** | **Approval Gate 3** + UI Settings confirmation required before writing plist or running `launchctl bootstrap` | Yes (`launchctl bootout` + `rm` plist / Settings toggle) |
| Installing `sherpa-onnx` | Build Dep | Local `.venv` / `uv.lock` | **Not Installed** | **Approval Gate 1** before `uv add` | Yes (`uv remove`) |
| Downloading KWS + Silero VAD ONNX Models | Asset | `~/Library/Application Support/PRIME/models/wake/` | **Not Downloaded** | **Approval Gate 2** + SHA-256 checksum & license verification; excluded from Git | Yes (`rm` directory) |
| Accessibility / Screen Recording / Automation / Full Disk | **N/A** | `SCREEN_RECORDING`, `AUTOMATION`, `CAMERA` | **Disabled / Deferred** | **NOT requested or enabled in Phase 06** (reserved for Phases 07–08) | N/A |

---

## 5. Minimal UI Modifications Needed (Preserving JARVIS HUD)

Only minimal, cohesive additions inside the existing [Main.qml](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/ui/qml/Main.qml), [JarvisHud.qml](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/ui/qml/JarvisHud.qml), [SettingsDialog.qml](file:///Users/rafi/Documents/PROJECTS/AI%20DEVELOPMENT/PRIME/src/prime/ui/qml/SettingsDialog.qml), and tray support (`QSystemTrayIcon`):
- **Header / Status Pill & HUD:** Display `STANDBY`, `WAKE DETECTED`, `PERMISSION DENIED`, `MIC UNAVAILABLE`, `SUSPENDED`, plus persistent **"MIC LIVE: STANDBY"** vs **"MIC MUTED"** privacy switch pill.
- **Settings Modal:** Add opt-in toggles for **Always-On Background Standby ("Hey PRIME")**, **Wake Sensitivity slider**, **Idle Auto-Unload timeout**, and **Start PRIME at macOS Login (LaunchAgent)** toggle + Uninstall button (with confirmation).
- **Menu Bar Tray (`QSystemTrayIcon`):** Show/Hide HUD window, Toggle Mic Privacy Mute, View Standby Status, and Clean Quit (`exit 0`).
