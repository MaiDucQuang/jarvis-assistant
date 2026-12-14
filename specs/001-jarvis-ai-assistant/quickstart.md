# Quickstart Validation Guide: J.A.R.V.I.S. Assistant

**Feature**: `001-jarvis-ai-assistant` | **Date**: 2026-12-11

## Prerequisites

- Windows 10/11 (or Linux/macOS) with Python 3.11+
- Working microphone and speakers (optional for text-only/CLI fallback mode)
- At least one LLM provider configured (Gemini/OpenAI API key in `.env`, or local Ollama running for offline mode)

## Setup & Launch

1. Create and activate virtual environment, then install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   ```
2. Configure environment variables (copy `.env.example` to `.env` and set `LLM_API_KEY` or `OLLAMA_MODEL`).
3. Start the J.A.R.V.I.S. core daemon + HUD server:
   ```powershell
   python -m jarvis.main
   ```
4. Open the HUD in a browser (`http://127.0.0.1:8765`) or launch the CLI client (`python -m jarvis.cli`).

## End-to-End Validation Scenarios

### Scenario 1: Voice/Text Conversation & Barge-In (US1)
1. Send a text message or speak `"Hey Jarvis, what can you do?"`.
2. **Expected**: Assistant replies within ~2s with text in the HUD/CLI and spoken audio.
3. Ask for a long explanation, then speak mid-sentence.
4. **Expected**: Audio playback stops within 300ms and the assistant processes the new utterance.

### Scenario 2: Vision, Smart Device Auto-Discovery & Confirmation Gate (US2)
1. Ask `"Check my CPU and RAM usage"` -> executes immediately and logs `not_required`.
2. Ask `"Look at my screen and summarize what is open"` -> captures screen via `mss` and returns visual analysis.
3. Ask `"Scan for smart devices on my network"` -> discovers LAN devices via mDNS/SSDP/Home Assistant and lists them in `/api/devices`.
4. Pair Redmi Note 13 Pro 5G Android Companion over LAN, register an IR appliance (e.g., Daikin AC / Samsung TV) via preset profile, and ask `"Turn on the TV"` -> dispatches `ir_transmit` to the phone's `ConsumerIrManager`.
5. Ask `"Delete the temporary test file in my workspace"` -> pauses for explicit confirmation before executing; denying cancels and logs `confirmation_status=denied`.

### Scenario 3: Persistent Memory Across Restarts (US3)
1. Tell the assistant: `"Remember that my preferred title is Boss and I am working on Project Jarvis"`.
2. Restart the daemon (`Ctrl+C`, then `python -m jarvis.main`).
3. Ask `"How should you address me and what project am I working on?"`.
4. **Expected**: Assistant addresses the user as `Boss` and recalls `Project Jarvis`.

### Scenario 4: Proactive Briefing & Extensible Skill (US4)
1. Schedule a reminder 1 minute ahead via CLI/API or chat (`"Remind me to stretch in 1 minute"`).
2. **Expected**: At the scheduled time, assistant emits a proactive notification/spoken reminder.
3. Drop a sample skill module into `skills/` and restart/reload.
4. **Expected**: New skill appears in `/api/skills` and can be invoked without modifying core files.

## Automated Test Suite

```powershell
pytest tests/unit tests/contract tests/integration
```

## GitHub Release & Mobile OTA Validation

1. Push to `main` and verify `.github/workflows/ci.yml` passes `ruff` and `pytest`.
2. Tag a release (`git tag v0.1.0; git push origin v0.1.0`) and verify `.github/workflows/release.yml` publishes `jarvis-companion-v0.1.0.apk` and `ota-manifest.json` to GitHub Releases.
3. On Redmi Note 13 Pro 5G, trigger "Check for Update" in the Mobile Companion app and verify it detects the new `version_code`, verifies `sha256`, and prompts the Android package installer.
