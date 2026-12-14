"""Audio I/O abstraction using sounddevice with graceful hardware fallback."""

import asyncio
import threading
from collections.abc import Callable

import numpy as np

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - optional hardware/driver
    sd = None


class AudioIO:
    """Captures 16kHz mono PCM16 mic frames and supports cancellable speaker playback."""

    SAMPLE_RATE = 16000
    CHANNELS = 1

    def __init__(self) -> None:
        self._stop_playback = threading.Event()
        self._is_playing = False
        self._stream: object | None = None

    @property
    def is_available(self) -> bool:
        if sd is None:
            return False
        try:
            devices = sd.query_devices()
            return len(devices) > 0
        except Exception:
            return False

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    def stop_playback(self) -> None:
        """Immediately halt ongoing speaker playback (barge-in)."""
        self._stop_playback.set()
        if sd is not None:
            try:
                sd.stop()
            except Exception:
                pass
        self._is_playing = False

    async def play_pcm(self, samples: np.ndarray, sample_rate: int = 24000) -> bool:
        """Play float32/int16 samples; returns False if interrupted via stop_playback()."""
        if sd is None:
            return True
        self._stop_playback.clear()
        self._is_playing = True
        interrupted = False

        def _worker() -> None:
            nonlocal interrupted
            try:
                sd.play(samples, samplerate=sample_rate, blocking=False)
                while sd.get_stream().active:
                    if self._stop_playback.is_set():
                        sd.stop()
                        interrupted = True
                        break
                    threading.Event().wait(0.02)
            except Exception:
                pass
            finally:
                self._is_playing = False

        await asyncio.to_thread(_worker)
        return not interrupted

    def start_input_stream(self, on_chunk: Callable[[np.ndarray], None], blocksize: int = 512) -> bool:
        """Start non-blocking mic capture stream if hardware is available."""
        if sd is None or not self.is_available:
            return False

        def _callback(indata: np.ndarray, frames: int, time_info: object, status: object) -> None:
            if frames > 0:
                on_chunk(indata[:, 0].copy())

        try:
            self._stream = sd.InputStream(
                samplerate=self.SAMPLE_RATE,
                channels=self.CHANNELS,
                dtype="float32",
                blocksize=blocksize,
                callback=_callback,
            )
            self._stream.start()
            return True
        except Exception:
            self._stream = None
            return False

    def stop_input_stream(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
