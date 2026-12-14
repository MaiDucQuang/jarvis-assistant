# Feature Specification: J.A.R.V.I.S.-Inspired Personal AI Assistant

**Feature Branch**: `001-jarvis-ai-assistant`

**Created**: 2026-12-11

**Status**: Draft

**Input**: User description: "xây dựng trợ lý như javis của ironman"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Natural Voice & Text Conversation (Priority: P1)

As a user, I want to talk to my assistant naturally by voice (via wake word or push-to-talk) or text, and receive fast, spoken and written responses in a calm, witty, and helpful persona, so that interacting with my computer feels like conversing with J.A.R.V.I.S.

**Why this priority**: Real-time, natural two-way voice and text dialogue is the core identity of a J.A.R.V.I.S.-style assistant and delivers immediate standalone value as a conversational companion.

**Independent Test**: Can be fully tested by activating the assistant via wake word, push-to-talk, or text input, asking a multi-turn question, interrupting mid-response, and verifying accurate transcription, contextual reply, and spoken audio output.

**Acceptance Scenarios**:

1. **Given** the assistant is in standby mode, **When** the user speaks the wake word or triggers push-to-talk and asks a question, **Then** the assistant transcribes the speech, generates a contextually relevant answer, and speaks it back naturally while displaying the transcript.
2. **Given** the assistant is currently speaking a long response, **When** the user speaks a new command or interrupts, **Then** the assistant immediately stops speaking and processes the new input.
3. **Given** an active conversation, **When** the user asks follow-up questions referencing earlier turns, **Then** the assistant maintains conversational context without requiring the user to repeat details.

---

### User Story 2 - Hands-Free System, Vision & Smart Device Execution (Priority: P2)

As a user, I want the assistant to see my screen or camera when asked, execute real actions on my computer, and auto-discover and control smart devices on my local network—while asking for confirmation before any destructive or high-risk action.

**Why this priority**: Unlike a passive chatbot, J.A.R.V.I.S. can perceive visual context, actively operate the user's workstation, and manage nearby smart devices on their behalf.

**Independent Test**: Can be fully tested by asking the assistant to inspect the current screen, check system resource status, scan the local network for smart devices, toggle a discovered device, and request a file deletion, verifying that safe actions execute immediately and risky actions require explicit confirmation.

**Acceptance Scenarios**:

1. **Given** the user asks "Check CPU and memory usage" or "Open my browser", **When** the assistant interprets the intent, **Then** it executes the corresponding local action and reports the live result clearly.
2. **Given** the user asks "What error is on my screen?" or "Look at this through my camera", **When** the assistant captures the screen or webcam frame (with vision enabled), **Then** it analyzes the image and explains or acts on the visual context.
3. **Given** smart device discovery or an Android IR companion (Redmi Note 13 Pro 5G) is enabled on the local network, **When** the user asks "Scan for smart devices" or "Turn on the living room AC/TV", **Then** the assistant discovers LAN devices automatically or dispatches the IR command through the paired phone's IR blaster (requesting confirmation for high-risk devices like locks/alarms).
4. **Given** the user requests a potentially destructive action (e.g., deleting files or modifying system settings), **When** the assistant prepares the action, **Then** it pauses, explains the impact, and executes only after explicit user confirmation.
5. **Given** a multi-step request (e.g., "Find my latest project report and summarize it"), **When** the assistant plans the steps, **Then** it chains the required actions and presents the final result without manual intervention between steps.

---

### User Story 3 - Persistent Personal Memory & Context (Priority: P3)

As a user, I want the assistant to remember my preferences, ongoing projects, important facts, and past interactions across sessions, so that it becomes more personalized and efficient over time.

**Why this priority**: Long-term memory transforms a stateless tool into a true personal assistant that knows the user's habits, preferences, and work context.

**Independent Test**: Can be fully tested by telling the assistant a preference or project detail, ending the session, starting a new session, and verifying the assistant recalls and applies that information accurately.

**Acceptance Scenarios**:

1. **Given** the user states a preference (e.g., "Always address me as Boss" or "I prefer concise morning summaries"), **When** a new session starts later, **Then** the assistant applies that preference automatically.
2. **Given** the user asks "What was I working on yesterday?", **When** the assistant queries its memory, **Then** it retrieves relevant recent session summaries and active tasks.
3. **Given** the user wants to inspect or remove stored memories, **When** the user asks to view or forget a specific memory, **Then** the assistant displays or permanently deletes the requested item.

---

### User Story 4 - Proactive Briefings, Monitoring & Extensible Skills (Priority: P4)

As a user, I want the assistant to proactively provide daily briefings, reminders, and system/environment alerts, and to support adding new capabilities (such as calendar, email, web search, or smart-home control) without rewriting the core assistant.

**Why this priority**: Proactivity and extensibility allow the assistant to anticipate needs (like J.A.R.V.I.S. alerting Tony Stark) and grow into new domains over time.

**Independent Test**: Can be fully tested by scheduling a reminder or enabling a briefing skill, triggering the scheduled time or threshold alert, and verifying the assistant initiates a non-intrusive notification or spoken briefing.

**Acceptance Scenarios**:

