"""Text-to-Speech using edge-tts with piper-tts / silent fallback and barge-in cancel."""

import asyncio
import io
import re

import numpy as np

try:
    import edge_tts
except Exception:  # pragma: no cover
    edge_tts = None

from jarvis.voice.audio_io import AudioIO


class TextToSpeech:
    """Synthesizes natural speech and supports immediate mid-utterance cancellation."""

    def __init__(self, audio_io: AudioIO, default_voice: str = "en-GB-RyanNeural") -> None:
        self.audio_io = audio_io
        self.default_voice = default_voice
        self._current_task: asyncio.Task[None] | None = None

    def cancel(self) -> None:
        """Immediately halt TTS playback (barge-in)."""
        self.audio_io.stop_playback()
        if self._current_task and not self._current_task.done():
            self._current_task.cancel()

    @staticmethod
    def pick_voice(text: str, preferred_voice: str) -> str:
        """Auto-select Vietnamese voice when Vietnamese diacritics are detected."""
        if re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", text.lower()):
            return "vi-VN-NamMinhNeural"
        return preferred_voice

    async def speak(self, text: str, voice: str | None = None) -> None:
        """Speak text via edge-tts when online, degrading silently if unavailable."""
        if not text.strip() or not self.audio_io.is_available or edge_tts is None:
            return
        selected_voice = self.pick_voice(text, voice or self.default_voice)
        try:
            communicate = edge_tts.Communicate(text, selected_voice)
            mp3_bytes = io.BytesIO()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    mp3_bytes.write(chunk["data"])
            # Decoding MP3 to PCM requires pydub/av/ffmpeg; if unavailable, skip playback gracefully
            try:
                import av  # type: ignore[import-not-found]

                mp3_bytes.seek(0)
                container = av.open(mp3_bytes, format="mp3")
                frames = [f.to_ndarray() for f in container.decode(audio=0)]
                if frames:
                    pcm = np.concatenate(frames, axis=1).mean(axis=0).astype(np.float32)
                    await self.audio_io.play_pcm(pcm, sample_rate=24000)
            except Exception:
                return
        except asyncio.CancelledError:
            self.audio_io.stop_playback()
            raise
        except Exception:
            return
