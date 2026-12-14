"""Append-only repository for ActionAuditLog records."""

from datetime import datetime

from jarvis.memory.database import Database
from jarvis.memory.models import ActionAuditLog, ConfirmationStatus, ExecutionStatus, RiskLevel


class AuditLogRepository:
    """Persists and queries ActionAuditLog entries."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def record(self, entry: ActionAuditLog) -> ActionAuditLog:
        await self.db.conn.execute(
            """
            INSERT INTO action_audit_logs (
                id, session_id, skill_name, arguments_json, risk_level,
                confirmation_status, execution_status, result_summary, duration_ms, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.id,
                entry.session_id,
                entry.skill_name,
                entry.arguments_json,
                entry.risk_level.value,
                entry.confirmation_status.value,
                entry.execution_status.value,
                entry.result_summary,
                entry.duration_ms,
                entry.created_at.isoformat(),
            ),
        )
        await self.db.conn.commit()
        return entry

    async def list_recent(self, limit: int = 50) -> list[ActionAuditLog]:
        cursor = await self.db.conn.execute(
            "SELECT * FROM action_audit_logs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [
            ActionAuditLog(
                id=row["id"],
                session_id=row["session_id"],
                skill_name=row["skill_name"],
                arguments_json=row["arguments_json"],
                risk_level=RiskLevel(row["risk_level"]),
                confirmation_status=ConfirmationStatus(row["confirmation_status"]),
                execution_status=ExecutionStatus(row["execution_status"]),
                result_summary=row["result_summary"],
                duration_ms=row["duration_ms"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]
