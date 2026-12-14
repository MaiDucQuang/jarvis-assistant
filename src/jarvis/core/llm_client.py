"""Provider-agnostic LLM client with cloud + local Ollama offline fallback."""

from dataclasses import dataclass, field
from typing import Any

import httpx
import litellm

from jarvis.config import Settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    mode: str = "cloud"


class LLMClient:
    """Wraps litellm for cloud models with automatic local Ollama fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.last_mode: str = "cloud" if settings.llm_api_key else "offline"

    async def is_ollama_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                resp = await client.get(f"{self.settings.ollama_base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Send a chat completion request, falling back to Ollama or offline stub."""
        if self.settings.llm_api_key:
            try:
                kwargs: dict[str, Any] = {
                    "model": self.settings.llm_model,
                    "messages": messages,
                    "api_key": self.settings.llm_api_key,
                    "timeout": 25,
                }
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = "auto"
                resp = await litellm.acompletion(**kwargs)
                self.last_mode = "cloud"
                return self._parse_response(resp, mode="cloud")
            except Exception:
                pass

        if await self.is_ollama_available():
            try:
                kwargs = {
                    "model": self.settings.ollama_model,
                    "messages": messages,
                    "api_base": self.settings.ollama_base_url,
                    "timeout": 30,
                }
                if tools:
                    kwargs["tools"] = tools
                resp = await litellm.acompletion(**kwargs)
                self.last_mode = "offline"
                return self._parse_response(resp, mode="offline")
            except Exception:
                pass

        self.last_mode = "offline"
        last_user = next(
            (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        if isinstance(last_user, list):
            last_user = " ".join(
                part.get("text", "") for part in last_user if isinstance(part, dict)
            )
        return LLMResponse(
            content=(
                "I am currently operating in local offline mode without an active LLM backend. "
                f"Received your request: {str(last_user)[:160]}"
            ),
            mode="offline",
        )

    @staticmethod
    def _parse_response(resp: Any, mode: str) -> LLMResponse:
        msg = resp.choices[0].message
        tool_calls: list[ToolCall] = []
        raw_calls = getattr(msg, "tool_calls", None) or []
        for tc in raw_calls:
            fn = getattr(tc, "function", None)
            if fn:
                tool_calls.append(
                    ToolCall(
                        id=getattr(tc, "id", "call_0"),
                        name=fn.name,
                        arguments_json=fn.arguments or "{}",
                    )
                )
        return LLMResponse(
            content=(getattr(msg, "content", None) or "").strip(),
            tool_calls=tool_calls,
            mode=mode,
        )
