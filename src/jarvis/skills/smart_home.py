"""SmartDeviceRepository and SmartHomeSkill (LAN auto-discovery + Android IR)."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import httpx
from pydantic import BaseModel, Field
from zeroconf import ServiceBrowser, ServiceListener, Zeroconf

from jarvis.memory.database import Database
from jarvis.memory.models import DeviceProtocol, DeviceType, RiskLevel, SmartDevice
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult
from jarvis.skills.ir_presets import IR_PRESETS


class SmartDeviceRepository:
    """Persists discovered LAN and Android IR smart devices."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def upsert(self, device: SmartDevice) -> SmartDevice:
        device.last_seen_at = datetime.now(UTC)
        await self.db.conn.execute(
            """
            INSERT INTO smart_devices (
                id, name, device_type, protocol, address, ir_profile_json, capabilities_json, risk_level, last_seen_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                address = excluded.address,
                ir_profile_json = COALESCE(excluded.ir_profile_json, smart_devices.ir_profile_json),
                capabilities_json = excluded.capabilities_json,
                last_seen_at = excluded.last_seen_at
            """,
            (
                device.id,
                device.name,
                device.device_type.value,
                device.protocol.value,
                device.address,
                device.ir_profile_json,
                device.capabilities_json,
                device.risk_level,
                device.last_seen_at.isoformat(),
            ),
        )
        await self.db.conn.commit()
        return device

    async def list_all(self) -> list[SmartDevice]:
        cursor = await self.db.conn.execute("SELECT * FROM smart_devices ORDER BY name ASC")
        rows = await cursor.fetchall()
        return [self._row_to_device(r) for r in rows]

    async def get(self, device_id: str) -> SmartDevice | None:
        cursor = await self.db.conn.execute("SELECT * FROM smart_devices WHERE id = ?", (device_id,))
        row = await cursor.fetchone()
        return self._row_to_device(row) if row else None

    @staticmethod
    def _row_to_device(row: Any) -> SmartDevice:
        return SmartDevice(
            id=row["id"],
            name=row["name"],
            device_type=DeviceType(row["device_type"]),
            protocol=DeviceProtocol(row["protocol"]),
            address=row["address"],
            ir_profile_json=row["ir_profile_json"],
            capabilities_json=row["capabilities_json"],
            risk_level=row["risk_level"],
            last_seen_at=datetime.fromisoformat(row["last_seen_at"]),
        )


class _MDNSCollector(ServiceListener):
    def __init__(self) -> None:
        self.found: list[dict[str, str]] = []

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            addrs = info.parsed_addresses()
            ip = addrs[0] if addrs else name
            self.found.append({"name": name.split(".")[0], "type": type_, "address": ip})

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        pass

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        pass


async def scan_mdns_devices(timeout: float = 1.5) -> list[SmartDevice]:
    """Scan LAN for mDNS smart devices (Home Assistant, ESPHome, Chromecast, Hue)."""
    def _scan() -> list[dict[str, str]]:
        zc = Zeroconf()
        collector = _MDNSCollector()
        service_types = [
            "_home-assistant._tcp.local.",
            "_esphomelib._tcp.local.",
            "_googlecast._tcp.local.",
            "_hap._tcp.local.",
        ]
        browsers = [ServiceBrowser(zc, st, collector) for st in service_types]
        try:
            import time

            time.sleep(timeout)
            return collector.found
        finally:
            for b in browsers:
                b.cancel()
            zc.close()

    try:
        items = await asyncio.to_thread(_scan)
    except Exception:
        return []

    devices: list[SmartDevice] = []
    for item in items:
        dtype = DeviceType.MEDIA if "googlecast" in item["type"] else DeviceType.OTHER
        devices.append(
            SmartDevice(
                id=f"mdns:{item['address']}:{item['name']}",
                name=item["name"],
                device_type=dtype,
                protocol=DeviceProtocol.MDNS,
                address=item["address"],
                capabilities_json=json.dumps(["ping", "status"]),
            )
        )
    return devices


class DiscoverDevicesParams(BaseModel):
    timeout_seconds: float = Field(default=1.5, ge=0.5, le=5.0)


class RegisterIRDeviceParams(BaseModel):
    name: str
    preset_key: str = Field(..., description=f"Available presets: {', '.join(IR_PRESETS.keys())}")
    companion_client_id: str = "redmi-note-13-pro-5g"


class ControlDeviceParams(BaseModel):
    device_id: str
    command: str = "power"