1. **Given** a scheduled daily briefing or reminder is configured, **When** the trigger time arrives, **Then** the assistant delivers a concise summary (time, weather, upcoming tasks/events, system status).
2. **Given** a monitored system metric (e.g., low disk space or high temperature/CPU load) crosses a threshold, **When** the condition persists, **Then** the assistant proactively alerts the user with recommended actions.
3. **Given** a new capability module is registered, **When** the user issues a matching request, **Then** the assistant discovers and invokes the new capability seamlessly.

---

### Edge Cases

- What happens when the user's microphone is unavailable, muted, or ambient noise prevents clear transcription? The assistant notifies the user gracefully and falls back to text input without crashing.
- What happens when internet connectivity is lost? Local commands, offline status checks, and cached memories continue to work, while cloud-dependent requests inform the user clearly.
- What happens when a tool or external integration fails or times out? The assistant reports the failure in plain language, avoids partial silent corruption, and suggests an alternative.
- What happens when the user issues an ambiguous or unsafe command? The assistant asks a brief clarifying question or refuses unsafe operations outside authorized boundaries.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST support both voice interaction (wake-word or push-to-talk input with spoken audio output) and text-based interaction through a unified conversation interface, offering both a full browser HUD and a compact always-on-top desktop overlay/tray widget that users can independently toggle on or off.
- **FR-002**: System MUST support real-time speech interruption (barge-in) so the user can stop an ongoing spoken response and issue a new request immediately.
- **FR-003**: System MUST maintain multi-turn conversational context within a session and persist key user preferences, facts, and session summaries across sessions.
- **FR-004**: System MUST allow users to inspect, edit, and delete stored personal memories for privacy and transparency.
- **FR-005**: System MUST support planning and executing multi-step actions via modular tools/skills (e.g., system monitoring, application launching, file operations, web search, reminders).
- **FR-006**: System MUST enforce a confirmation gate before executing destructive, irreversible, or high-risk actions (e.g., deleting files, sending external messages, running privileged system changes).
- **FR-007**: System MUST provide a proactive scheduler and background monitor capable of delivering scheduled briefings, reminders, and threshold-based alerts.
- **FR-008**: System MUST log all executed actions, tool calls, and confirmation decisions in an auditable local history.
- **FR-009**: System MUST support an extensible plugin/skill architecture so new integrations (e.g., calendar, email, smart home) can be added without modifying core assistant logic.
- **FR-010**: System MUST degrade gracefully when offline, when audio/camera hardware is unavailable, or when an external integration fails.
- **FR-011**: System MUST support on-demand visual perception (screen capture and optional webcam frame capture) so the assistant can analyze visual context when asked, with explicit privacy controls to disable camera/screen capture.
- **FR-012**: System MUST support automatic local network discovery of smart devices (e.g., via mDNS/SSDP and Home Assistant integration) and allow users to list, approve, and control discovered devices.
- **FR-013**: System MUST support an optional Android Mobile Companion client (targeted for Redmi Note 13 Pro 5G) connected over LAN WebSocket to relay voice/text commands, receive proactive alerts/confirmations, capture mobile camera frames for vision, and transmit infrared (IR) commands via the phone's built-in IR blaster using preset brand/model IR profiles.
- **FR-014**: The Android Mobile Companion MUST support Over-The-Air (OTA) updates via GitHub Releases (or the local PC daemon proxy) with version checking, SHA-256 integrity verification, and in-app update installation, as well as hot-syncing IR preset profiles without requiring a full APK reinstall.

### Key Entities

- **UserProfile**: Represents user identity, preferred form of address, voice/persona settings, and global preferences.
- **ConversationSession**: Represents an interaction thread containing ordered messages, active context, and timestamps.
- **MemoryEntry**: Represents a persisted fact, preference, or summarized episode with category, relevance, and creation/update metadata.
- **Skill / Tool**: Represents an executable capability with a name, description, input schema, risk level (safe vs. requires-confirmation), and execution handler.
- **ActionAuditLog**: Represents a record of each invoked skill, parameters, confirmation status, outcome, and timestamp.
- **ScheduledTask / AlertRule**: Represents a time-based or condition-based trigger for proactive briefings, reminders, or system alerts.
- **SmartDevice**: Represents an auto-discovered LAN device or an IR-controlled appliance (mapped to a brand/model IR profile and paired mobile IR blaster).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users receive the start of a spoken or text response within 2 seconds of finishing a standard voice or text query under normal network conditions.
- **SC-002**: Voice interruption (barge-in) halts ongoing audio playback within 300 milliseconds of user speech detection.
- **SC-003**: 95% of supported single-step local commands (system status, app launch, file lookup) execute accurately on the first attempt.
- **SC-004**: 100% of high-risk/destructive actions are intercepted for explicit user confirmation before execution.
- **SC-005**: Users can recall stored preferences and previous-session context across restarts with 100% persistence reliability.
- **SC-006**: A new capability module can be registered and invoked by the assistant without modifying core conversation or memory logic.

## Assumptions

- Target environment for v1 is a personal desktop workstation (Windows primary, with cross-platform design where practical).
- Users have internet access for cloud-hosted reasoning/search capabilities, with graceful fallback for local commands when offline.
- Single-user personal deployment is assumed for v1 (no multi-tenant enterprise authentication required).
- English and Vietnamese language support are desired for both text and voice interaction.
- Mobile companion target is Android (Redmi Note 13 Pro 5G, HyperOS) with a transmit-only IR blaster (`ConsumerIrManager`); IR appliances are configured via preset brand/model code profiles rather than phone-side IR signal learning.
