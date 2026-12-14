"""Interactive terminal CLI client connecting to J.A.R.V.I.S. WS /ws/assistant."""

import asyncio
import json
import sys

import websockets


async def run_cli(ws_url: str = "ws://127.0.0.1:8765/ws/assistant") -> None:
    print(f"Connecting to J.A.R.V.I.S. at {ws_url}...")
    async with websockets.connect(ws_url) as ws:
        print("Connected. Type your message (or 'quit' to exit).")

        async def _reader() -> None:
            async for raw in ws:
                data = json.loads(raw)
                t = data.get("type")
                if t == "transcript" and data.get("role") == "assistant":
                    print(f"\nJ.A.R.V.I.S.: {data.get('text')}\n> ", end="", flush=True)
                elif t == "proactive_alert":
                    print(f"\n[ALERT - {data.get('title')}]: {data.get('message')}\n> ", end="", flush=True)
                elif t == "confirmation_required":
                    print(f"\n[CONFIRM REQUIRED] {data.get('summary')} (type /yes or /no)\n> ", end="", flush=True)

        reader_task = asyncio.create_task(_reader())
        pending_action_id: list[str] = []

        try:
            while True:
                line = await asyncio.to_thread(input, "> ")
                cmd = line.strip()
                if cmd.lower() in {"quit", "exit"}:
                    break
                if cmd in {"/yes", "/no"} and pending_action_id:
                    await ws.send(
                        json.dumps(
                            {
                                "type": "confirmation_response",
                                "action_id": pending_action_id.pop(0),
                                "approved": cmd == "/yes",
                            }
                        )
                    )
                    continue
                if cmd:
                    await ws.send(json.dumps({"type": "user_message", "text": cmd, "mode": "text"}))
        finally:
            reader_task.cancel()


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8765/ws/assistant"
    asyncio.run(run_cli(url))


if __name__ == "__main__":
    main()
