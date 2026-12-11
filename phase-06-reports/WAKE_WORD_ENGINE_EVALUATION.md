# PRIME — Phase 06 Offline Wake-Word Engine Evaluation ("Hey PRIME")

**Target Phrase:** `"Hey PRIME"`  
**Target Environment:** macOS Apple Silicon (`M1`, `arm64`, `8 GB Unified Memory`), Python `3.12`, 100% Offline, MIT Core  
**Evaluation Date:** 2026-11-26  
**Methodology:** Web technical verification against package metadata, license files, architecture docs, and Phase 05 local audio/Whisper observations. *(No dependencies installed or weights downloaded during evaluation.)*

---

## 1. Candidate Engines Evaluated

1. **Candidate A — `sherpa-onnx` Open-Vocabulary Keyword Spotting (`k2-fsa/sherpa-onnx` + `sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01` + `silero_vad.onnx`)**
2. **Candidate B — `openWakeWord` (`dscripka/openWakeWord` via ONNX Runtime)**
3. **Candidate C — Picovoice Porcupine (`pvporcupine`)**
4. **Candidate D — Energy/VAD Gate + `pywhispercpp` (`ggml-small-q5_1`) Keyword Verifier** *(Zero new runtime deps baseline)*

---

## 2. Detailed Comparison Matrix

| Criterion | A: `sherpa-onnx` KWS (+ Silero VAD) | B: `openWakeWord` (ONNX) | C: Picovoice `pvporcupine` | D: Energy + `pywhispercpp` (`small`) |
| :--- | :--- | :--- | :--- | :--- |
| **Offline Capability** | **100% offline** (zero init ping, zero API key) | **100% offline** runtime (embedding weights cached locally) | **Partial / Fails rule:** requires internet AccessKey check on startup & Console account | **100% offline** |
| **Apple Silicon (`arm64` / Python 3.12)** | Native prebuilt `cp312-macosx_11_0_arm64` wheel (`~15–25 MB`), deps: `numpy` (+ `huggingface-hub` already present) | **Broken `pyproject` resolution:** hard-depends on `tflite-runtime` (no `cp312 macosx_arm64` wheel), forcing fragile `--no-deps` installs | Native `arm64` binary | Already installed (`pywhispercpp 1.5.1`) |
| **Custom `"Hey PRIME"` Support** | **Native open-vocabulary BPE tokens (`keywords.txt`)** — zero retraining needed; supports accent/boost/threshold tuning (`HEY PRIME`, `HEY CRIME` phonetic guard tests) | **Requires custom model training** (`hey_prime.onnx` does not exist prebuilt); needs multi-GB PyTorch + Piper TTS synthetic training pipeline or third-party service | Requires closed Picovoice Console web training -> proprietary `.ppn` | Zero training, promptable |
| **Projected Standby CPU (M1)** | Low (`< 5%` single core; Zipformer `3.3M` runs ~20–26x real-time; < 2% when gated by Silero VAD `< 1 ms` per 32ms frame) | Very low (`~1–3%` CPU per 80ms frame) | Very low (`< 2%` CPU) | **Unsuitable / High spike risk** whenever ambient sound triggers Whisper Metal pass (`~591 ms` GPU burst) |
| **Projected Standby RAM** | **~30–60 MB** heap (`< 5–10 MB` disk models + `~2 MB` `silero_vad.onnx`) | **~30–60 MB** heap (`~35–40 MB` embeddings) | ~15–30 MB heap | **412 MB** (`small-q5_1`) resident or slow cold reload on every utterance |
| **Detection Latency** | **~150–320 ms** (320 ms encoder chunk + streaming joiner) | ~100–300 ms | ~80–200 ms | ~600–1200 ms |
| **False-Positive / False-Negative Control** | Tunable per-phrase **boost score** (`:1.5`) & **trigger threshold** (`#0.25–0.5`) + Silero VAD gate + secondary debounce cooldown | Fixed sigmoid threshold on custom classifier; custom training quality sensitive to synthetic speaker diversity | High quality on commercial engine, not user-tunable below `.ppn` threshold | **Poor on `"PRIME"`**: Phase 05 benchmark showed synthetic `"PRIME"` mis-transcribed as `"Crime"` cleanly on both `small` and `large-v3-turbo`! |
| **Bangla + English Environment Compatibility** | Dual-role bonus: **Silero VAD** (`silero_vad.onnx`) also provides exact end-of-speech endpointing for **both** Bangla and English commands in `LISTENING` state | Wake classification only; no Bangla phoneme calibration without multi-lingual negative/positive retraining | Commercial wake-only | Poor on Bangla (`small` fails Bangla; `turbo` too heavy for 24/7 wake) |
| **License & Redistribution** | **Apache 2.0** (`sherpa-onnx` & `gigaspeech-3.3M`) + **MIT** (`silero_vad.onnx`) — 100% compatible with MIT PRIME | Apache 2.0 runtime; custom web-trained commercial terms can apply unless self-trained from scratch | **Proprietary / Commercial AccessKey + closed binaries** (incompatible with PRIME offline-init & open MIT design) | MIT |

---

## 3. Architectural Recommendation

**Recommended Primary Stack:** **Two-Stage `silero_vad.onnx` + `sherpa-onnx` Open-Vocabulary KWS (`sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01`)**, paired inside one shared 16 kHz standby pipeline (`AudioMonitorHub`) that also drives opt-in `DoubleClapDetector` and hands-free VAD end-of-utterance segmentation.

### Why This Wins for PRIME on M1 8 GB:
1. **Clean Dependency Graph:** Single native Apple Silicon Python 3.12 wheel (`sherpa-onnx==1.12.40`) requiring zero `torch`, zero `tflite-runtime` workarounds, zero Picovoice cloud AccessKeys, and 100% permissive Apache-2.0 / MIT licensing.
2. **Immediate `"Hey PRIME"` Calibration Without Cloud Services:** `keywords.txt` generates exact subword BPE tokens from `bpe.model` + `tokens.txt` so `"HEY PRIME"` can be tested and threshold-tuned directly against real M1 hardware audio and noise datasets, plus optionally hardened by phonetic alias/rejection tests.
3. **Solves Two Phase 06 Problems at Once:** `silero_vad.onnx` (`~2 MB`, MIT) acts both as (a) an ultra-cheap standby speech gate so ambient silence skips neural encoder decoding, and (b) a reliable multilingual (Bangla + English) end-of-speech endpointer during hands-free `LISTENING` mode after wake or double-clap activation.
4. **Protects M1 8 GB Unified Memory:** Keeps standby voice monitoring entirely off Apple Metal GPU (`provider="cpu"`, 1–2 CPU threads, `~30–60 MB` RAM), allowing Whisper STT and MLX LLM weights to stay unloaded (`0 MB` Metal active) during standby until `"Hey PRIME"` or Double-Clap fires.

### Honest Risk & Validation Requirement
- `sherpa-onnx-kws-zipformer-gigaspeech-3.3M` was trained primarily on English GigaSpeech speech; detection recall for Bangladeshi-accented English `"Hey PRIME"` vs false triggers in noisy Bangla/English rooms **must be empirically measured during Phase 06 testing** after Gate 1/2 approvals, tuning `keywords_score` / `keywords_threshold` and evaluating whether multiple pronunciation rows or `openWakeWord` custom training fallback is needed.
