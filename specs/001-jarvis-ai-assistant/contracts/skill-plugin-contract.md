# Contract: Extensible Skill / Plugin Interface

**Feature**: `001-jarvis-ai-assistant`

## Overview

Any capability module placed in `src/jarvis/skills/` or user-configured `skills/` directory is auto-discovered at startup if it exposes a class inheriting `BaseSkill`.

## Required Interface

```python
class RiskLevel(str, Enum):
    SAFE = "safe"           # Executes immediately (e.g., read system stats, time, search)
    CONFIRM = "confirm"     # Requires explicit user approval (e.g., delete file, send email)
    RESTRICTED = "restricted" # Blocked unless explicitly elevated in config

class SkillResult(BaseModel):
    success: bool
    output: str             # Human-readable summary for LLM & user
    data: dict | None = None

class BaseSkill(ABC):
    name: str               # Unique dot-namespaced identifier, e.g. "system_monitor.get_status"
    description: str        # Clear description for LLM tool selection
    risk_level: RiskLevel
    parameters_model: type[BaseModel]  # Pydantic schema for argument validation

    @abstractmethod
    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        ...
```

## Safety & Lifecycle Guarantees

1. **Schema Validation**: Arguments are validated against `parameters_model` before `ActionGuard` or `execute()` runs.
2. **Confirmation Gate**: `ActionGuard` intercepts all `CONFIRM` skills, pauses execution, sends `confirmation_required` to the active client/voice loop, and proceeds only on `approved=True`.
3. **Audit Logging**: Every execution (including denied/failed attempts) is written to `ActionAuditLog` with duration and outcome.
4. **Isolation**: Unhandled exceptions inside `execute()` are caught by the skill runner and returned as `SkillResult(success=False, output=...)` without crashing the daemon.
