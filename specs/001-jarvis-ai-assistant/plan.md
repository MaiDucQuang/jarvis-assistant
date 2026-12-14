# Implementation Plan: J.A.R.V.I.S.-Inspired Personal AI Assistant

**Branch**: `001-jarvis-ai-assistant` | **Date**: 2026-12-11 | **Spec**: [spec.md](file:///C:/Users/quangmd/.gemini/antigravity/scratch/jarvis-assistant/specs/001-jarvis-ai-assistant/spec.md)

**Input**: Feature specification from `/specs/001-jarvis-ai-assistant/spec.md`

## Summary

Build a modular, local-first J.A.R.V.I.S.-inspired personal AI assistant for desktop workstations (Windows primary) supporting real-time bilingual (Vietnamese/English) voice and text conversation with <300ms barge-in interruption, on-demand visual perception (screen & webcam), safe OS/workspace automation and LAN smart-device auto-discovery behind an explicit confirmation gate, persistent cross-session personal memory, proactive briefings/system alerts, an extensible skill plugin architecture, and toggleable dual UI modes (Web HUD + Desktop Overlay/Tray).

## Technical Context

**Language/Version**: Python 3.11+ (`asyncio` core daemon) + Vanilla HTML/CSS/JS (Web HUD) + `tkinter`/`pystray` (Desktop Overlay & Tray)

**Primary Dependencies**:
- Server & API: `fastapi`, `uvicorn`, `pydantic`, `websockets`, `httpx`
- LLM & Vision: `litellm` (Gemini/OpenAI/Anthropic multimodal + local `ollama`/`llava` offline fallback)
- Vision Capture: `mss` (screen capture), `opencv-python-headless` (optional webcam)
- Voice Pipeline: `sounddevice`, `openwakeword`, `silero-vad`, `faster-whisper`, `edge-tts`, `piper-tts`
- Smart Home & System: `zeroconf` (mDNS/SSDP auto-discovery), `psutil`, `apscheduler`
- Desktop Overlay: `pystray`, `Pillow`, `tkinter` (built-in)

**Storage**: `SQLite` (`aiosqlite` + FTS5) for profiles, sessions, schedules, and `ActionAuditLog`; embedded `ChromaDB` (or `sqlite-vec`) for semantic `MemoryEntry` recall

**Testing**: `pytest`, `pytest-asyncio`, `httpx` (API & WebSocket contract tests)

**Target Platform**: Windows 10/11 desktop (primary), cross-platform compatible with Linux/macOS + Android Mobile Companion (targeted for Redmi Note 13 Pro 5G / HyperOS)

**Project Type**: Local desktop daemon + Web HUD + CLI client

**Performance Goals**: <2s response start latency; <300ms barge-in TTS interruption; <5% idle CPU during wake-word/VAD standby

**Constraints**: Local-first privacy & auditability; graceful degradation when offline or without microphone; mandatory confirmation gate for destructive actions

**Scale/Scope**: Single-user personal workstation; 5+ built-in skills + dynamic plugin directory

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- `.specify/memory/constitution.md` is currently an unpopulated template; no project-specific constitution violations apply.
- **Design Gates Verified (Pre- & Post-Phase 1)**:
  - *Modularity*: Core orchestrator, voice pipeline, memory store, and skills are decoupled behind typed interfaces (`BaseSkill`, `MemoryStore`, `LLMProvider`).
  - *Safety-First*: `ActionGuard` enforces confirmation on all `confirm`/`restricted` skills and logs every invocation to `ActionAuditLog`.
  - *Testability*: Every layer has unit, contract, and integration test targets without requiring live mic/cloud keys in CI.

## Project Structure

### Documentation (this feature)

```text
specs/001-jarvis-ai-assistant/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
└── contracts/           # Phase 1 output
    ├── assistant-api.md
    └── skill-plugin-contract.md
```

### Source Code (repository root)

```text
src/jarvis/
├── main.py                  # Daemon entrypoint (FastAPI + background services)
├── config.py                # Pydantic settings & .env loader
├── cli.py                   # Terminal chat & admin CLI
├── core/
│   ├── orchestrator.py      # Conversation loop, tool-calling, persona prompt
│   ├── action_guard.py      # Confirmation gate & ActionAuditLog writer
│   └── llm_client.py        # Cloud + Ollama fallback adapter
├── voice/
│   ├── audio_io.py          # sounddevice mic stream & cancellable speaker output
│   ├── wake_word.py         # openwakeword + push-to-talk trigger
│   ├── vad.py               # silero-vad speech & barge-in detector
│   ├── stt.py               # faster-whisper bilingual transcription
│   └── tts.py               # edge-tts + piper-tts offline fallback
├── memory/
│   ├── database.py          # aiosqlite schema & repositories
│   └── vector_store.py      # Semantic MemoryEntry retrieval & management
├── proactive/
│   ├── scheduler.py         # APScheduler briefings & reminders
│   └── monitor.py           # psutil threshold watcher
├── skills/
│   ├── base.py              # BaseSkill, RiskLevel, SkillRegistry
│   ├── system_monitor.py    # CPU, RAM, disk, battery status
│   ├── app_launcher.py      # Open desktop apps & URLs
│   ├── file_manager.py      # Search/read/organize/delete (confirm-gated)
│   ├── vision.py            # Screen & webcam capture + multimodal analysis
│   ├── smart_home.py        # LAN auto-discovery (mDNS/SSDP/HA), IR presets & device control
│   ├── ir_presets.py        # Built-in IR code profiles (AC, TV, fan) for Android IR blaster
│   ├── web_search.py        # Web lookup skill
│   └── reminders.py         # Create/list/cancel reminders
└── api/
    ├── routes.py            # REST endpoints (/api/health, /memories, /devices, etc.)
    ├── websocket.py         # /ws/assistant real-time protocol (PC + Mobile Companion)
    ├── hud/                 # Futuristic J.A.R.V.I.S. Web HUD (toggleable)
    └── overlay.py           # Windows Desktop Overlay & System Tray widget (toggleable)

mobile/android-companion/    # Android Companion app for Redmi Note 13 Pro 5G (ConsumerIrManager, mic, camera, alerts, OTA updater)

.github/workflows/
├── ci.yml                   # Ruff + Pytest CI on push/PR
└── release.yml              # Build signed Android APK + ota-manifest.json -> GitHub Releases

tests/
├── unit/
├── contract/
└── integration/
```

**Structure Decision**: Single Python package (`src/jarvis/`) with an embedded static Web HUD (`src/jarvis/api/hud/`), keeping deployment to a single local process while maintaining clean separation between voice, reasoning, memory, proactive services, and extensible skills.

## Complexity Tracking

> No constitution violations requiring justification.
