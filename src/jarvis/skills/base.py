"""BaseSkill contract and SkillRegistry with built-in + external plugin discovery."""

import importlib
import importlib.util
import inspect
import pkgutil
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from jarvis.memory.models import RiskLevel


class SkillResult(BaseModel):
    success: bool
    output: str
    data: dict[str, Any] | None = None


@dataclass
class SkillContext:
    session_id: str | None = None
    vision_screen_enabled: bool = True
    vision_camera_enabled: bool = False
    send_to_companion: Callable[[dict[str, Any]], Awaitable[dict[str, Any] | None]] | None = None
    extra: dict[str, Any] | None = None


class BaseSkill(ABC):
    """Contract that all built-in and external skills must implement."""

    name: str
    description: str
    risk_level: RiskLevel = RiskLevel.SAFE
    parameters_model: type[BaseModel]
    enabled: bool = True
    source: str = "builtin"

    def to_openai_tool(self) -> dict[str, Any]:
        schema = self.parameters_model.model_json_schema()
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": schema,
            },
        }

    @abstractmethod
    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        """Execute the skill with validated parameters."""


class SkillRegistry:
    """Discovers, registers, and resolves BaseSkill instances."""

    def __init__(self) -> None:
        self._skills: dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.name] = skill

    def get(self, name: str) -> BaseSkill | None:
        return self._skills.get(name)

    def list_skills(self) -> list[BaseSkill]:
        return list(self._skills.values())

    def to_openai_tools(self) -> list[dict[str, Any]]:
        return [s.to_openai_tool() for s in self._skills.values() if s.enabled]

    def load_package_skills(self, package_name: str = "jarvis.skills") -> int:
        """Auto-discover BaseSkill subclasses inside a Python package."""
        count = 0
        pkg = importlib.import_module(package_name)
        pkg_path = getattr(pkg, "__path__", None)
        if not pkg_path:
            return 0
        for mod_info in pkgutil.iter_modules(pkg_path):
            if mod_info.name in {"base", "ir_presets"}:
                continue
            module = importlib.import_module(f"{package_name}.{mod_info.name}")
            count += self._register_from_module(module, source="builtin")
        return count

    def load_external_plugins(self, plugins_dir: Path) -> int:
        """Auto-discover BaseSkill subclasses from an external plugins directory."""
        if not plugins_dir.exists() or not plugins_dir.is_dir():
            return 0
        count = 0
        for py_file in sorted(plugins_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            spec = importlib.util.spec_from_file_location(f"jarvis_plugin_{py_file.stem}", py_file)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                count += self._register_from_module(module, source="plugin")
        return count

    def _register_from_module(self, module: object, source: str) -> int:
        added = 0
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseSkill) and obj is not BaseSkill and not inspect.isabstract(obj):
                try:
                    instance = obj()
                    instance.source = source
                    self.register(instance)
                    added += 1
                except TypeError:
                    continue
        return added
