"""FileManagerSkill: safe file search/summary and confirmation-gated move/delete."""

import shutil
from pathlib import Path

from pydantic import BaseModel, Field

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class FileSearchParams(BaseModel):
    directory: str = "."
    pattern: str = "*"
    limit: int = Field(default=20, ge=1, le=100)


class FileReadParams(BaseModel):
    path: str
    max_chars: int = Field(default=2000, ge=100, le=10000)


class FileDeleteParams(BaseModel):
    path: str


class FileMoveParams(BaseModel):
    source: str
    destination: str


class FileSearchSkill(BaseSkill):
    name = "file_manager.search"
    description = "Search for files matching a glob pattern in a directory."
    risk_level = RiskLevel.SAFE
    parameters_model = FileSearchParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = FileSearchParams.model_validate(params)
        base = Path(p.directory).expanduser().resolve()
        if not base.exists() or not base.is_dir():
            return SkillResult(success=False, output=f"Directory not found: {base}")
        matches = [str(m) for m in list(base.rglob(p.pattern))[: p.limit]]
        return SkillResult(
            success=True,
            output=f"Found {len(matches)} item(s) matching '{p.pattern}' in {base}.",
            data={"matches": matches},
        )


class FileReadSkill(BaseSkill):
    name = "file_manager.read_summary"
    description = "Read the beginning of a text file for summarization or inspection."
    risk_level = RiskLevel.SAFE
    parameters_model = FileReadParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = FileReadParams.model_validate(params)
        target = Path(p.path).expanduser().resolve()
        if not target.exists() or not target.is_file():
            return SkillResult(success=False, output=f"File not found: {target}")
        content = target.read_text(encoding="utf-8", errors="replace")[: p.max_chars]
        return SkillResult(success=True, output=content, data={"path": str(target)})


class FileMoveSkill(BaseSkill):
    name = "file_manager.move"
    description = "Move or rename a file or directory (requires confirmation)."
    risk_level = RiskLevel.CONFIRM
    parameters_model = FileMoveParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = FileMoveParams.model_validate(params)
        src = Path(p.source).expanduser().resolve()
        dst = Path(p.destination).expanduser().resolve()
        if not src.exists():
            return SkillResult(success=False, output=f"Source not found: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return SkillResult(success=True, output=f"Moved {src} -> {dst}")


class FileDeleteSkill(BaseSkill):
    name = "file_manager.delete"
    description = "Delete a file permanently (requires explicit user confirmation)."
    risk_level = RiskLevel.CONFIRM
    parameters_model = FileDeleteParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = FileDeleteParams.model_validate(params)
        target = Path(p.path).expanduser().resolve()
        if not target.exists():
            return SkillResult(success=False, output=f"File not found: {target}")
        if target.is_dir():
            return SkillResult(success=False, output="Directory deletion is blocked for safety.")
        target.unlink()
        return SkillResult(success=True, output=f"Deleted file: {target}")
