"""Example external plugin demonstrating dynamic skill discovery."""

from pydantic import BaseModel

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class HelloPluginParams(BaseModel):
    target: str = "Sir"


class ExampleHelloPlugin(BaseSkill):
    name = "plugin.hello"
    description = "Sample external plugin greeting the user."
    risk_level = RiskLevel.SAFE
    parameters_model = HelloPluginParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = HelloPluginParams.model_validate(params)
        return SkillResult(success=True, output=f"Hello {p.target}, external plugin systems are nominal.")
