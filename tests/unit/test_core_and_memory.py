"""Unit tests for ActionGuard, SkillRegistry, VisionSkill, and VectorMemoryStore."""

from pathlib import Path

import pytest

from jarvis.core.action_guard import ActionGuard
from jarvis.memory.audit_repo import AuditLogRepository
from jarvis.memory.database import Database
from jarvis.memory.models import ConfirmationStatus, ExecutionStatus, MemoryCategory, RiskLevel
from jarvis.memory.vector_store import VectorMemoryStore
from jarvis.skills.base import SkillContext, SkillRegistry
from jarvis.skills.vision import CaptureCameraSkill, CaptureScreenSkill


@pytest.mark.asyncio
async def test_action_guard_confirms_and_denies(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    await db.connect()
    try:
        registry = SkillRegistry()
        registry.load_package_skills("jarvis.skills")
        audit_repo = AuditLogRepository(db)
        guard = ActionGuard(registry, audit_repo)

        secret_file = tmp_path / "temp.txt"
        secret_file.write_text("hello", encoding="utf-8")

        async def deny_cb(aid: str, name: str, summary: str, risk: RiskLevel) -> bool:
            return False

        res_deny = await guard.execute_skill(
            "file_manager.delete",
            {"path": str(secret_file)},
            SkillContext(),
            confirm_callback=deny_cb,
        )
        assert not res_deny.success
        assert secret_file.exists()

        async def approve_cb(aid: str, name: str, summary: str, risk: RiskLevel) -> bool:
            return True

        res_ok = await guard.execute_skill(
            "file_manager.delete",
            {"path": str(secret_file)},
            SkillContext(),
            confirm_callback=approve_cb,
        )
        assert res_ok.success
        assert not secret_file.exists()

        logs = await audit_repo.list_recent(limit=10)
        assert len(logs) == 2
        assert logs[0].confirmation_status == ConfirmationStatus.APPROVED
        assert logs[1].execution_status == ExecutionStatus.BLOCKED
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_memory_persistence_and_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "mem.db")
    await db.connect()
    try:
        store = VectorMemoryStore(db)
        entry = await store.add("User prefers to be called Boss", category=MemoryCategory.PREFERENCE)
        found = await store.search("Boss")
        assert len(found) == 1
        assert found[0].id == entry.id
        assert await store.delete(entry.id)
        assert await store.search("Boss") == []
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_vision_privacy_flags() -> None:
    screen_skill = CaptureScreenSkill()
    cam_skill = CaptureCameraSkill()
    res_screen = await screen_skill.execute({}, SkillContext(vision_screen_enabled=False))
    res_cam = await cam_skill.execute({}, SkillContext(vision_camera_enabled=False))
    assert not res_screen.success
    assert "disabled" in res_screen.output.lower()
    assert not res_cam.success
    assert "disabled" in res_cam.output.lower()


def test_external_plugin_discovery(tmp_path: Path) -> None:
    registry = SkillRegistry()
    loaded = registry.load_external_plugins(Path("plugins"))
    assert loaded >= 1
    assert registry.get("plugin.hello") is not None
