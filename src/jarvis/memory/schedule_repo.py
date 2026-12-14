"""Repository for ScheduledTask and AlertRule persistence."""

from datetime import UTC, datetime

from jarvis.memory.database import Database
from jarvis.memory.models import AlertRule, ScheduledTask


class ScheduleRepository:
    """Manages ScheduledTask and AlertRule records."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def create_task(self, task: ScheduledTask) -> ScheduledTask:
        await self.db.conn.execute(
            """
            INSERT INTO scheduled_tasks (
                id, name, trigger_type, trigger_expr, payload_json, enabled, last_run_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.id,
                task.name,
                task.trigger_type,
                task.trigger_expr,
                task.payload_json,
                int(task.enabled),
                task.last_run_at.isoformat() if task.last_run_at else None,
            ),
        )
        await self.db.conn.commit()
        return task

    async def list_tasks(self) -> list[ScheduledTask]:
        cursor = await self.db.conn.execute("SELECT * FROM scheduled_tasks ORDER BY name ASC")
        rows = await cursor.fetchall()
        return [
            ScheduledTask(
                id=r["id"],
                name=r["name"],
                trigger_type=r["trigger_type"],
                trigger_expr=r["trigger_expr"],
                payload_json=r["payload_json"],
                enabled=bool(r["enabled"]),
                last_run_at=datetime.fromisoformat(r["last_run_at"]) if r["last_run_at"] else None,
            )
            for r in rows
        ]

    async def delete_task(self, task_id: str) -> bool:
        cur = await self.db.conn.execute("DELETE FROM scheduled_tasks WHERE id = ?", (task_id,))
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def mark_task_run(self, task_id: str) -> None:
        await self.db.conn.execute(
            "UPDATE scheduled_tasks SET last_run_at = ? WHERE id = ?",
            (datetime.now(UTC).isoformat(), task_id),
        )
        await self.db.conn.commit()

    async def upsert_alert_rule(self, rule: AlertRule) -> AlertRule:
        await self.db.conn.execute(
            """
            INSERT INTO alert_rules (
                id, metric, operator, threshold, duration_seconds, cooldown_seconds, enabled, last_triggered_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                threshold = excluded.threshold,
                enabled = excluded.enabled,
                last_triggered_at = excluded.last_triggered_at
            """,
            (
                rule.id,
                rule.metric,
                rule.operator,
                rule.threshold,
                rule.duration_seconds,
                rule.cooldown_seconds,
                int(rule.enabled),
                rule.last_triggered_at.isoformat() if rule.last_triggered_at else None,
            ),
        )
        await self.db.conn.commit()
        return rule

    async def list_alert_rules(self) -> list[AlertRule]:
        cursor = await self.db.conn.execute("SELECT * FROM alert_rules")
        rows = await cursor.fetchall()
        return [
            AlertRule(
                id=r["id"],
                metric=r["metric"],
                operator=r["operator"],
                threshold=r["threshold"],
                duration_seconds=r["duration_seconds"],
                cooldown_seconds=r["cooldown_seconds"],
                enabled=bool(r["enabled"]),
                last_triggered_at=(
                    datetime.fromisoformat(r["last_triggered_at"])
                    if r["last_triggered_at"]
                    else None
                ),
            )
            for r in rows
        ]
