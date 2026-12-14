"""VisionSkill: on-demand screen capture (mss) and optional webcam frame capture."""

import base64
import io

import mss
from PIL import Image
from pydantic import BaseModel, Field

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult

try:
    import cv2
except Exception:  # pragma: no cover - optional dependency
    cv2 = None


class CaptureScreenParams(BaseModel):
    monitor_index: int = Field(default=1, ge=1, le=8)


class CaptureCameraParams(BaseModel):
    device_index: int = Field(default=0, ge=0, le=4)


class CaptureScreenSkill(BaseSkill):
    name = "vision.capture_screen"
    description = "Capture the current workstation screen as a base64 PNG for visual analysis."
    risk_level = RiskLevel.SAFE
    parameters_model = CaptureScreenParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        if not context.vision_screen_enabled:
            return SkillResult(success=False, output="Screen vision is disabled in privacy settings.")
        p = CaptureScreenParams.model_validate(params)
        try:
            with mss.mss() as sct:
                idx = min(p.monitor_index, len(sct.monitors) - 1)
                shot = sct.grab(sct.monitors[idx])
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                img.thumbnail((1280, 720))
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return SkillResult(
                success=True,
                output=f"Captured screen monitor {idx} ({img.width}x{img.height}).",
                data={"image_base64": b64, "mime_type": "image/png"},
            )
        except Exception as exc:
            return SkillResult(success=False, output=f"Screen capture failed: {exc}")


class CaptureCameraSkill(BaseSkill):
    name = "vision.capture_camera"
    description = "Capture a single frame from the local webcam when camera vision is enabled."
    risk_level = RiskLevel.SAFE
    parameters_model = CaptureCameraParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        if not context.vision_camera_enabled:
            return SkillResult(success=False, output="Camera vision is disabled in privacy settings.")
        if cv2 is None:
            return SkillResult(success=False, output="OpenCV is not installed for local camera capture.")
        p = CaptureCameraParams.model_validate(params)
        cap = cv2.VideoCapture(p.device_index)
        try:
            ok, frame = cap.read()
            if not ok or frame is None:
                return SkillResult(success=False, output="Camera device unavailable or returned empty frame.")
            ok_enc, encoded = cv2.imencode(".jpg", frame)
            if not ok_enc:
                return SkillResult(success=False, output="Failed to encode camera frame.")
            b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
            return SkillResult(
                success=True,
                output="Captured single webcam frame.",
                data={"image_base64": b64, "mime_type": "image/jpeg"},
            )
        finally:
            cap.release()
