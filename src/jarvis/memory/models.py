"""Pydantic domain models matching data-model.md."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid4())


class InputMode(StrEnum):
    VOICE = "voice"
    TEXT = "text"
    PROACTIVE = "proactive"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class MemoryCategory(StrEnum):
    PREFERENCE = "preference"
    FACT = "fact"
    PROJECT = "project"
    EPISODE = "episode"


class RiskLevel(StrEnum):
    SAFE = "safe"
    CONFIRM = "confirm"
    RESTRICTED = "restricted"


class ConfirmationStatus(StrEnum):
    NOT_REQUIRED = "not_required"
    APPROVED = "approved"
    DENIED = "denied"
    TIMED_OUT = "timed_out"


class ExecutionStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    BLOCKED = "blocked"


class DeviceType(StrEnum):
    LIGHT = "light"
    SWITCH = "switch"
    CLIMATE = "climate"
    TV = "tv"
    FAN = "fan"
    MEDIA = "media"
    LOCK = "lock"
    SENSOR = "sensor"
    OTHER = "other"


class DeviceProtocol(StrEnum):
    MDNS = "mdns"
    SSDP = "ssdp"
    HOME_ASSISTANT = "home_assistant"
    ANDROID_IR = "android_ir"


class UserProfile(BaseModel):
    id: Literal["default"] = "default"
    display_name: str = "User"
    preferred_title: str = "Sir"
    language: Literal["vi", "en", "auto"] = "auto"
    voice_id: str = "en-GB-RyanNeural"
    web_hud_enabled: bool = True
    desktop_overlay_enabled: bool = True
    mobile_companion_enabled: bool = True
    vision_screen_enabled: bool = True
    vision_camera_enabled: bool = False
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    updated_at: datetime = Field(default_factory=utc_now)


class ConversationSession(BaseModel):
    id: str = Field(default_factory=new_id)
    title: str = "New Session"
    started_at: datetime = Field(default_factory=utc_now)
    ended_at: datetime | None = None
    summary: str | None = None


class Message(BaseModel):
    id: str = Field(default_factory=new_id)
    session_id: str
    role: MessageRole
    content: str
    input_mode: InputMode = InputMode.TEXT
    created_at: datetime = Field(default_factory=utc_now)


class MemoryEntry(BaseModel):
    id: str = Field(default_factory=new_id)
    category: MemoryCategory = MemoryCategory.FACT
    content: str
    source_session_id: str | None = None
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=utc_now)
    last_accessed_at: datetime = Field(default_factory=utc_now)


class ActionAuditLog(BaseModel):
    id: str = Field(default_factory=new_id)
    session_id: str | None = None
    skill_name: str
    arguments_json: str = "{}"
    risk_level: RiskLevel
    confirmation_status: ConfirmationStatus
    execution_status: ExecutionStatus
    result_summary: str
    duration_ms: int = 0
    created_at: datetime = Field(default_factory=utc_now)


class ScheduledTask(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    trigger_type: Literal["cron", "once", "interval"]
    trigger_expr: str
    payload_json: str = "{}"
    enabled: bool = True
    last_run_at: datetime | None = None


class AlertRule(BaseModel):
    id: str = Field(default_factory=new_id)
    metric: Literal["cpu_percent", "memory_percent", "disk_free_percent", "battery_percent"]
    operator: Literal["gt", "lt"]
    threshold: float
    duration_seconds: int = 30
    cooldown_seconds: int = 300
    enabled: bool = True
    last_triggered_at: datetime | None = None


class SmartDevice(BaseModel):
    id: str
    name: str
    device_type: DeviceType = DeviceType.OTHER
    protocol: DeviceProtocol
    address: str
    ir_profile_json: str | None = None
    capabilities_json: str = "[]"
    risk_level: Literal["safe", "confirm"] = "safe"
    last_seen_at: datetime = Field(default_factory=utc_now)
