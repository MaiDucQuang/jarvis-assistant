# Phase 0 Research: J.A.R.V.I.S.-Inspired Personal AI Assistant

**Feature**: `001-jarvis-ai-assistant` | **Date**: 2026-12-11

## 1. Core Runtime & Architecture

- **Decision**: Python 3.11+ (`asyncio`) backend daemon exposing a local FastAPI + WebSocket server, paired with a lightweight CLI client and a browser-based J.A.R.V.I.S. HUD UI.
- **Rationale**: Python has the strongest ecosystem for local audio/VAD/STT/TTS, OS automation (`psutil`, `pywinauto`, `subprocess`), LLM tool-calling, and local vector/SQLite storage. Separating the core daemon from the HUD/CLI over WebSocket lets voice, text, and visual HUD stay synchronized in real time.
- **Alternatives considered**:
  - *Node.js / TypeScript*: Great for web UI and Electron, but weaker native support for local VAD (`silero-vad`), `faster-whisper`, and `piper-tts`.
  - *Pure Desktop GUI (PyQt/Tkinter)*: Harder to style as a fluid, animated J.A.R.V.I.S. HUD compared to web technologies (HTML5/CSS/Canvas/WebSocket).

## 2. Voice Pipeline (Wake Word, VAD, STT, TTS & Barge-In)

- **Decision**: Modular streaming audio pipeline using `sounddevice` (audio I/O), `openwakeword` (wake word), `silero-vad` (voice activity detection & barge-in), `faster-whisper` (local STT with Vietnamese/English support), and `edge-tts` with `piper-tts` offline fallback (TTS).
- **Rationale**:
  - `silero-vad` runs locally in ~1ms per audio chunk, enabling <300ms barge-in detection to cancel active TTS playback immediately (`SC-002`).
  - `faster-whisper` provides accurate bilingual (Vietnamese + English) transcription locally without cloud latency or privacy leaks.
  - `edge-tts` delivers natural voices with low latency, while `piper-tts` guarantees offline speech output (`FR-010`).
- **Alternatives considered**:
  - *Cloud-only Realtime Voice API*: Lower setup effort, but fails offline, increases ongoing cost, and locks into a single vendor.
  - *PyAudio*: Functional, but `sounddevice` offers cleaner NumPy array integration and cross-platform Windows/Linux support.

## 3. Reasoning Engine & Offline Fallback

- **Decision**: Provider-agnostic LLM Orchestrator using structured tool-calling (e.g., LiteLLM or thin adapter supporting Gemini, OpenAI, and local Ollama).
- **Rationale**: Supports state-of-the-art cloud reasoning for complex multi-step planning while automatically falling back to local Ollama models when internet connectivity is lost (`FR-010`).
- **Alternatives considered**:
  - *Hardcoded single-provider SDK*: Simpler initially, but creates vendor lock-in and no offline path.

## 4. Persistent Memory & Audit Storage

- **Decision**: `SQLite` (`aiosqlite` + FTS5) for structured records (`UserProfile`, `ConversationSession`, `ActionAuditLog`, `ScheduledTask`) + `sqlite-vec` (or `ChromaDB` embedded) for semantic `MemoryEntry` retrieval.
- **Rationale**: Zero-config, single-machine local persistence with 100% restart durability (`SC-005`), full inspect/delete control for user privacy (`FR-004`), and fast hybrid (keyword + semantic) recall.
- **Alternatives considered**:
  - *PostgreSQL + pgvector*: Overkill for a single-user personal desktop assistant.
  - *Plain JSON files*: Lacks transactional safety, concurrent async access, and semantic search.

## 5. Skill / Plugin System & Confirmation Gate

- **Decision**: Declarative `BaseSkill` contract with Pydantic parameter schemas, a `risk_level` (`safe`, `confirm`, `restricted`), and a central `ActionGuard` middleware that intercepts non-`safe` calls before execution.
- **Rationale**: Guarantees 100% interception of destructive actions (`SC-004`, `FR-006`), logs every invocation to `ActionAuditLog` (`FR-008`), and lets new skills be dropped into a `skills/` directory without touching core code (`SC-006`, `FR-009`).
- **Alternatives considered**:
  - *Unstructured function calling*: Risks executing destructive OS commands without user confirmation or audit trail.

