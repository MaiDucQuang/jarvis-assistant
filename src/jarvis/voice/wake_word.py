"""Wake-word detection (openwakeword) and manual push-to-talk trigger."""

import asyncio

import numpy as np

try:
    from openwakeword.model import Model as OWWModel
except Exception:  # pragma: no cover - optional heavy dependency
    OWWModel = None


class WakeWordDetector:
    """Detects 'hey jarvis' wake word or manual push-to-talk activation."""

    def __init__(self, threshold: float = 0.5) -> None:
        self.threshold = threshold
        self._ptt_event = asyncio.Event()
        self._model = None
        if OWWModel is not None:
            try:
                self._model = OWWModel(wakeword_models=["hey_jarvis"])
            except Exception:
                self._model = None

    def trigger_ptt(self) -> None:
        """Manually trigger listening (Push-to-Talk)."""
        self._ptt_event.set()

    def clear_ptt(self) -> None:
        self._ptt_event.clear()

    def is_ptt_triggered(self) -> bool:
        return self._ptt_event.is_set()

    def process_chunk(self, pcm_float32: np.ndarray) -> bool:
        """Return True if wake word is detected in the audio chunk."""
        if self._ptt_event.is_set():
            self._ptt_event.clear()
            return True
        if self._model is None:
            return False
        pcm_int16 = (np.clip(pcm_float32, -1.0, 1.0) * 32767).astype(np.int16)
        preds = self._model.predict(pcm_int16)
        return any(score >= self.threshold for score in preds.values())
