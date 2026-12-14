"""RemindersSkill: create, list, and cancel scheduled reminders."""

import json

from pydantic import BaseModel, Field

from jarvis.memory.models import RiskLevel, ScheduledTask
from jarvis.memory.schedule_repo import ScheduleRepository
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class CreateReminderParams(BaseModel):
    name: str
    trigger_type: str = Field(default="once", pattern="^(once|cron|interval)$")
    trigger_expr: str = Field(..., description="ISO timestamp, cron expression, or interval seconds")
    message: str


class ListRemindersParams(BaseModel):
    pass


class CancelReminderParams(BaseModel):
    task_id: str


class CreateReminderSkill(BaseSkill):
    name = "reminders.create"
    description = "Schedule a reminder or daily briefing."
    risk_level = RiskLevel.SAFE
    parameters_model = CreateReminderParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = CreateReminderParams.model_validate(params)
        repo: ScheduleRepository | None = (context.extra or {}).get("schedule_repo") if context.extra else None
        scheduler = (context.extra or {}).get("scheduler") if context.extra else None
        if repo is None:
            return SkillResult(success=False, output="Schedule repository unavailable.")
        task = ScheduledTask(
            name=p.name,
            trigger_type=p.trigger_type,  # type: ignore[arg-type]
            trigger_expr=p.trigger_expr,
            payload_json=json.dumps({"message": p.message}),
        )
        await repo.create_task(task)
        if scheduler is not None:
            scheduler.schedule_task(task)
        return SkillResult(success=True, output=f"Scheduled '{task.name}' ({task.trigger_type}: {task.trigger_expr}).", data={"task_id": task.id})


class ListRemindersSkill(BaseSkill):
    name = "reminders.list"
    description = "List all scheduled reminders and briefings."
    risk_level = RiskLevel.SAFE
    parameters_model = ListRemindersParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        repo: ScheduleRepository | None = (context.extra or {}).get("schedule_repo") if context.extra else None
        if repo is None:
            return SkillResult(success=False, output="Schedule repository unavailable.")
        tasks = await repo.list_tasks()
        if not tasks:
            return SkillResult(success=True, output="No scheduled reminders.", data={"tasks": []})
        lines = [f"- [{t.id}] {t.name} ({t.trigger_type}: {t.trigger_expr})" for t in tasks]
        return SkillResult(success=True, output="\n".join(lines), data={"tasks": [t.model_dump(mode="json") for t in tasks]})


class CancelReminderSkill(BaseSkill):
    name = "reminders.cancel"
    description = "Cancel a scheduled reminder by ID."
    risk_level = RiskLevel.SAFE
    parameters_model = CancelReminderParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = CancelReminderParams.model_validate(params)
        repo: ScheduleRepository | None = (context.extra or {}).get("schedule_repo") if context.extra else None
        if repo is None:
            return SkillResult(success=False, output="Schedule repository unavailable.")
        ok = await repo.delete_task(p.task_id)
        return SkillResult(success=ok, output=f"Cancelled reminder '{p.task_id}'." if ok else f"Reminder '{p.task_id}' not found.")