## 6. Proactive Scheduler & System Monitoring

- **Decision**: `APScheduler` (async) for time-based briefings/reminders + background `psutil` watcher with configurable cooldowns and thresholds.
- **Rationale**: Lightweight, persists jobs in SQLite, and avoids notification spam via cooldowns and quiet-hours support (`FR-007`).
- **Alternatives considered**:
  - *OS-level Task Scheduler / cron*: Platform-specific and disconnected from the assistant's live conversation/voice session.

## 7. Visual Perception (Vision in v1)

- **Decision**: On-demand screen capture via `mss` + optional webcam capture via `opencv-python-headless` (`cv2`), encoded as PNG/JPEG and passed to multimodal LLM endpoints (e.g., Gemini / GPT-4o via `litellm`, or local `llava`/`qwen2.5-vl` via Ollama).
- **Rationale**: `mss` is ultra-fast and cross-platform for multi-monitor screenshots; `opencv-python-headless` avoids heavy GUI Qt conflicts. Capture is strictly on-demand (never continuous recording) with toggleable `vision_enabled` / `camera_enabled` flags (`FR-011`).

## 8. Smart Device Auto-Discovery & Redmi Note 13 Pro 5G IR Companion

- **Decision**: Hybrid local discovery using `zeroconf` (mDNS for ESPHome, Matter, Chromecast, Hue, Home Assistant) + SSDP/UPnP scan + Home Assistant REST/WebSocket bridge (`httpx`), paired with an **Android Mobile Companion** (targeted for **Redmi Note 13 Pro 5G** on HyperOS) that exposes `ConsumerIrManager` over `WS /ws/assistant`.
- **Rationale**: Pure local mDNS/SSDP finds Wi-Fi/LAN devices automatically (`FR-012`), while the Redmi Note 13 Pro 5G's built-in IR blaster lets J.A.R.V.I.S. control legacy IR appliances (AC, TV, fan) without buying extra hardware (`FR-013`). Because `ConsumerIrManager` is transmit-only (no IR receiver on the phone), IR appliances use a local preset IR database (frequency + pulse pattern by brand/model) instead of raw IR learning on the phone.
- **Alternatives considered**:
  - *External Wi-Fi IR Blaster (Broadlink RM4 / Tuya IR)*: Supported optionally via Home Assistant/LAN, but not required when using the Redmi Note 13 Pro 5G companion.

## 9. Dual UI Modes (Toggleable Web HUD + Desktop Overlay)

- **Decision**: Keep the Web HUD (`src/jarvis/api/hud/`) served by FastAPI, and add an optional lightweight Windows Desktop Overlay + System Tray widget (`pystray` + `tkinter` transparent/frameless floating arc widget) connected to the same `WS /ws/assistant` backend. Both UI modes can be enabled/disabled independently in `UserProfile` / `config.py`.
- **Rationale**: Users can use the rich full-screen sci-fi Web HUD when desired, or keep a minimal floating J.A.R.V.I.S. orb/tray icon on their desktop without keeping a browser tab open (`FR-001`).

## 10. GitHub CI/CD Deployment & Mobile OTA Updates

- **Decision**: Host source code on GitHub with two GitHub Actions workflows:
  1. `ci.yml`: Runs `ruff` and `pytest` on every push/PR to `main`.
  2. `release.yml`: Triggered on `v*.*.*` tags; builds the signed Android Companion APK (`assembleRelease`), computes its `sha256`, generates `ota-manifest.json`, and publishes both to **GitHub Releases**.
- **Mobile OTA Flow**: The Redmi Note 13 Pro 5G app checks `ota-manifest.json` directly from GitHub Releases (or via `GET /api/mobile/ota/latest` on the PC daemon when offline/on LAN), verifies the APK's SHA-256 hash, downloads it, and triggers Android's `FileProvider` + `REQUEST_INSTALL_PACKAGES` installer. IR preset updates (`ir_presets.json`) sync over WebSocket/HTTP without an APK reinstall.
- **Rationale**: Zero-cost, automated build and distribution pipeline using GitHub Releases without needing Google Play Store publishing, while ensuring cryptographic integrity (`sha256`) before installing APKs on HyperOS.
