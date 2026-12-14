"""Integration tests for smart-home IR dispatch, memory recall, and offline mode."""

from pathlib import Path

import pytest

from jarvis.config import Settings
from jarvis.core.action_guard import ActionGuard
from jarvis.core.llm_client import LLMClient
from jarvis.core.orchestrator import Orchestrator
from jarvis.memory.audit_repo import AuditLogRepository
from jarvis.memory.conversation_repo import ConversationRepository
from jarvis.memory.database import Database
from jarvis.memory.profile_repo import ProfileRepository
from jarvis.memory.vector_store import VectorMemoryStore
from jarvis.skills.base import SkillContext, SkillRegistry
from jarvis.skills.smart_home import SmartDeviceRepository


@pytest.mark.asyncio
async def test_android_ir_register_and_dispatch(tmp_path: Path) -> None:
    db = Database(tmp_path / "int.db")
    await db.connect()
    try:
        registry = SkillRegistry()
        registry.load_package_skills("jarvis.skills")
        guard = ActionGuard(registry, AuditLogRepository(db))
        device_repo = SmartDeviceRepository(db)

        dispatched: list[dict] = []

        async def mock_companion(payload: dict) -> dict:
            dispatched.append(payload)
            return {"success": True}

        ctx = SkillContext(send_to_companion=mock_companion, extra={"device_repo": device_repo})
        reg = await guard.execute_skill(
            "smart_home.register_ir_device",
            {"name": "Living Room TV", "preset_key": "samsung_tv"},
            ctx,
        )
        assert reg.success
        dev_id = reg.data["device"]["id"]

        ctrl = await guard.execute_skill(
            "smart_home.control_device",
            {"device_id": dev_id, "command": "power"},
            ctx,
        )
        assert ctrl.success
        assert len(dispatched) == 1
        assert dispatched[0]["type"] == "ir_transmit"
        assert dispatched[0]["frequency_hz"] == 38000
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_orchestrator_offline_conversation(tmp_path: Path) -> None:
    db = Database(tmp_path / "orch.db")
    await db.connect()
    try:
        cfg = Settings(data_dir=tmp_path, llm_api_key="", ollama_base_url="http://127.0.0.1:19999")
        registry = SkillRegistry()
        guard = ActionGuard(registry, AuditLogRepository(db))
        orch = Orchestrator(
            llm=LLMClient(cfg),
            action_guard=guard,
            conversations=ConversationRepository(db),
            profiles=ProfileRepository(db),
            memories=VectorMemoryStore(db),
        )
        reply = await orch.handle_message("sess-1", "Xin chao Jarvis")
        assert "offline" in reply.lower()
    finally:
        await db.close()
