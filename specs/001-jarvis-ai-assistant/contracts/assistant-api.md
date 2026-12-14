# Contract: Assistant HTTP & WebSocket API

**Feature**: `001-jarvis-ai-assistant` | **Base URL**: `http://127.0.0.1:8765`

## 1. Real-Time Conversation WebSocket (`WS /ws/assistant`)

### Client -> Server Events
- `user_message`: `{ "type": "user_message", "session_id": "uuid", "text": "string", "mode": "text|voice" }`
- `audio_chunk`: Binary PCM16 (16kHz mono) frames when streaming mic audio from HUD
- `barge_in`: `{ "type": "barge_in" }` — immediately halts active TTS playback
- `confirmation_response`: `{ "type": "confirmation_response", "action_id": "uuid", "approved": true|false }`
- `register_companion`: `{ "type": "register_companion", "client_id": "string", "device_model": "Redmi Note 13 Pro 5G", "capabilities": ["ir_blaster", "camera", "audio"] }`
- `ir_result`: `{ "type": "ir_result", "command_id": "uuid", "success": true|false, "error"?: "string" }`
- `vision_frame`: `{ "type": "vision_frame", "source": "mobile_camera", "image_base64": "string" }`

### Server -> Client Events
- `state_changed`: `{ "type": "state_changed", "state": "idle|listening|thinking|speaking" }`
- `transcript`: `{ "type": "transcript", "role": "user|assistant", "text": "string", "is_final": true|false }`
- `confirmation_required`: `{ "type": "confirmation_required", "action_id": "uuid", "skill_name": "string", "summary": "string", "risk_level": "confirm|restricted" }`
- `ir_transmit`: `{ "type": "ir_transmit", "command_id": "uuid", "frequency_hz": 38000, "pattern": [9000, 4500, ...] }`
- `proactive_alert`: `{ "type": "proactive_alert", "category": "briefing|reminder|system_alert", "title": "string", "message": "string" }`
- `error`: `{ "type": "error", "code": "string", "message": "string" }`

## 2. REST Management Endpoints

- `GET /api/health` -> `{ "status": "ok", "voice_available": bool, "llm_mode": "cloud|offline" }`
- `GET /api/profile` / `PUT /api/profile` -> Read or update `UserProfile`
- `GET /api/memories?q=...` / `DELETE /api/memories/{id}` -> Inspect or forget `MemoryEntry` records
- `GET /api/skills` -> List registered `SkillDefinition` items with `risk_level` and `enabled` status
- `GET /api/audit-logs?limit=50` -> List recent `ActionAuditLog` entries
- `GET /api/schedules` / `POST /api/schedules` / `DELETE /api/schedules/{id}` -> Manage `ScheduledTask` items
- `GET /api/devices` / `POST /api/devices/scan` / `POST /api/devices/{id}/action` -> List, auto-discover, and control `SmartDevice` items
- `POST /api/ui/toggle` -> `{ "web_hud_enabled"?: bool, "desktop_overlay_enabled"?: bool }` -> Toggle active UI modes at runtime
- `GET /api/mobile/ota/latest` -> `{ "version_name": "1.0.0", "version_code": 1, "apk_url": "string", "sha256": "string", "release_notes": "string" }` -> Serve/proxy latest Android APK OTA manifest
- `GET /api/mobile/ir-presets` -> Return latest `ir_presets.json` for hot-syncing IR codes to Mobile Companion without APK reinstall
