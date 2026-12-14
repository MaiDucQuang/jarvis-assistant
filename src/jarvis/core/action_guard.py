"""ActionGuard middleware enforcing confirmation gate and audit logging."""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from jarvis.memory.audit_repo import AuditLogRepository
from jarvis.memory.models import (
    ActionAuditLog,
    ConfirmationStatus,
    ExecutionStatus,
    RiskLevel,
)
from jarvis.skills.base import SkillContext, SkillRegistry, SkillResult

ConfirmationCallback = Callable[[str, str, str, RiskLevel], Awaitable[bool]]


class ActionGuard:
    """Validates skill arguments, gates risky actions, and records ActionAuditLog."""

    def __init__(self, registry: SkillRegistry, audit_repo: AuditLogRepository) -> None:
        self.registry = registry
        self.audit_repo = audit_repo
        self._pending_confirmations: dict[str, asyncio.Future[bool]] = {}

    def resolve_confirmation(self, action_id: str, approved: bool) -> bool:
        """Resolve an awaiting confirmation future from WebSocket/CLI/Mobile."""
        fut = self._pending_confirmations.pop(action_id, None)
        if fut is not None and not fut.done():
            fut.set_result(approved)
            return True
        return False

    async def execute_skill(
        self,
        skill_name: str,
        raw_arguments: dict[str, Any] | str,
        context: SkillContext,
        confirm_callback: ConfirmationCallback | None = None,
        timeout_seconds: float = 45.0,
    ) -> SkillResult:
        """Validate, optionally confirm, execute, and audit a skill invocation."""
        started = time.perf_counter()
        skill = self.registry.get(skill_name)
        if skill is None or not skill.enabled:
            return SkillResult(success=False, output=f"Skill '{skill_name}' is not available.")

        try:
            args_dict = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            validated = skill.parameters_model(**(args_dict or {}))
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            await self.audit_repo.record(
                ActionAuditLog(
                    session_id=context.session_id,
                    skill_name=skill.name,
                    arguments_json=str(raw_arguments),
                    risk_level=skill.risk_level,
                    confirmation_status=ConfirmationStatus.NOT_REQUIRED,
                    execution_status=ExecutionStatus.FAILED,
                    result_summary=f"Invalid parameters: {exc}",
                    duration_ms=duration_ms,
                )
            )
            return SkillResult(success=False, output=f"Invalid arguments for {skill.name}: {exc}")

        args_json = validated.model_dump_json()

        if skill.risk_level == RiskLevel.RESTRICTED:
            duration_ms = int((time.perf_counter() - started) * 1000)
            msg = f"Action '{skill.name}' is restricted and cannot be executed."
            await self.audit_repo.record(
                ActionAuditLog(
                    session_id=context.session_id,
                    skill_name=skill.name,
                    arguments_json=args_json,
                    risk_level=skill.risk_level,
                    confirmation_status=ConfirmationStatus.DENIED,
                    execution_status=ExecutionStatus.BLOCKED,
                    result_summary=msg,
                    duration_ms=duration_ms,
                )
            )
            return SkillResult(success=False, output=msg)

        conf_status = ConfirmationStatus.NOT_REQUIRED
        if skill.risk_level == RiskLevel.CONFIRM:
            if confirm_callback is None:
                duration_ms = int((time.perf_counter() - started) * 1000)
                msg = f"Confirmation required for '{skill.name}', but no confirmation channel is active."
                await self.audit_repo.record(
                    ActionAuditLog(
                        session_id=context.session_id,
                        skill_name=skill.name,
                        arguments_json=args_json,
                        risk_level=skill.risk_level,
                        confirmation_status=ConfirmationStatus.DENIED,
                        execution_status=ExecutionStatus.BLOCKED,
                        result_summary=msg,
                        duration_ms=duration_ms,
                    )
                )
                return SkillResult(success=False, output=msg)

            action_id = str(uuid4())
            summary = f"Execute {skill.name} with {args_json}"
            try:
                approved = await asyncio.wait_for(
                    confirm_callback(action_id, skill.name, summary, skill.risk_level),
                    timeout=timeout_seconds,
                )
            except TimeoutError:
                self._pending_confirmations.pop(action_id, None)
                duration_ms = int((time.perf_counter() - started) * 1000)
                msg = f"Confirmation timed out for '{skill.name}'."
                await self.audit_repo.record(
                    ActionAuditLog(
                        session_id=context.session_id,
                        skill_name=skill.name,
                        arguments_json=args_json,
                        risk_level=skill.risk_level,
                        confirmation_status=ConfirmationStatus.TIMED_OUT,
                        execution_status=ExecutionStatus.BLOCKED,
                        result_summary=msg,
                        duration_ms=duration_ms,
                    )
                )
                return SkillResult(success=False, output=msg)

            if not approved:
                duration_ms = int((time.perf_counter() - started) * 1000)
                msg = f"User denied execution of '{skill.name}'."
                await self.audit_repo.record(
                    ActionAuditLog(
                        session_id=context.session_id,
                        skill_name=skill.name,
                        arguments_json=args_json,
                        risk_level=skill.risk_level,
                        confirmation_status=ConfirmationStatus.DENIED,
                        execution_status=ExecutionStatus.BLOCKED,
                        result_summary=msg,
                        duration_ms=duration_ms,
                    )
                )
                return SkillResult(success=False, output=msg)
            conf_status = ConfirmationStatus.APPROVED

        try:
            result = await skill.execute(validated, context)
            exec_status = ExecutionStatus.SUCCESS if result.success else ExecutionStatus.FAILED
        except Exception as exc:
            result = SkillResult(success=False, output=f"Skill '{skill.name}' failed: {exc}")
            exec_status = ExecutionStatus.FAILED

        duration_ms = int((time.perf_counter() - started) * 1000)
        await self.audit_repo.record(
            ActionAuditLog(
                session_id=context.session_id,
                skill_name=skill.name,
                arguments_json=args_json,
                risk_level=skill.risk_level,
                confirmation_status=conf_status,
                execution_status=exec_status,
                result_summary=result.output[:500],
                duration_ms=duration_ms,
            )
        )
        return result

    def create_confirmation_future(self, action_id: str) -> asyncio.Future[bool]:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bool] = loop.create_future()
        self._pending_confirmations[action_id] = fut
        return fut
