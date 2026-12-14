"""AppLauncherSkill: open desktop applications or web URLs safely."""

import os
import subprocess
import sys
import webbrowser

from pydantic import BaseModel, Field

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult

ALLOWED_APPS = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "code": "code",
    "vscode": "code",
    "chrome": "chrome",
    "edge": "msedge",
}


class OpenAppParams(BaseModel):
    app_name: str = Field(..., description="Application name or URL (https://...)")


class AppLauncherSkill(BaseSkill):
    name = "app_launcher.open"
    description = "Open a desktop application (e.g. notepad, calculator, vscode, chrome) or an https URL."
    risk_level = RiskLevel.SAFE
    parameters_model = OpenAppParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = OpenAppParams.model_validate(params)
        target = p.app_name.strip()
        if target.startswith(("http://", "https://")):
            webbrowser.open(target)
            return SkillResult(success=True, output=f"Opened URL: {target}")

        key = target.lower()
        executable = ALLOWED_APPS.get(key)
        if executable is None:
            return SkillResult(
                success=False,
                output=f"Application '{target}' is not in the safe launcher allowlist.",
            )
        try:
            if sys.platform == "win32":
                os.startfile(executable)  # type: ignore[attr-defined]
            else:
                subprocess.Popen([executable])
            return SkillResult(success=True, output=f"Launched {target}.")
        except Exception as exc:
            return SkillResult(success=False, output=f"Failed to launch {target}: {exc}")
