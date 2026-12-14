"""Core Orchestrator: persona, memory injection, multimodal vision, and tool-calling loop."""

from typing import Any

from jarvis.core.action_guard import ActionGuard, ConfirmationCallback
from jarvis.core.llm_client import LLMClient
from jarvis.memory.conversation_repo import ConversationRepository
from jarvis.memory.models import InputMode, MessageRole
from jarvis.memory.profile_repo import ProfileRepository
from jarvis.memory.vector_store import VectorMemoryStore
from jarvis.skills.base import SkillContext


class Orchestrator:
    """Coordinates conversation turns, personal memory, and multi-step tool execution."""

    def __init__(
        self,
        llm: LLMClient,
        action_guard: ActionGuard,
        conversations: ConversationRepository,
        profiles: ProfileRepository,
        memories: VectorMemoryStore,
        extra_context: dict[str, Any] | None = None,
    ) -> None:
        self.llm = llm
        self.action_guard = action_guard
        self.conversations = conversations
        self.profiles = profiles
        self.memories = memories
        self.extra_context = extra_context or {}

    async def handle_message(
        self,
        session_id: str,
        user_text: str,
        input_mode: InputMode = InputMode.TEXT,
        image_base64: str | None = None,
        confirm_callback: ConfirmationCallback | None = None,
        companion_sender: Any = None,
    ) -> str:
        """Process a user message through memory, LLM reasoning, and skill execution."""
        profile = await self.profiles.get()
        if await self.conversations.get_session(session_id) is None:
            await self.conversations.create_session(title=user_text[:40] or "Session", session_id=session_id)

        await self.conversations.add_message(
            session_id=session_id,
            role=MessageRole.USER,
            content=user_text,
            input_mode=input_mode,
        )

        recalled = await self.memories.search(query=user_text, limit=5)
        history = await self.conversations.get_messages(session_id=session_id, limit=20)

        memory_block = "\n".join(f"- ({m.category.value}) {m.content}" for m in recalled) or "None yet."
        system_prompt = (
            "You are J.A.R.V.I.S., a calm, witty, highly capable personal AI assistant. "
            f"Address the user as '{profile.preferred_title}' ({profile.display_name}). "
            f"Preferred language: {profile.language} (respond in the user's language, Vietnamese or English). "
            "Use available tools when real actions or live data are needed. "
            "Never fabricate tool outputs.\n\n"
            f"Relevant personal memories:\n{memory_block}"
        )

        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in history[:-1]:
            messages.append({"role": msg.role.value, "content": msg.content})

        if image_base64:
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_text},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}},
                    ],
                }
            )
        else:
            messages.append({"role": "user", "content": user_text})

        tools = self.action_guard.registry.to_openai_tools()
        skill_ctx = SkillContext(
            session_id=session_id,
            vision_screen_enabled=profile.vision_screen_enabled,
            vision_camera_enabled=profile.vision_camera_enabled,
            send_to_companion=companion_sender,
            extra=self.extra_context,
        )

        final_reply = ""
        for _ in range(5):  # max multi-step tool loop iterations
            resp = await self.llm.complete(messages=messages, tools=tools or None)
            if not resp.tool_calls:
                final_reply = resp.content
                break

            assistant_tool_calls = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.name, "arguments": tc.arguments_json},
                }
                for tc in resp.tool_calls
            ]
            messages.append({"role": "assistant", "content": resp.content or "", "tool_calls": assistant_tool_calls})

            for tc in resp.tool_calls:
                result = await self.action_guard.execute_skill(
                    skill_name=tc.name,
                    raw_arguments=tc.arguments_json,
                    context=skill_ctx,
                    confirm_callback=confirm_callback,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result.output,
                    }
                )
                if result.data and result.data.get("image_base64"):
                    mime = result.data.get("mime_type", "image/png")
                    messages.append(
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": f"Here is the captured image from {tc.name}:"},
                                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{result.data['image_base64']}"}},
                            ],
                        }
                    )

        if not final_reply:
            final_reply = "Task completed."

        await self.conversations.add_message(
            session_id=session_id,
            role=MessageRole.ASSISTANT,
            content=final_reply,
            input_mode=input_mode,
        )
        return final_reply
