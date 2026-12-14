"""REST API endpoints for health, profile, memories, skills, devices, schedules, UI, and OTA."""

import json
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from jarvis import __version__
from jarvis.memory.models import ScheduledTask, UserProfile
from jarvis.skills.base import SkillContext
from jarvis.skills.ir_presets import IR_PRESETS
from jarvis.skills.smart_home import scan_mdns_devices

api_router = APIRouter(prefix="/api")


class UIToggleRequest(BaseModel):
    web_hud_enabled: bool | None = None
    desktop_overlay_enabled: bool | None = None
    mobile_companion_enabled: bool | None = None


class DeviceActionRequest(BaseModel):
    command: str = "power"


class CreateScheduleRequest(BaseModel):
    name: str
    trigger_type: str = "once"
    trigger_expr: str
    message: str


@api_router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    st = request.app.state
    return {
        "status": "ok",
        "version": __version__,
        "voice_available": st.voice_pipeline.voice_available,
        "llm_mode": st.llm_client.last_mode,
        "companions_connected": len(st.ws_manager.companions),
    }


@api_router.get("/profile")
async def get_profile(request: Request) -> UserProfile:
    return await request.app.state.profile_repo.get()


@api_router.put("/profile")
async def update_profile(profile: UserProfile, request: Request) -> UserProfile:
    return await request.app.state.profile_repo.upsert(profile)


@api_router.post("/ui/toggle")
async def toggle_ui(body: UIToggleRequest, request: Request) -> dict[str, Any]:
    repo = request.app.state.profile_repo
    profile = await repo.get()
    if body.web_hud_enabled is not None:
        profile.web_hud_enabled = body.web_hud_enabled
    if body.desktop_overlay_enabled is not None:
        profile.desktop_overlay_enabled = body.desktop_overlay_enabled
        overlay = getattr(request.app.state, "overlay", None)
        if overlay is not None:
            overlay.set_visible(profile.desktop_overlay_enabled)
    if body.mobile_companion_enabled is not None:
        profile.mobile_companion_enabled = body.mobile_companion_enabled
    updated = await repo.upsert(profile)
    return {
        "web_hud_enabled": updated.web_hud_enabled,
        "desktop_overlay_enabled": updated.desktop_overlay_enabled,
        "mobile_companion_enabled": updated.mobile_companion_enabled,
    }


@api_router.get("/memories")
async def list_memories(request: Request, q: str = "", limit: int = 20) -> list[dict[str, Any]]:
    items = await request.app.state.memory_store.search(query=q, limit=limit)
    return [m.model_dump(mode="json") for m in items]


@api_router.delete("/memories/{memory_id}")
async def delete_memory(memory_id: str, request: Request) -> dict[str, bool]:
    deleted = await request.app.state.memory_store.delete(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True}


@api_router.get("/skills")
async def list_skills(request: Request) -> list[dict[str, Any]]:
    skills = request.app.state.skill_registry.list_skills()
    return [
        {
            "name": s.name,
            "description": s.description,
            "risk_level": s.risk_level.value,
            "enabled": s.enabled,
            "source": s.source,
        }
        for s in skills
    ]


@api_router.get("/audit-logs")
async def list_audit_logs(request: Request, limit: int = 50) -> list[dict[str, Any]]:
    logs = await request.app.state.audit_repo.list_recent(limit=limit)
    return [entry.model_dump(mode="json") for entry in logs]


@api_router.get("/devices")
async def list_devices(request: Request) -> list[dict[str, Any]]:
    devices = await request.app.state.device_repo.list_all()
    return [d.model_dump(mode="json") for d in devices]


@api_router.post("/devices/scan")
async def scan_devices(request: Request) -> dict[str, Any]:
    found = await scan_mdns_devices(timeout=1.5)
    for dev in found:
        await request.app.state.device_repo.upsert(dev)
    return {"discovered": len(found), "devices": [d.model_dump(mode="json") for d in found]}


@api_router.post("/devices/{device_id}/action")
async def control_device(device_id: str, body: DeviceActionRequest, request: Request) -> dict[str, Any]:
    st = request.app.state
    ctx = SkillContext(
        send_to_companion=st.ws_manager.send_to_companion,
        extra={"device_repo": st.device_repo, "ha_url": st.settings.ha_url, "ha_token": st.settings.ha_token},
    )
    res = await st.action_guard.execute_skill(
        "smart_home.control_device",
        {"device_id": device_id, "command": body.command},
        context=ctx,
    )
    return res.model_dump()


@api_router.get("/schedules")
async def list_schedules(request: Request) -> list[dict[str, Any]]:
    tasks = await request.app.state.schedule_repo.list_tasks()
    return [t.model_dump(mode="json") for t in tasks]


@api_router.post("/schedules")
async def create_schedule(body: CreateScheduleRequest, request: Request) -> dict[str, Any]:
    task = ScheduledTask(
        name=body.name,
        trigger_type=body.trigger_type,  # type: ignore[arg-type]
        trigger_expr=body.trigger_expr,
        payload_json=json.dumps({"message": body.message}),
    )
    await request.app.state.schedule_repo.create_task(task)
    request.app.state.scheduler.schedule_task(task)
    return task.model_dump(mode="json")


@api_router.delete("/schedules/{task_id}")
async def delete_schedule(task_id: str, request: Request) -> dict[str, bool]:
    ok = await request.app.state.schedule_repo.delete_task(task_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"deleted": True}


@api_router.get("/mobile/ota/latest")
async def mobile_ota_latest(request: Request) -> dict[str, Any]:
    """Proxy GitHub Releases ota-manifest.json or return local manifest fallback."""
    repo = request.app.state.settings.github_repo
    if repo:
        url = f"https://github.com/{repo}/releases/latest/download/ota-manifest.json"
        try:
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    return resp.json()
        except Exception:
            pass
    return {
        "version_name": __version__,
        "version_code": 1,
        "apk_url": "",
        "sha256": "",
        "release_notes": "Local development build (configure JARVIS_GITHUB_REPO for GitHub Releases OTA).",
    }


@api_router.get("/mobile/ir-presets")
async def mobile_ir_presets() -> dict[str, Any]:
    """Return latest IR code presets for hot-syncing to Redmi Note 13 Pro 5G."""
    return {"presets": IR_PRESETS}
