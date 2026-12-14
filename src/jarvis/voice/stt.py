"""Speech-to-Text (faster-whisper) with bilingual Vietnamese/English support."""

import asyncio

import numpy as np

try:
    from faster_whisper import WhisperModel
except Exception:  # pragma: no cover - optional heavy dependency
    WhisperModel = None


class SpeechToText:
    """Local bilingual transcription using faster-whisper when available."""

    def __init__(self, model_size: str = "base") -> None:
        self.model_size = model_size
        self._model = None

    @property
    def is_available(self) -> bool:
        return WhisperModel is not None

    def _ensure_model(self) -> None:
        if self._model is None and WhisperModel is not None:
            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")

    async def transcribe(self, audio_float32: np.ndarray, language: str | None = None) -> str:
        """Transcribe 16kHz float32 audio to text."""
        if WhisperModel is None or audio_float32.size == 0:
            return ""
        lang_arg = None if language in (None, "auto") else language

        def _run() -> str:
            self._ensure_model()
            if self._model is None:
                return ""
            segments, _ = self._model.transcribe(audio_float32, language=lang_arg, vad_filter=True)
            return " ".join(seg.text.strip() for seg in segments).strip()

        return await asyncio.to_thread(_run)