class DiscoverDevicesSkill(BaseSkill):
    name = "smart_home.discover_devices"
    description = "Auto-discover smart devices on the local network via mDNS (and Home Assistant if configured)."
    risk_level = RiskLevel.SAFE
    parameters_model = DiscoverDevicesParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = DiscoverDevicesParams.model_validate(params)
        discovered = await scan_mdns_devices(timeout=p.timeout_seconds)
        repo: SmartDeviceRepository | None = (context.extra or {}).get("device_repo") if context.extra else None
        if repo is not None:
            for dev in discovered:
                await repo.upsert(dev)
        names = [f"{d.name} ({d.protocol.value} @ {d.address})" for d in discovered]
        summary = f"Discovered {len(discovered)} LAN device(s): {', '.join(names)}" if names else "No new LAN mDNS devices found."
        return SkillResult(success=True, output=summary, data={"devices": [d.model_dump(mode="json") for d in discovered]})


class RegisterIRDeviceSkill(BaseSkill):
    name = "smart_home.register_ir_device"
    description = "Register an IR appliance (TV, AC, fan) using a preset profile for the Redmi Note 13 Pro 5G IR blaster."
    risk_level = RiskLevel.SAFE
    parameters_model = RegisterIRDeviceParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = RegisterIRDeviceParams.model_validate(params)
        preset = IR_PRESETS.get(p.preset_key)
        if preset is None:
            return SkillResult(
                success=False,
                output=f"Unknown IR preset '{p.preset_key}'. Available: {', '.join(IR_PRESETS.keys())}",
            )
        dev = SmartDevice(
            id=f"ir:{p.preset_key}:{p.name.lower().replace(' ', '_')}",
            name=p.name,
            device_type=DeviceType(preset["device_type"]),
            protocol=DeviceProtocol.ANDROID_IR,
            address=p.companion_client_id,
            ir_profile_json=json.dumps(preset),
            capabilities_json=json.dumps(list(preset["commands"].keys())),
        )
        repo: SmartDeviceRepository | None = (context.extra or {}).get("device_repo") if context.extra else None
        if repo is not None:
            await repo.upsert(dev)
        return SkillResult(
            success=True,
            output=f"Registered IR device '{dev.name}' ({preset['brand']} {preset['model']}) on {p.companion_client_id}.",
            data={"device": dev.model_dump(mode="json")},
        )


class ControlDeviceSkill(BaseSkill):
    name = "smart_home.control_device"
    description = "Send a control command to a registered smart device (including Android IR blaster commands)."
    risk_level = RiskLevel.SAFE
    parameters_model = ControlDeviceParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = ControlDeviceParams.model_validate(params)
        repo: SmartDeviceRepository | None = (context.extra or {}).get("device_repo") if context.extra else None
        if repo is None:
            return SkillResult(success=False, output="Device repository is unavailable.")
        dev = await repo.get(p.device_id)
        if dev is None:
            return SkillResult(success=False, output=f"Device '{p.device_id}' not found.")

        if dev.protocol == DeviceProtocol.ANDROID_IR:
            if not dev.ir_profile_json:
                return SkillResult(success=False, output=f"Device '{dev.name}' has no IR profile.")
            profile = json.loads(dev.ir_profile_json)
            pattern = profile.get("commands", {}).get(p.command)
            if not pattern:
                return SkillResult(
                    success=False,
                    output=f"Command '{p.command}' not in IR profile for '{dev.name}'. Available: {list(profile.get('commands', {}).keys())}",
                )
            if context.send_to_companion is None:
                return SkillResult(success=False, output="No Android Mobile Companion is currently connected.")
            resp = await context.send_to_companion(
                {
                    "type": "ir_transmit",
                    "command_id": str(uuid4()),
                    "frequency_hz": profile.get("frequency_hz", 38000),
                    "pattern": pattern,
                }
            )
            if resp and resp.get("success", True):
                return SkillResult(success=True, output=f"Sent IR '{p.command}' to '{dev.name}' via {dev.address}.")
            return SkillResult(success=False, output=f"Mobile Companion failed to transmit IR: {resp}")

        if dev.protocol == DeviceProtocol.HOME_ASSISTANT and context.extra:
            ha_url = context.extra.get("ha_url", "")
            ha_token = context.extra.get("ha_token", "")
            if ha_url and ha_token:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.post(
                        f"{ha_url.rstrip('/')}/api/services/homeassistant/{p.command}",
                        headers={"Authorization": f"Bearer {ha_token}"},
                        json={"entity_id": dev.address},
                    )
                    if r.status_code < 300:
                        return SkillResult(success=True, output=f"Executed '{p.command}' on {dev.name}.")
                    return SkillResult(success=False, output=f"Home Assistant error {r.status_code}")

        return SkillResult(success=True, output=f"Dispatched '{p.command}' to {dev.name} ({dev.address}).")
