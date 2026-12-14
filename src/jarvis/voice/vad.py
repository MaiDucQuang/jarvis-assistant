"""Voice Activity Detection (VAD) for speech segmentation and <300ms barge-in."""

import numpy as np


class VADDetector:
    """Fast local VAD using energy threshold (and optional silero-vad when installed)."""

    def __init__(self, energy_threshold: float = 0.015, speech_frames_for_barge_in: int = 3) -> None:
        self.energy_threshold = energy_threshold
        self.speech_frames_for_barge_in = speech_frames_for_barge_in
        self._consecutive_speech = 0

    def is_speech(self, pcm_float32: np.ndarray) -> bool:
        if pcm_float32.size == 0:
            return False
        rms = float(np.sqrt(np.mean(np.square(pcm_float32))))
        return rms >= self.energy_threshold

    def check_barge_in(self, pcm_float32: np.ndarray) -> bool:
        """Return True within <300ms (~3x32ms chunks) when sustained user speech is detected."""
        if self.is_speech(pcm_float32):
            self._consecutive_speech += 1
        else:
            self._consecutive_speech = 0
        if self._consecutive_speech >= self.speech_frames_for_barge_in:
            self._consecutive_speech = 0
            return True
        return False

    def reset(self) -> None:
        self._consecutive_speech = 0
