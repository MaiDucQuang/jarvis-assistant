"""Daemon entrypoint wiring FastAPI, SQLite, Skills, Voice, Proactive Services, and UI."""

import webbrowser
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from jarvis.api.overlay import DesktopOverlayManager
from jarvis.api.routes import api_router
from jarvis.api.websocket import ConnectionManager, ws_router
from jarvis.config import Settings, get_settings
from jarvis.core.action_guard import ActionGuard
from jarvis.core.llm_client import LLMClient
from jarvis.core.orchestrator import Orchestrator
from jarvis.memory.audit_repo import AuditLogRepository
from jarvis.memory.conversation_repo import ConversationRepository
from jarvis.memory.database import Database
from jarvis.memory.profile_repo import ProfileRepository
from jarvis.memory.schedule_repo import ScheduleRepository
from jarvis.memory.vector_store import VectorMemoryStore
from jarvis.proactive.monitor import SystemWatcher
from jarvis.proactive.scheduler import ProactiveScheduler
from jarvis.skills.base import SkillRegistry
from jarvis.skills.smart_home import SmartDeviceRepository
from jarvis.voice.pipeline import VoicePipeline, VoiceState

HUD_DIR = Path(__file__).parent / "api" / "hud"


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(cfg.db_path)
        await db.connect()

        ws_manager = ConnectionManager()
        profile_repo = ProfileRepository(db)
        conv_repo = ConversationRepository(db)
        audit_repo = AuditLogRepository(db)
        schedule_repo = ScheduleRepository(db)
        device_repo = SmartDeviceRepository(db)
        memory_store = VectorMemoryStore(db, vector_dir=cfg.vector_dir)

        registry = SkillRegistry()
        registry.load_package_skills("jarvis.skills")
        registry.load_external_plugins(cfg.plugins_dir)

        action_guard = ActionGuard(registry=registry, audit_repo=audit_repo)
        llm_client = LLMClient(cfg)

        async def on_voice_state(state: VoiceState) -> None:
            await ws_manager.broadcast({"type": "state_changed", "state": state.value})

        voice_pipeline = VoicePipeline(on_state_change=on_voice_state)

        async def on_proactive_alert(category: str, title: str, message: str) -> None:
            await ws_manager.broadcast(
                {
                    "type": "proactive_alert",
                    "category": category,
                    "title": title,
                    "message": message,
                }
            )

        scheduler = ProactiveScheduler(schedule_repo, profile_repo, on_proactive_alert)
        watcher = SystemWatcher(schedule_repo, on_proactive_alert)

        extra_ctx = {
            "memory_store": memory_store,
            "schedule_repo": schedule_repo,
            "scheduler": scheduler,
            "device_repo": device_repo,
            "ha_url": cfg.ha_url,
            "ha_token": cfg.ha_token,
        }
        orchestrator = Orchestrator(
            llm=llm_client,
            action_guard=action_guard,
            conversations=conv_repo,
            profiles=profile_repo,
            memories=memory_store,
            extra_context=extra_ctx,
        )

        overlay = DesktopOverlayManager(
            on_open_hud=lambda: webbrowser.open(f"http://{cfg.host}:{cfg.port}")
        )

        app.state.settings = cfg
        app.state.db = db
        app.state.ws_manager = ws_manager
        app.state.profile_repo = profile_repo
        app.state.conv_repo = conv_repo
        app.state.audit_repo = audit_repo
        app.state.schedule_repo = schedule_repo
        app.state.device_repo = device_repo
        app.state.memory_store = memory_store
        app.state.skill_registry = registry
        app.state.action_guard = action_guard
        app.state.llm_client = llm_client
        app.state.voice_pipeline = voice_pipeline
        app.state.orchestrator = orchestrator
        app.state.scheduler = scheduler
        app.state.watcher = watcher
        app.state.overlay = overlay

        await scheduler.start()
        watcher.start()
        profile = await profile_repo.get()
        if profile.desktop_overlay_enabled and cfg.desktop_overlay_enabled:
            overlay.start(enabled=True)

        try:
            yield
        finally:
            overlay.stop()
            watcher.stop()
            scheduler.stop()
            await db.close()

    app = FastAPI(title="J.A.R.V.I.S. Assistant", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router)
    app.include_router(ws_router)

    if HUD_DIR.exists():
        app.mount("/hud", StaticFiles(directory=str(HUD_DIR)), name="hud")

        @app.get("/")
        async def serve_hud() -> FileResponse:
            return FileResponse(HUD_DIR / "index.html")

    return app


def run() -> None:
    cfg = get_settings()
    uvicorn.run(create_app(cfg), host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    run()
