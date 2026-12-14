"""API and WebSocket contract tests."""

from pathlib import Path

from fastapi.testclient import TestClient

from jarvis.config import Settings
from jarvis.main import create_app


def test_rest_and_websocket_contracts(tmp_path: Path) -> None:
    cfg = Settings(data_dir=tmp_path / "data", desktop_overlay_enabled=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        skills = client.get("/api/skills")
        assert skills.status_code == 200
        names = {s["name"] for s in skills.json()}
        assert "system_monitor.get_status" in names
        assert "smart_home.discover_devices" in names
        assert "vision.capture_screen" in names

        ui = client.post("/api/ui/toggle", json={"web_hud_enabled": False, "desktop_overlay_enabled": False})
        assert ui.status_code == 200
        assert ui.json()["web_hud_enabled"] is False

        ota = client.get("/api/mobile/ota/latest")
        assert ota.status_code == 200
        assert "version_code" in ota.json()

        presets = client.get("/api/mobile/ir-presets")
        assert presets.status_code == 200
        assert "samsung_tv" in presets.json()["presets"]

        with client.websocket_connect("/ws/assistant") as ws:
            ws.send_json({"type": "register_companion", "client_id": "redmi-note-13-pro-5g"})
            ack = ws.receive_json()
            assert ack["type"] == "companion_registered"

            ws.send_json({"type": "user_message", "text": "Hello Jarvis"})
            events = [ws.receive_json() for _ in range(4)]
            types = [e["type"] for e in events]
            assert "transcript" in types
