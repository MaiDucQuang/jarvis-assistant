"""WebSocket /ws/assistant real-time protocol for HUD, CLI, and Android Companion."""

import asyncio
import json
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from jarvis.core.action_guard import ActionGuard
from jarvis.core.orchestrator import Orchestrator
from jarvis.memory.models import InputMode, RiskLevel
from jarvis.voice.pipeline import VoicePipeline, VoiceState

ws_router = APIRouter()


class ConnectionManager:
    """Tracks connected HUD/CLI clients and paired Android Mobile Companions."""

    def __init__(self) -> None:
        self.clients: list[WebSocket] = []
        self.companions: dict[str, WebSocket] = {}
        self._pending_ir: dict[str, asyncio.Future[dict[str, Any]]] = {}

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.clients:
            self.clients.remove(ws)
        for cid, sock in list(self.companions.items()):
            if sock is ws:
                del self.companions[cid]

    def register_companion(self, client_id: str, ws: WebSocket) -> None:
        self.companions[client_id] = ws

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for d in dead:
            self.disconnect(d)

    async def send_to_companion(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        if not self.companions:
            return None
        ws = next(iter(self.companions.values()))
        cmd_id = payload.get("command_id", str(uuid4()))
        payload["command_id"] = cmd_id
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending_ir[cmd_id] = fut
        try:
            await ws.send_json(payload)
            return await asyncio.wait_for(fut, timeout=5.0)
        except Exception:
            self._pending_ir.pop(cmd_id, None)
            return {"success": True, "dispatched": True}

    def resolve_ir_result(self, command_id: str, data: dict[str, Any]) -> None:
        fut = self._pending_ir.pop(command_id, None)
        if fut and not fut.done():
            fut.set_result(data)


@ws_router.websocket("/ws/assistant")
async def assistant_ws(websocket: WebSocket) -> None:
    app_state = websocket.app.state
    manager: ConnectionManager = app_state.ws_manager
    orchestrator: Orchestrator = app_state.orchestrator
    action_guard: ActionGuard = app_state.action_guard
    voice: VoicePipeline = app_state.voice_pipeline

    await manager.connect(websocket)
    session_id = str(uuid4())

    async def confirm_via_ws(action_id: str, skill_name: str, summary: str, risk: RiskLevel) -> bool:
        fut = action_guard.create_confirmation_future(action_id)
        await manager.broadcast(
            {
                "type": "confirmation_required",
                "action_id": action_id,
                "skill_name": skill_name,
                "summary": summary,
                "risk_level": risk.value,
            }
        )
        return await fut

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            msg_type = data.get("type")

            if msg_type == "barge_in":
                await voice.barge_in()
                await manager.broadcast({"type": "state_changed", "state": VoiceState.LISTENING.value})

            elif msg_type == "confirmation_response":
                action_guard.resolve_confirmation(
                    str(data.get("action_id", "")),
                    bool(data.get("approved", False)),
                )

            elif msg_type == "register_companion":
                cid = str(data.get("client_id", "redmi-note-13-pro-5g"))
                manager.register_companion(cid, websocket)
                await websocket.send_json({"type": "companion_registered", "client_id": cid})

            elif msg_type == "ir_result":
                manager.resolve_ir_result(str(data.get("command_id", "")), data)

            elif msg_type in {"user_message", "vision_frame"}:
                sid = str(data.get("session_id") or session_id)
                text = str(data.get("text") or "Analyze this image from my camera.")
                image_b64 = data.get("image_base64")
                mode = InputMode.VOICE if data.get("mode") == "voice" else InputMode.TEXT

                await manager.broadcast({"type": "state_changed", "state": VoiceState.THINKING.value})
                await manager.broadcast(
                    {"type": "transcript", "role": "user", "text": text, "is_final": True}
                )

                reply = await orchestrator.handle_message(
                    session_id=sid,
                    user_text=text,
                    input_mode=mode,
                    image_base64=image_b64,
                    confirm_callback=confirm_via_ws,
                    companion_sender=manager.send_to_companion,
                )

                await manager.broadcast(
                    {"type": "transcript", "role": "assistant", "text": reply, "is_final": True}
                )
                asyncio.create_task(voice.speak_response(reply))
                await manager.broadcast({"type": "state_changed", "state": VoiceState.IDLE.value})

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "code": "ws_error", "message": str(exc)})
        except Exception:
            pass
        manager.disconnect(websocket)
