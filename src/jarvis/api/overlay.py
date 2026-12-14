"""Toggleable Windows Desktop Overlay & System Tray widget (pystray + tkinter)."""

import threading
from collections.abc import Callable

from PIL import Image, ImageDraw

try:
    import pystray
except Exception:  # pragma: no cover
    pystray = None


def _create_arc_icon() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (10, 16, 28, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, 58, 58), outline=(0, 229, 255, 255), width=4)
    draw.ellipse((18, 18, 46, 46), outline=(0, 170, 255, 255), width=3)
    draw.ellipse((27, 27, 37, 37), fill=(0, 229, 255, 255))
    return img


class DesktopOverlayManager:
    """Manages an optional system tray icon & floating status overlay."""

    def __init__(self, on_open_hud: Callable[[], None] | None = None) -> None:
        self.visible = True
        self._on_open_hud = on_open_hud
        self._tray = None
        self._thread: threading.Thread | None = None

    def start(self, enabled: bool = True) -> None:
        self.visible = enabled
        if not enabled or pystray is None:
            return
        if self._thread is not None and self._thread.is_alive():
            return

        def _run() -> None:
            try:
                menu = pystray.Menu(
                    pystray.MenuItem("Open J.A.R.V.I.S. HUD", lambda: self._on_open_hud() if self._on_open_hud else None),
                    pystray.MenuItem("Hide Tray Icon", lambda: self.stop()),
                )
                self._tray = pystray.Icon("jarvis", _create_arc_icon(), "J.A.R.V.I.S.", menu)
                self._tray.run()
            except Exception:
                pass

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()

    def set_visible(self, visible: bool) -> None:
        self.visible = visible
        if visible:
            self.start(enabled=True)
        else:
            self.stop()

    def stop(self) -> None:
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
            self._tray = None
