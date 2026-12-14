# Data Model: J.A.R.V.I.S.-Inspired Personal AI Assistant

**Feature**: `001-jarvis-ai-assistant` | **Date**: 2026-12-11

## Entities

### 1. UserProfile
Stores personal identity, persona preferences, UI/privacy toggles, and interaction defaults.
- `id` (string, PK): `"default"` for single-user v1
- `display_name` (string): User's name
- `preferred_title` (string): e.g., `"Sir"`, `"Boss"`, `"Quang"`
- `language` (string): Primary language (`"vi"`, `"en"`, `"auto"`)
- `voice_id` (string): Selected TTS voice identifier
- `web_hud_enabled` (boolean, default `true`): Toggle browser Web HUD
- `desktop_overlay_enabled` (boolean, default `true`): Toggle floating desktop overlay & system tray
- `mobile_companion_enabled` (boolean, default `true`): Allow pairing with Android Mobile Companion (Redmi Note 13 Pro 5G)
- `vision_screen_enabled` (boolean, default `true`): Allow on-demand screen capture
- `vision_camera_enabled` (boolean, default `false`): Allow on-demand webcam capture
- `quiet_hours_start` (string, nullable): `"HH:MM"`
- `quiet_hours_end` (string, nullable): `"HH:MM"`
- `updated_at` (datetime)

### 2. ConversationSession & Message
Tracks multi-turn dialogue threads.
- **ConversationSession**:
  - `id` (UUID, PK)
  - `title` (string)
  - `started_at` (datetime)
  - `ended_at` (datetime, nullable)
  - `summary` (text, nullable): Generated end-of-session summary for recall
- **Message**:
  - `id` (UUID, PK)
  - `session_id` (UUID, FK -> ConversationSession.id)
  - `role` (enum: `user`, `assistant`, `system`, `tool`)
  - `content` (text)
  - `input_mode` (enum: `voice`, `text`, `proactive`)
  - `created_at` (datetime)

### 3. MemoryEntry
Persists long-term facts, preferences, and project context across sessions.
- `id` (UUID, PK)
- `category` (enum: `preference`, `fact`, `project`, `episode`)
- `content` (text): Human-readable memory statement
- `source_session_id` (UUID, nullable, FK -> ConversationSession.id)
- `embedding` (float[], stored in vector index)
- `confidence` (float, 0.0–1.0)
- `created_at` (datetime)
- `last_accessed_at` (datetime)

### 4. SkillDefinition (Runtime Registry)
Metadata for each registered capability module.
- `name` (string, unique): e.g., `"system_monitor.get_status"`
- `description` (text): Used by orchestrator for intent/tool selection
- `parameters_schema` (JSON Schema)
- `risk_level` (enum: `safe`, `confirm`, `restricted`)
- `enabled` (boolean)
- `source` (enum: `builtin`, `plugin`)

### 5. ActionAuditLog
Immutable local log of every tool/skill execution and confirmation decision.
- `id` (UUID, PK)
- `session_id` (UUID, nullable, FK -> ConversationSession.id)
- `skill_name` (string)
- `arguments_json` (text)
- `risk_level` (enum: `safe`, `confirm`, `restricted`)
- `confirmation_status` (enum: `not_required`, `approved`, `denied`, `timed_out`)
- `execution_status` (enum: `success`, `failed`, `blocked`)
- `result_summary` (text)
- `duration_ms` (integer)
- `created_at` (datetime)

### 6. ScheduledTask & AlertRule
Drives proactive briefings, reminders, and system threshold alerts.
- **ScheduledTask**:
  - `id` (UUID, PK)
  - `name` (string)
  - `trigger_type` (enum: `cron`, `once`, `interval`)
  - `trigger_expr` (string): Cron expression, ISO timestamp, or interval seconds
  - `payload_json` (text): Briefing type or reminder message
  - `enabled` (boolean)
  - `last_run_at` (datetime, nullable)
- **AlertRule**:
  - `id` (UUID, PK)
  - `metric` (enum: `cpu_percent`, `memory_percent`, `disk_free_percent`, `battery_percent`)
  - `operator` (enum: `gt`, `lt`)
  - `threshold` (float)
  - `duration_seconds` (integer): Must persist for this duration before alerting
  - `cooldown_seconds` (integer): Minimum time between repeated alerts
  - `enabled` (boolean)
  - `last_triggered_at` (datetime, nullable)

### 7. SmartDevice
Represents an auto-discovered LAN device or an IR appliance paired via Mobile Companion / IR Blaster.
- `id` (string, PK): Stable device identifier (MAC/UUID/entity_id/IR profile ID)
- `name` (string): Friendly name (e.g., `"Living Room AC"`)
- `device_type` (enum: `light`, `switch`, `climate`, `tv`, `fan`, `media`, `lock`, `sensor`, `other`)
- `protocol` (enum: `mdns`, `ssdp`, `home_assistant`, `android_ir`)
- `address` (string): LAN IP/host, HA entity ID, or paired mobile `client_id`
- `ir_profile_json` (text, nullable): For `android_ir`: `{ "brand": str, "model": str, "frequency_hz": int, "commands": { "power": int[], ... } }`
- `capabilities_json` (text): Supported actions (`turn_on`, `turn_off`, `set_temp`, etc.)
- `risk_level` (enum: `safe`, `confirm`): e.g., `lock` defaults to `confirm`
- `last_seen_at` (datetime)

## State Transitions

### Confirmation Gate Flow
`PendingAction` -> (`risk_level == safe`) -> `Executing` -> `Logged(success|failed)`
`PendingAction` -> (`risk_level == confirm`) -> `AwaitingUserConfirmation` -> (`approved`) -> `Executing` -> `Logged(success|failed)`
`PendingAction` -> (`risk_level == confirm`) -> `AwaitingUserConfirmation` -> (`denied` or `timeout`) -> `Blocked` -> `Logged(blocked)`

### Voice Pipeline States
`Idle (WakeWord/PTT)` -> `Listening` -> `Thinking` -> `Speaking`
`Speaking` -> (`silero-vad` speech detected) -> `Interrupted` -> `Listening`
