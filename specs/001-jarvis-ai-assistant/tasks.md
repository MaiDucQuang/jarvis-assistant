---

description: "Actionable, dependency-ordered task list for J.A.R.V.I.S.-Inspired Personal AI Assistant"
---

# Tasks: J.A.R.V.I.S.-Inspired Personal AI Assistant

**Input**: Design documents from `/specs/001-jarvis-ai-assistant/`
**Prerequisites**: `plan.md` (required), `spec.md` (required), `research.md`, `data-model.md`, `contracts/`

**Tests**: Not explicitly requested as TDD in `spec.md`, so core implementation tasks are prioritized with focused validation tasks in the Polish phase per `quickstart.md`.

**Organization**: Tasks are grouped by user story (`US1`–`US4`) to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`, `US4`)
- Exact file paths are included in every task description.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, Python package configuration, and directory structure

- [X] T001 Create project directory structure (`src/jarvis/`, `src/jarvis/core/`, `src/jarvis/voice/`, `src/jarvis/memory/`, `src/jarvis/proactive/`, `src/jarvis/skills/`, `src/jarvis/api/`, `src/jarvis/api/hud/`, `tests/unit/`, `tests/contract/`, `tests/integration/`) per `plan.md`
- [X] T002 Create `pyproject.toml` with Python 3.11+ metadata and dependencies (`fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `websockets`, `httpx`, `litellm`, `aiosqlite`, `chromadb`, `sounddevice`, `openwakeword`, `silero-vad`, `faster-whisper`, `edge-tts`, `piper-tts`, `mss`, `opencv-python-headless`, `zeroconf`, `pystray`, `Pillow`, `psutil`, `apscheduler`, `pytest`, `pytest-asyncio`)
- [X] T003 [P] Create `.env.example` and `.gitignore` (ignoring `.env`, `.venv/`, `*.db`, `data/`) at repository root
- [X] T004 [P] Configure Ruff linting/formatting and pytest asyncio settings in `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core configuration, database schema, LLM adapter, and FastAPI/WebSocket server skeleton that all user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 Implement Pydantic settings and `.env` loader in `src/jarvis/config.py`
- [X] T006 Implement `aiosqlite` database connection manager and schema migrations (tables: `user_profile`, `conversation_sessions`, `messages`, `memory_entries`, `action_audit_logs`, `scheduled_tasks`, `alert_rules`, `smart_devices` with FTS5 index) in `src/jarvis/memory/database.py`
- [X] T007 [P] Implement Pydantic domain models matching `data-model.md` constraints (`UserProfile` with `id="default"`, `language` in `["vi", "en", "auto"]`, `web_hud_enabled`, `desktop_overlay_enabled`, `mobile_companion_enabled`, `vision_screen_enabled`, `vision_camera_enabled`; `ConversationSession`; `Message` with `role` in `["user", "assistant", "system", "tool"]` and `input_mode` in `["voice", "text", "proactive"]`; `MemoryEntry` with `category` in `["preference", "fact", "project", "episode"]` and `confidence` 0.0–1.0; `ActionAuditLog` with `risk_level` in `["safe", "confirm", "restricted"]`, `confirmation_status` in `["not_required", "approved", "denied", "timed_out"]`, `execution_status` in `["success", "failed", "blocked"]`; `ScheduledTask`; `AlertRule`; `SmartDevice` with `protocol` in `["mdns", "ssdp", "home_assistant", "android_ir"]`, `device_type` in `["light", "switch", "climate", "tv", "fan", "media", "lock", "sensor", "other"]`, and optional `ir_profile_json`) in `src/jarvis/memory/models.py`
- [X] T008 [P] Implement `LLMClient` with `litellm` multimodal (text + image) cloud provider support and automatic local `ollama` offline fallback in `src/jarvis/core/llm_client.py`
- [X] T009 Implement FastAPI app skeleton and `GET /api/health` endpoint (`{"status": "ok", "voice_available": bool, "llm_mode": "cloud|offline"}`) in `src/jarvis/api/routes.py`
- [X] T010 Implement daemon entrypoint (`uvicorn` server startup, lifespan init/shutdown) in `src/jarvis/main.py`

**Checkpoint**: Foundation ready — user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Natural Voice & Text Conversation (Priority: P1) 🎯 MVP

**Goal**: Real-time bilingual (Vietnamese/English) voice and text conversation with wake-word/push-to-talk, natural TTS playback, <300ms barge-in interruption, and J.A.R.V.I.S. Web HUD + CLI.

**Independent Test**: Start the daemon, connect via HUD or CLI, send text or speak a wake-word/PTT query, verify multi-turn context retention, spoken TTS output, and <300ms TTS halt when interrupting mid-response.

### Implementation for User Story 1

- [X] T011 [P] [US1] Implement `ConversationRepository` (CRUD for `ConversationSession` and `Message`) in `src/jarvis/memory/conversation_repo.py`
- [X] T012 [P] [US1] Implement `AudioIO` using `sounddevice` for 16kHz mono PCM16 mic capture and cancellable speaker playback in `src/jarvis/voice/audio_io.py`
- [X] T013 [P] [US1] Implement `WakeWordDetector` (`openwakeword` + push-to-talk trigger) in `src/jarvis/voice/wake_word.py`
- [X] T014 [P] [US1] Implement `VADDetector` using `silero-vad` for speech segmentation and <300ms barge-in detection in `src/jarvis/voice/vad.py`
- [X] T015 [P] [US1] Implement `SpeechToText` using `faster-whisper` with Vietnamese/English auto-detection in `src/jarvis/voice/stt.py`
- [X] T016 [P] [US1] Implement `TextToSpeech` using `edge-tts` with `piper-tts` offline fallback and immediate playback cancellation in `src/jarvis/voice/tts.py`
- [X] T017 [US1] Implement `VoicePipeline` state machine (`Idle` -> `Listening` -> `Thinking` -> `Speaking`, `Speaking` -> `Interrupted` -> `Listening` on VAD) with graceful fallback when no microphone/speaker is present in `src/jarvis/voice/pipeline.py` (depends on T012–T016)
- [X] T018 [US1] Implement `Orchestrator` with J.A.R.V.I.S. persona prompt, multi-turn session history, and streaming response generation in `src/jarvis/core/orchestrator.py` (depends on T008, T011)
- [X] T019 [US1] Implement `WS /ws/assistant` WebSocket protocol (`user_message`, `audio_chunk`, `barge_in`, `state_changed`, `transcript`, `error`) in `src/jarvis/api/websocket.py` (depends on T017, T018)
- [X] T020 [P] [US1] Build toggleable J.A.R.V.I.S. Web HUD (`index.html`, `styles.css`, `app.js` with animated arc/state ring, live transcript, mic/PTT toggle, barge-in button, and UI/vision toggle controls) in `src/jarvis/api/hud/`
- [X] T021 [P] [US1] Implement toggleable Windows Desktop Overlay & System Tray widget (`pystray` + `tkinter` floating orb/status bar with quick toggle for Web HUD / Overlay / Vision) in `src/jarvis/api/overlay.py`
- [X] T022 [P] [US1] Implement interactive terminal CLI client (`python -m jarvis.cli`) connecting to `WS /ws/assistant` in `src/jarvis/cli.py`
- [X] T023 [US1] Add `POST /api/ui/toggle` endpoint in `src/jarvis/api/routes.py` and wire `web_hud_enabled` / `desktop_overlay_enabled` lifecycle in `src/jarvis/main.py` (depends on T020, T021)

**Checkpoint**: User Story 1 (MVP) is complete and independently testable via voice, Web HUD, and CLI.

---

## Phase 4: User Story 2 - Hands-Free System & Task Execution (Priority: P2)

**Goal**: Execute real local actions (system health, app launching, file management, web search) via a modular skill registry with a mandatory confirmation gate and audit log for destructive/high-risk operations.

**Independent Test**: Request CPU/RAM status (executes immediately and logs `not_required`), request file deletion (pauses for explicit confirmation; denying cancels and logs `denied`), and request a multi-step file find + summarize workflow.

### Implementation for User Story 2

- [X] T024 [P] [US2] Implement `BaseSkill`, `RiskLevel` (`safe`, `confirm`, `restricted`), `SkillResult`, `SkillContext`, and `SkillRegistry` auto-discovery in `src/jarvis/skills/base.py`
- [X] T025 [P] [US2] Implement `AuditLogRepository` (append-only `ActionAuditLog` persistence and query) in `src/jarvis/memory/audit_repo.py`
- [X] T026 [US2] Implement `ActionGuard` middleware (Pydantic schema validation, `CONFIRM`/`RESTRICTED` interception, `confirmation_required` / `confirmation_response` handling, and `ActionAuditLog` recording) in `src/jarvis/core/action_guard.py` (depends on T024, T025)
- [X] T027 [P] [US2] Implement `SystemMonitorSkill` (`system_monitor.get_status` using `psutil`, `risk_level=SAFE`) in `src/jarvis/skills/system_monitor.py`
- [X] T028 [P] [US2] Implement `AppLauncherSkill` (`app_launcher.open_app`, `app_launcher.open_url`, `risk_level=SAFE`) in `src/jarvis/skills/app_launcher.py`
- [X] T029 [P] [US2] Implement `FileManagerSkill` (`file_manager.search`, `file_manager.read_summary` as `SAFE`; `file_manager.move`, `file_manager.delete` as `CONFIRM`) in `src/jarvis/skills/file_manager.py`
- [X] T030 [P] [US2] Implement `VisionSkill` (`vision.capture_screen` via `mss`, `vision.capture_camera` via `opencv-python-headless`, respecting `vision_screen_enabled`/`vision_camera_enabled` privacy flags, `risk_level=SAFE`) in `src/jarvis/skills/vision.py`
- [X] T031 [P] [US2] Implement preset IR code profiles (`ir_presets.py` for AC/TV/fan brands) and `SmartDeviceRepository` + `SmartHomeSkill` (`smart_home.discover_devices` via `zeroconf` mDNS + SSDP + Home Assistant API, `smart_home.register_ir_device`, `smart_home.control_device` dispatching LAN or `ir_transmit` to paired Android companion, with `CONFIRM` for locks/alarms) in `src/jarvis/skills/ir_presets.py` and `src/jarvis/skills/smart_home.py`
- [X] T032 [P] [US2] Implement `WebSearchSkill` (`web_search.query` with offline error handling, `risk_level=SAFE`) in `src/jarvis/skills/web_search.py`
- [X] T033 [US2] Integrate `SkillRegistry` and `ActionGuard` tool-calling loop (including multimodal image attachments and multi-step tool chaining) into `src/jarvis/core/orchestrator.py` (depends on T018, T026)
- [X] T034 [US2] Add `confirmation_required` / `confirmation_response`, `register_companion`, `ir_transmit` / `ir_result`, and `vision_frame` WebSocket events in `src/jarvis/api/websocket.py` and `GET /api/skills`, `GET /api/audit-logs`, `GET /api/devices`, `POST /api/devices/scan`, `POST /api/devices/{id}/action` endpoints in `src/jarvis/api/routes.py`
- [X] T035 [US2] Add interactive confirmation prompt modal/banner to Web HUD (`src/jarvis/api/hud/app.js`), Desktop Overlay (`src/jarvis/api/overlay.py`), and CLI (`src/jarvis/cli.py`)
- [X] T036 [P] [US2] Scaffold Android Mobile Companion app (`mobile/android-companion/`) targeted for Redmi Note 13 Pro 5G (HyperOS) with `ConsumerIrManager` IR transmission (`ir_transmit` -> `ir_result`), LAN WebSocket voice/text relay, camera frame capture, and `ActionGuard` push confirmations
- [X] T037 [P] [US2] Implement in-app Android OTA updater (`OtaUpdater.kt` checking `ota-manifest.json` from GitHub Releases or `GET /api/mobile/ota/latest`, verifying APK `sha256`, and launching `FileProvider` + `REQUEST_INSTALL_PACKAGES` installer) and IR preset hot-sync (`GET /api/mobile/ir-presets`) in `mobile/android-companion/`

**Checkpoint**: User Stories 1 and 2 work together; safe actions run hands-free and destructive actions are 100% confirmation-gated and audited.

---

## Phase 5: User Story 3 - Persistent Personal Memory & Context (Priority: P3)

**Goal**: Remember user preferences, identity/persona settings, project context, and past session summaries across restarts, with full user inspection and deletion controls.

**Independent Test**: Set a user preference and project fact, restart the daemon, start a new session, verify recall in conversation, and inspect/delete a memory via `/api/memories` or chat.

### Implementation for User Story 3

- [X] T038 [P] [US3] Implement `ProfileRepository` (CRUD for `UserProfile` with `id="default"`) in `src/jarvis/memory/profile_repo.py`
- [X] T039 [P] [US3] Implement `VectorMemoryStore` using embedded `ChromaDB` + SQLite `memory_entries` sync for hybrid semantic/keyword recall and deletion in `src/jarvis/memory/vector_store.py`
- [X] T040 [P] [US3] Implement `MemorySkill` (`memory.remember`, `memory.recall`, `memory.forget` with `risk_level=SAFE` for remember/recall and `CONFIRM` for bulk/permanent forget) in `src/jarvis/skills/memory_skill.py`
- [X] T041 [US3] Update `Orchestrator` to inject `UserProfile` (preferred title, language, persona) and top-K relevant `MemoryEntry` items into context, and generate end-of-session summaries in `src/jarvis/core/orchestrator.py` (depends on T038, T039)
- [X] T042 [US3] Add `GET /api/profile`, `PUT /api/profile`, `GET /api/memories`, and `DELETE /api/memories/{id}` REST endpoints in `src/jarvis/api/routes.py`

**Checkpoint**: Preferences, facts, and session summaries persist across restarts and can be inspected or deleted by the user.

---

## Phase 6: User Story 4 - Proactive Briefings, Monitoring & Extensible Skills (Priority: P4)

**Goal**: Deliver scheduled daily briefings, reminders, and threshold-based system alerts proactively, and support external user plugins in a configurable `skills/` directory without core changes.

**Independent Test**: Schedule a reminder 1 minute ahead and verify proactive delivery; trigger a low-threshold system alert rule and verify cooldown behavior; drop a custom `BaseSkill` file into `skills/` and verify discovery via `/api/skills` and chat.

### Implementation for User Story 4

- [X] T043 [P] [US4] Implement `ScheduleRepository` (CRUD for `ScheduledTask` and `AlertRule`) in `src/jarvis/memory/schedule_repo.py`
- [X] T044 [P] [US4] Implement `ProactiveScheduler` using `APScheduler` with SQLite persistence and quiet-hours check (`UserProfile.quiet_hours_start` / `quiet_hours_end`) in `src/jarvis/proactive/scheduler.py`
- [X] T045 [P] [US4] Implement `SystemWatcher` background task polling `psutil` metrics against `AlertRule` (`duration_seconds` persistence and `cooldown_seconds` suppression) in `src/jarvis/proactive/monitor.py`
- [X] T046 [P] [US4] Implement `RemindersSkill` (`reminders.create`, `reminders.list`, `reminders.cancel`) in `src/jarvis/skills/reminders.py`
- [X] T047 [US4] Wire `ProactiveScheduler` and `SystemWatcher` notifications to `WS /ws/assistant` (`proactive_alert` event) and `VoicePipeline` spoken delivery in `src/jarvis/main.py` and `src/jarvis/api/websocket.py`
- [X] T048 [US4] Add `GET /api/schedules`, `POST /api/schedules`, and `DELETE /api/schedules/{id}` REST endpoints in `src/jarvis/api/routes.py`
- [X] T049 [US4] Support external plugin directory loading (`JARVIS_PLUGINS_DIR`) in `SkillRegistry` (`src/jarvis/skills/base.py`) and add a sample custom plugin template in `plugins/example_hello.py`

**Checkpoint**: All 4 user stories are complete, proactive alerts/briefings work, and external skill plugins load without modifying core code.

---

## Phase 7: Polish, GitHub Deployment & Cross-Cutting Concerns

**Purpose**: Validation tests, GitHub Actions CI/CD, Mobile OTA endpoints, and documentation

- [X] T050 [P] Add `GET /api/mobile/ota/latest` (GitHub Releases manifest proxy/cache) and `GET /api/mobile/ir-presets` endpoints in `src/jarvis/api/routes.py`
- [X] T051 [P] Create GitHub Actions CI workflow (`.github/workflows/ci.yml` running `ruff check` and `pytest`)
- [X] T052 [P] Create GitHub Actions Release & Mobile OTA workflow (`.github/workflows/release.yml` building signed Android APK on `v*.*.*` tags, computing `sha256`, generating `ota-manifest.json`, and publishing to GitHub Releases)
- [X] T053 [P] Add unit tests for `ActionGuard` confirmation gate, `SkillRegistry` discovery, `VisionSkill` privacy flags, and `MemoryStore` persistence in `tests/unit/test_core_and_memory.py`
- [X] T054 [P] Add API & WebSocket contract tests (`/api/health`, `/api/skills`, `/api/memories`, `/api/devices`, `/api/ui/toggle`, `/api/mobile/ota/latest`, `/api/audit-logs`, `/ws/assistant`) in `tests/contract/test_api_contracts.py`
- [X] T055 [P] Add integration tests for multi-step skill execution, smart-device discovery & Android IR dispatch mock, confirmation denial, and offline Ollama fallback in `tests/integration/test_assistant_flows.py`
- [X] T056 Run `quickstart.md` end-to-end validation scenarios and verify all `pytest` suites pass

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Phase 1 — **BLOCKS** all user stories.
- **User Story 1 (Phase 3 - P1)**: Depends on Phase 2 — delivers the conversational MVP.
- **User Story 2 (Phase 4 - P2)**: Depends on Phase 2 (and integrates with US1 `Orchestrator` / `websocket.py` / `cli.py` / `hud/`).
- **User Story 3 (Phase 5 - P3)**: Depends on Phase 2 (and enriches US1 `Orchestrator` + US2 `SkillRegistry`).
- **User Story 4 (Phase 6 - P4)**: Depends on Phase 2 (and uses US1 `VoicePipeline`/`websocket.py` + US2 `SkillRegistry` + US3 `UserProfile`).
- **Polish (Phase 7)**: Depends on all desired user stories being complete.

### Parallel Opportunities

- **Phase 1**: `T003`, `T004` can run in parallel after `T001`–`T002`.
- **Phase 2**: `T007`, `T008` can run in parallel with `T006`.
- **Phase 3 (US1)**: `T011`–`T016`, `T020`, `T021` are all independent files and can run in parallel before `T017`–`T019`.
- **Phase 4 (US2)**: `T022`, `T023`, `T025`–`T028` can all run in parallel before `T024`, `T029`–`T031`.
- **Phase 5 (US3)**: `T032`, `T033`, `T034` can run in parallel before `T035`–`T036`.
- **Phase 6 (US4)**: `T037`–`T040` can run in parallel before `T041`–`T043`.
- **Phase 7**: `T044`–`T046` can run in parallel before `T047`.

---

## Parallel Example: User Story 1

```bash
# Voice & storage components in parallel:
Task: "T011 [P] [US1] Implement ConversationRepository in src/jarvis/memory/conversation_repo.py"
Task: "T012 [P] [US1] Implement AudioIO in src/jarvis/voice/audio_io.py"
Task: "T013 [P] [US1] Implement WakeWordDetector in src/jarvis/voice/wake_word.py"
Task: "T014 [P] [US1] Implement VADDetector in src/jarvis/voice/vad.py"
Task: "T015 [P] [US1] Implement SpeechToText in src/jarvis/voice/stt.py"
Task: "T016 [P] [US1] Implement TextToSpeech in src/jarvis/voice/tts.py"
Task: "T020 [P] [US1] Build J.A.R.V.I.S. Web HUD in src/jarvis/api/hud/"
Task: "T021 [P] [US1] Implement interactive terminal CLI client in src/jarvis/cli.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)
1. Complete **Phase 1: Setup** (`T001`–`T004`).
2. Complete **Phase 2: Foundational** (`T005`–`T010`).
3. Complete **Phase 3: User Story 1** (`T011`–`T021`).
4. **STOP and VALIDATE**: Test voice/text conversation, barge-in (<300ms), and HUD/CLI independently.

### Incremental Delivery
1. Setup + Foundational → Core daemon & DB ready.
2. Add **US1** → Conversational J.A.R.V.I.S. MVP.
3. Add **US2** → Hands-free OS/task automation with confirmation gate & audit log.
4. Add **US3** → Persistent personal memory & preferences across restarts.
5. Add **US4** → Proactive briefings, system alerts, and external plugin directory.
6. Complete **Phase 7** → Full test suite and `quickstart.md` validation.
