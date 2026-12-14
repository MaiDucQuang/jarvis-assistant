"""MemorySkill: remember, recall, and forget personal memories."""

from pydantic import BaseModel, Field

from jarvis.memory.models import MemoryCategory, RiskLevel
from jarvis.memory.vector_store import VectorMemoryStore
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class RememberParams(BaseModel):
    content: str = Field(..., min_length=2)
    category: MemoryCategory = MemoryCategory.FACT


class RecallParams(BaseModel):
    query: str = ""
    limit: int = Field(default=5, ge=1, le=20)


class ForgetParams(BaseModel):
    memory_id: str


class RememberSkill(BaseSkill):
    name = "memory.remember"
    description = "Save a personal fact, user preference, or project detail into long-term memory."
    risk_level = RiskLevel.SAFE
    parameters_model = RememberParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = RememberParams.model_validate(params)
        store: VectorMemoryStore | None = (context.extra or {}).get("memory_store") if context.extra else None
        if store is None:
            return SkillResult(success=False, output="Memory store unavailable.")
        entry = await store.add(content=p.content, category=p.category, source_session_id=context.session_id)
        return SkillResult(success=True, output=f"Remembered ({entry.category.value}): {entry.content}", data={"id": entry.id})


class RecallSkill(BaseSkill):
    name = "memory.recall"
    description = "Search long-term personal memory for facts, preferences, or project context."
    risk_level = RiskLevel.SAFE
    parameters_model = RecallParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = RecallParams.model_validate(params)
        store: VectorMemoryStore | None = (context.extra or {}).get("memory_store") if context.extra else None
        if store is None:
            return SkillResult(success=False, output="Memory store unavailable.")
        entries = await store.search(query=p.query, limit=p.limit)
        if not entries:
            return SkillResult(success=True, output="No matching memories found.", data={"memories": []})
        lines = [f"- [{e.id}] ({e.category.value}) {e.content}" for e in entries]
        return SkillResult(success=True, output="\n".join(lines), data={"memories": [e.model_dump(mode="json") for e in entries]})


class ForgetSkill(BaseSkill):
    name = "memory.forget"
    description = "Permanently delete a stored memory by ID (requires confirmation)."
    risk_level = RiskLevel.CONFIRM
    parameters_model = ForgetParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = ForgetParams.model_validate(params)
        store: VectorMemoryStore | None = (context.extra or {}).get("memory_store") if context.extra else None
        if store is None:
            return SkillResult(success=False, output="Memory store unavailable.")
        deleted = await store.delete(p.memory_id)
        if deleted:
            return SkillResult(success=True, output=f"Deleted memory '{p.memory_id}'.")
        return SkillResult(success=False, output=f"Memory '{p.memory_id}' not found.")
