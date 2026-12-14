"""Repository for UserProfile persistence."""

from datetime import UTC, datetime

from jarvis.memory.database import Database
from jarvis.memory.models import UserProfile


class ProfileRepository:
    """Manages the single-user UserProfile record (id='default')."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def get(self) -> UserProfile:
        cursor = await self.db.conn.execute(
            "SELECT * FROM user_profile WHERE id = 'default'"
        )
        row = await cursor.fetchone()
        if row is None:
            profile = UserProfile()
            return await self.upsert(profile)
        return UserProfile(
            id="default",
            display_name=row["display_name"],
            preferred_title=row["preferred_title"],
            language=row["language"],
            voice_id=row["voice_id"],
            web_hud_enabled=bool(row["web_hud_enabled"]),
            desktop_overlay_enabled=bool(row["desktop_overlay_enabled"]),
            mobile_companion_enabled=bool(row["mobile_companion_enabled"]),
            vision_screen_enabled=bool(row["vision_screen_enabled"]),
            vision_camera_enabled=bool(row["vision_camera_enabled"]),
            quiet_hours_start=row["quiet_hours_start"],
            quiet_hours_end=row["quiet_hours_end"],
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    async def upsert(self, profile: UserProfile) -> UserProfile:
        now = datetime.now(UTC)
        profile.updated_at = now
        await self.db.conn.execute(
            """
            INSERT INTO user_profile (
                id, display_name, preferred_title, language, voice_id,
                web_hud_enabled, desktop_overlay_enabled, mobile_companion_enabled,
                vision_screen_enabled, vision_camera_enabled,
                quiet_hours_start, quiet_hours_end, updated_at
            )
            VALUES ('default', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                display_name = excluded.display_name,
                preferred_title = excluded.preferred_title,
                language = excluded.language,
                voice_id = excluded.voice_id,
                web_hud_enabled = excluded.web_hud_enabled,
                desktop_overlay_enabled = excluded.desktop_overlay_enabled,
                mobile_companion_enabled = excluded.mobile_companion_enabled,
                vision_screen_enabled = excluded.vision_screen_enabled,
                vision_camera_enabled = excluded.vision_camera_enabled,
                quiet_hours_start = excluded.quiet_hours_start,
                quiet_hours_end = excluded.quiet_hours_end,
                updated_at = excluded.updated_at
            """,
            (
                profile.display_name,
                profile.preferred_title,
                profile.language,
                profile.voice_id,
                int(profile.web_hud_enabled),
                int(profile.desktop_overlay_enabled),
                int(profile.mobile_companion_enabled),
                int(profile.vision_screen_enabled),
                int(profile.vision_camera_enabled),
                profile.quiet_hours_start,
                profile.quiet_hours_end,
                now.isoformat(),
            ),
        )
        await self.db.conn.commit()
        return profile
