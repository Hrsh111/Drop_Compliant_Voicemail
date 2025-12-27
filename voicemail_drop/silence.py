"""Silence detection using WebRTC VAD."""

from enum import Enum
from typing import Callable, Optional

import numpy as np
import webrtcvad


class CallState(Enum):
    """Call progress states."""
    WAITING_FOR_SPEECH = "waiting_for_speech"
    SPEECH_IN_PROGRESS = "speech_in_progress"
    SILENCE_AFTER_SPEECH = "silence_after_speech"


class SilenceDetector:
    """Detects silence after speech has occurred (post-greeting silence)."""

    def __init__(
        self,
        sample_rate: int = 16000,
        silence_threshold_ms: int = 1000,
        vad_aggressiveness: int = 3,
        on_silence_detected: Optional[Callable[[float, float], None]] = None
    ):
        self.vad = webrtcvad.Vad(vad_aggressiveness)
        self.sample_rate = sample_rate
        self.silence_threshold_ms = silence_threshold_ms
        self.on_silence_detected = on_silence_detected

        self.frame_duration_ms = 30
        self.frame_size = int(sample_rate * self.frame_duration_ms / 1000)

        self.state = CallState.WAITING_FOR_SPEECH

        self.silence_start_time: Optional[float] = None
        self.accumulated_silence_ms: float = 0
        self.silence_event_triggered: bool = False

    def process_chunk(
        self,
        audio_chunk: np.ndarray,
        start_time: float,
        end_time: float
    ) -> bool:
        """Process audio chunk and detect post-greeting silence."""
        chunk_duration_ms = (end_time - start_time) * 1000
        is_speech = self._detect_speech(audio_chunk)

        if self.state == CallState.WAITING_FOR_SPEECH:
            if is_speech:
                self.state = CallState.SPEECH_IN_PROGRESS
            return False

        elif self.state == CallState.SPEECH_IN_PROGRESS:
            if not is_speech:
                self.state = CallState.SILENCE_AFTER_SPEECH
                self.silence_start_time = start_time
                self.accumulated_silence_ms = chunk_duration_ms
            return False

        else:
            if is_speech:
                self.state = CallState.SPEECH_IN_PROGRESS
                self._reset_silence_state()
                return False
            else:
                return self._handle_silence(start_time, chunk_duration_ms)

    def _detect_speech(self, audio_chunk: np.ndarray) -> bool:
        """Use WebRTC VAD to detect speech in chunk."""
        audio_int16 = (audio_chunk * 32767).astype(np.int16)
        num_frames = len(audio_int16) // self.frame_size

        for i in range(num_frames):
            frame = audio_int16[i * self.frame_size:(i + 1) * self.frame_size]
            if self.vad.is_speech(frame.tobytes(), self.sample_rate):
                return True
        return False

    def _handle_silence(self, chunk_start_time: float, chunk_duration_ms: float) -> bool:
        """Check if silence threshold exceeded."""
        self.accumulated_silence_ms += chunk_duration_ms

        if (self.accumulated_silence_ms >= self.silence_threshold_ms
                and not self.silence_event_triggered):

            self.silence_event_triggered = True
            silence_duration = self.accumulated_silence_ms / 1000

            print(f"[{chunk_start_time:.2f}s] Silence detected ({silence_duration:.1f}s after speech)")

            if self.on_silence_detected:
                self.on_silence_detected(self.silence_start_time, silence_duration)

        return True

    def _reset_silence_state(self) -> None:
        """Reset silence tracking."""
        self.silence_start_time = None
        self.accumulated_silence_ms = 0
        self.silence_event_triggered = False

    def has_heard_speech(self) -> bool:
        """Check if speech has been detected."""
        return self.state != CallState.WAITING_FOR_SPEECH
