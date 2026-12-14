"""Application settings loaded from environment variables and .env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for J.A.R.V.I.S. daemon."""

    model_config = SettingsConfigDict(
        env_prefix="JARVIS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM & Offline Fallback
    llm_model: str = "gemini/gemini-2.0-flash"
    llm_api_key: str = ""
    ollama_model: str = "ollama/llama3.2"
    ollama_base_url: str = "http://127.0.0.1:11434"

    # Server & UI Toggles
    host: str = "127.0.0.1"
    port: int = 8765
    web_hud_enabled: bool = True
    desktop_overlay_enabled: bool = True
    mobile_companion_enabled: bool = True

    # Vision & Privacy
    vision_screen_enabled: bool = True
    vision_camera_enabled: bool = False

    # Storage & Plugins
    data_dir: Path = Path("data")
    plugins_dir: Path = Path("plugins")

    # Optional Integrations
    ha_url: str = ""
    ha_token: str = ""
    github_repo: str = ""

    @property
    def db_path(self) -> Path:
        return self.data_dir / "jarvis.db"

    @property
    def vector_dir(self) -> Path:
        return self.data_dir / "chroma"


def get_settings() -> Settings:
    """Return a fresh Settings instance."""
    return Settings()
