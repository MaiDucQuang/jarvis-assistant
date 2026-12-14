"""Persistent personal memory store using SQLite FTS5 + optional ChromaDB."""

from datetime import UTC, datetime
from pathlib import Path

from jarvis.memory.database import Database
from jarvis.memory.models import MemoryCategory, MemoryEntry

try:
    import chromadb
except Exception:  # pragma: no cover - optional dependency
    chromadb = None


class VectorMemoryStore:
    """Hybrid keyword (SQLite FTS5) + semantic (ChromaDB when installed) memory store."""

    def __init__(self, db: Database, vector_dir: Path | None = None) -> None:
        self.db = db
        self._collection = None
        if chromadb is not None and vector_dir is not None:
            try:
                vector_dir.mkdir(parents=True, exist_ok=True)
                client = chromadb.PersistentClient(path=str(vector_dir))
                self._collection = client.get_or_create_collection("jarvis_memories")
            except Exception:
                self._collection = None

    async def add(
        self,
        content: str,
        category: MemoryCategory = MemoryCategory.FACT,
        source_session_id: str | None = None,
        confidence: float = 0.9,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            category=category,
            content=content.strip(),
            source_session_id=source_session_id,
            confidence=confidence,
        )
        await self.db.conn.execute(
            """
            INSERT INTO memory_entries (
                id, category, content, source_session_id, confidence, created_at, last_accessed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.id,
                entry.category.value,
                entry.content,
                entry.source_session_id,
                entry.confidence,
                entry.created_at.isoformat(),
                entry.last_accessed_at.isoformat(),
            ),
        )
        await self.db.conn.execute(
            "INSERT INTO memory_entries_fts (id, content, category) VALUES (?, ?, ?)",
            (entry.id, entry.content, entry.category.value),
        )
        await self.db.conn.commit()
        if self._collection is not None:
            try:
                self._collection.upsert(
                    ids=[entry.id],
                    documents=[entry.content],
                    metadatas=[{"category": entry.category.value}],
                )
            except Exception:
                pass
        return entry

    async def search(self, query: str = "", limit: int = 10) -> list[MemoryEntry]:
        if not query.strip():
            cursor = await self.db.conn.execute(
                "SELECT * FROM memory_entries ORDER BY last_accessed_at DESC LIMIT ?",
                (limit,),
            )
            rows = await cursor.fetchall()
            return [self._row_to_entry(r) for r in rows]

        # Semantic search first if ChromaDB is active
        matched_ids: list[str] = []
        if self._collection is not None:
            try:
                res = self._collection.query(query_texts=[query], n_results=limit)
                matched_ids.extend((res.get("ids") or [[]])[0])
            except Exception:
                pass

        # Keyword LIKE fallback / complement
        like_term = f"%{query.strip()}%"
        cursor = await self.db.conn.execute(
            """
            SELECT * FROM memory_entries
            WHERE content LIKE ?
            ORDER BY last_accessed_at DESC
            LIMIT ?
            """,
            (like_term, limit),
        )
        rows = await cursor.fetchall()
        by_id = {row["id"]: self._row_to_entry(row) for row in rows}

        if matched_ids:
            placeholders = ",".join("?" for _ in matched_ids)
            cur2 = await self.db.conn.execute(
                f"SELECT * FROM memory_entries WHERE id IN ({placeholders})",
                tuple(matched_ids),
            )
            for row in await cur2.fetchall():
                by_id.setdefault(row["id"], self._row_to_entry(row))

        results = list(by_id.values())[:limit]
        if results:
            now = datetime.now(UTC).isoformat()
            for item in results:
                await self.db.conn.execute(
                    "UPDATE memory_entries SET last_accessed_at = ? WHERE id = ?",
                    (now, item.id),
                )
            await self.db.conn.commit()
        return results

    async def delete(self, memory_id: str) -> bool:
        cur = await self.db.conn.execute("DELETE FROM memory_entries WHERE id = ?", (memory_id,))
        await self.db.conn.execute("DELETE FROM memory_entries_fts WHERE id = ?", (memory_id,))
        await self.db.conn.commit()
        if self._collection is not None:
            try:
                self._collection.delete(ids=[memory_id])
            except Exception:
                pass
        return cur.rowcount > 0

    @staticmethod
    def _row_to_entry(row: object) -> MemoryEntry:
        return MemoryEntry(
            id=row["id"],
            category=MemoryCategory(row["category"]),
            content=row["content"],
            source_session_id=row["source_session_id"],
            confidence=row["confidence"],
            created_at=datetime.fromisoformat(row["created_at"]),
            last_accessed_at=datetime.fromisoformat(row["last_accessed_at"]),
        )
