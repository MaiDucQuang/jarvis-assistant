"""ProactiveScheduler using APScheduler with quiet-hours awareness."""

import json
from collections.abc import Awaitable, Callable
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from jarvis.memory.models import ScheduledTask
from jarvis.memory.profile_repo import ProfileRepository
from jarvis.memory.schedule_repo import ScheduleRepository

AlertCallback = Callable[[str, str, str], Awaitable[None]]


class ProactiveScheduler:
    """Runs scheduled briefings and reminders with quiet-hours suppression."""

    def __init__(
        self,
        schedule_repo: ScheduleRepository,
        profile_repo: ProfileRepository,
        on_alert: AlertCallback,
    ) -> None:
        self.schedule_repo = schedule_repo
        self.profile_repo = profile_repo
        self.on_alert = on_alert
        self._scheduler = AsyncIOScheduler()

    async def start(self) -> None:
        self._scheduler.start()
        for task in await self.schedule_repo.list_tasks():
            if task.enabled:
                self.schedule_task(task)

    def stop(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)

    def schedule_task(self, task: ScheduledTask) -> None:
        if task.trigger_type == "cron":
            trigger = CronTrigger.from_crontab(task.trigger_expr)
        elif task.trigger_type == "interval":
            trigger = IntervalTrigger(seconds=max(5, int(task.trigger_expr)))
        else:
            trigger = DateTrigger(run_date=datetime.fromisoformat(task.trigger_expr))

        self._scheduler.add_job(
            self._fire_task,
            trigger=trigger,
            id=task.id,
            replace_existing=True,
            args=[task],
        )

    async def _fire_task(self, task: ScheduledTask) -> None:
        if await self._in_quiet_hours():
            return
        payload = json.loads(task.payload_json or "{}")
        msg = payload.get("message", task.name)
        await self.schedule_repo.mark_task_run(task.id)
        await self.on_alert("reminder", task.name, msg)

    async def _in_quiet_hours(self) -> bool:
        profile = await self.profile_repo.get()
        if not profile.quiet_hours_start or not profile.quiet_hours_end:
            return False
        now_hhmm = datetime.now().strftime("%H:%M")
        start, end = profile.quiet_hours_start, profile.quiet_hours_end
        if start <= end:
            return start <= now_hhmm <= end
        return now_hhmm >= start or now_hhmm <= end
