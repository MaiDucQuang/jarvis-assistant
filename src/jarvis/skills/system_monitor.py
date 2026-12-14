"""SystemMonitorSkill: inspect CPU, memory, disk, and battery metrics."""

import psutil
from pydantic import BaseModel

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class SystemStatusParams(BaseModel):
    include_disk: bool = True


class SystemMonitorSkill(BaseSkill):
    name = "system_monitor.get_status"
    description = "Get live CPU, memory, disk usage, and battery status of the workstation."
    risk_level = RiskLevel.SAFE
    parameters_model = SystemStatusParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = SystemStatusParams.model_validate(params)
        cpu = psutil.cpu_percent(interval=0.2)
        mem = psutil.virtual_memory()
        data: dict[str, object] = {
            "cpu_percent": cpu,
            "memory_percent": mem.percent,
            "memory_used_gb": round(mem.used / (1024**3), 2),
            "memory_total_gb": round(mem.total / (1024**3), 2),
        }
        parts = [f"CPU {cpu:.1f}%", f"RAM {mem.percent:.1f}% ({data['memory_used_gb']}/{data['memory_total_gb']} GB)"]
        if p.include_disk:
            disk = psutil.disk_usage("/")
            data["disk_percent"] = disk.percent
            data["disk_free_gb"] = round(disk.free / (1024**3), 2)
            parts.append(f"Disk free {data['disk_free_gb']} GB ({100 - disk.percent:.1f}% free)")
        battery = psutil.sensors_battery()
        if battery is not None:
            data["battery_percent"] = battery.percent
            data["power_plugged"] = battery.power_plugged
            parts.append(f"Battery {battery.percent:.0f}% ({'plugged' if battery.power_plugged else 'on battery'})")
        return SkillResult(success=True, output="; ".join(parts), data=data)
