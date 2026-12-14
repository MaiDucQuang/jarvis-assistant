"""VoicePipeline state machine coordinating WakeWord, VAD barge-in, STT, and TTS."""

from collections.abc import Awaitable, Callable
from enum import StrEnum

from jarvis.voice.audio_io import AudioIO
from jarvis.voice.stt import SpeechToText
from jarvis.voice.tts import TextToSpeech
from jarvis.voice.vad import VADDetector
from jarvis.voice.wake_word import WakeWordDetector


class VoiceState(StrEnum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


class VoicePipeline:
    """Manages voice state transitions and <300ms barge-in interruption."""

    def __init__(
        self,
        on_state_change: Callable[[VoiceState], Awaitable[None]] | None = None,
    ) -> None:
        self.audio_io = AudioIO()
        self.wake_word = WakeWordDetector()
        self.vad = VADDetector()
        self.stt = SpeechToText()
        self.tts = TextToSpeech(self.audio_io)
        self.state = VoiceState.IDLE
        self._on_state_change = on_state_change

    @property
    def voice_available(self) -> bool:
        return self.audio_io.is_available

    async def set_state(self, new_state: VoiceState) -> None:
        self.state = new_state
        if self._on_state_change is not None:
            await self._on_state_change(new_state)

    async def barge_in(self) -> None:
        """Immediately halt TTS and transition to LISTENING."""
        self.tts.cancel()
        self.vad.reset()
        await self.set_state(VoiceState.LISTENING)

    async def speak_response(self, text: str, voice: str | None = None) -> None:
        await self.set_state(VoiceState.SPEAKING)
        try:
            await self.tts.speak(text, voice=voice)
        finally:
            if self.state == VoiceState.SPEAKING:
                await self.set_state(VoiceState.IDLE)
