"""SystemWatcher background monitor polling psutil metrics against AlertRules."""

import asyncio
from datetime import UTC, datetime

import psutil

from jarvis.memory.schedule_repo import ScheduleRepository
from jarvis.proactive.scheduler import AlertCallback


class SystemWatcher:
    """Monitors CPU, memory, disk, and battery thresholds with cooldown suppression."""

    def __init__(self, schedule_repo: ScheduleRepository, on_alert: AlertCallback, poll_interval: float = 5.0) -> None:
        self.schedule_repo = schedule_repo
        self.on_alert = on_alert
        self.poll_interval = poll_interval
        self._task: asyncio.Task[None] | None = None
        self._breach_since: dict[str, datetime] = {}

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    async def _loop(self) -> None:
        try:
            while True:
                await self.check_once()
                await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            return

    async def check_once(self) -> None:
        rules = await self.schedule_repo.list_alert_rules()
        if not rules:
            return
        metrics = self._sample_metrics()
        now = datetime.now(UTC)
        for rule in rules:
            if not rule.enabled:
                continue
            val = metrics.get(rule.metric)
            if val is None:
                continue
            breached = (val > rule.threshold) if rule.operator == "gt" else (val < rule.threshold)
            if not breached:
                self._breach_since.pop(rule.id, None)
                continue
            since = self._breach_since.setdefault(rule.id, now)
            if (now - since).total_seconds() < rule.duration_seconds:
                continue
            if rule.last_triggered_at and (now - rule.last_triggered_at).total_seconds() < rule.cooldown_seconds:
                continue
            rule.last_triggered_at = now
            await self.schedule_repo.upsert_alert_rule(rule)
            await self.on_alert(
                "system_alert",
                f"System Alert: {rule.metric}",
                f"{rule.metric} is {val:.1f}% (threshold {rule.operator} {rule.threshold:.1f}%).",
            )

    @staticmethod
    def _sample_metrics() -> dict[str, float]:
        mem = psutil.virtual_memory().percent
        cpu = psutil.cpu_percent(interval=None)
        disk_free = 100.0 - psutil.disk_usage("/").percent
        data: dict[str, float] = {
            "cpu_percent": float(cpu),
            "memory_percent": float(mem),
            "disk_free_percent": float(disk_free),
        }
        bat = psutil.sensors_battery()
        if bat is not None:
            data["battery_percent"] = float(bat.percent)
        return data
