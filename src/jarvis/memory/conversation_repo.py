"""Repository for conversation sessions and messages."""

from datetime import UTC, datetime

from jarvis.memory.database import Database
from jarvis.memory.models import ConversationSession, InputMode, Message, MessageRole


class ConversationRepository:
    """Persists ConversationSession and Message records in SQLite."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def create_session(
        self, title: str = "New Session", session_id: str | None = None
    ) -> ConversationSession:
        session = ConversationSession(id=session_id, title=title) if session_id else ConversationSession(title=title)
        await self.db.conn.execute(
            """
            INSERT INTO conversation_sessions (id, title, started_at, ended_at, summary)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session.id, session.title, session.started_at.isoformat(), None, None),
        )
        await self.db.conn.commit()
        return session

    async def get_session(self, session_id: str) -> ConversationSession | None:
        cursor = await self.db.conn.execute(
            "SELECT * FROM conversation_sessions WHERE id = ?",
            (session_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return ConversationSession(
            id=row["id"],
            title=row["title"],
            started_at=datetime.fromisoformat(row["started_at"]),
            ended_at=datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None,
            summary=row["summary"],
        )

    async def end_session(self, session_id: str, summary: str | None = None) -> None:
        await self.db.conn.execute(
            """
            UPDATE conversation_sessions
            SET ended_at = ?, summary = COALESCE(?, summary)
            WHERE id = ?
            """,
            (datetime.now(UTC).isoformat(), summary, session_id),
        )
        await self.db.conn.commit()

    async def add_message(
        self,
        session_id: str,
        role: MessageRole,
        content: str,
        input_mode: InputMode = InputMode.TEXT,
    ) -> Message:
        msg = Message(session_id=session_id, role=role, content=content, input_mode=input_mode)
        await self.db.conn.execute(
            """
            INSERT INTO messages (id, session_id, role, content, input_mode, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                msg.id,
                msg.session_id,
                msg.role.value,
                msg.content,
                msg.input_mode.value,
                msg.created_at.isoformat(),
            ),
        )
        await self.db.conn.commit()
        return msg

    async def get_messages(self, session_id: str, limit: int = 30) -> list[Message]:
        cursor = await self.db.conn.execute(
            """
            SELECT * FROM messages
            WHERE session_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (session_id, limit),
        )
        rows = await cursor.fetchall()
        items = [
            Message(
                id=row["id"],
                session_id=row["session_id"],
                role=MessageRole(row["role"]),
                content=row["content"],
                input_mode=InputMode(row["input_mode"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]
        items.reverse()
        return items

    async def recent_summaries(self, limit: int = 5) -> list[ConversationSession]:
        cursor = await self.db.conn.execute(
            """
            SELECT * FROM conversation_sessions
            WHERE summary IS NOT NULL AND summary != ''
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [
            ConversationSession(
                id=row["id"],
                title=row["title"],
                started_at=datetime.fromisoformat(row["started_at"]),
                ended_at=datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None,
                summary=row["summary"],
            )
            for row in rows
        ]
