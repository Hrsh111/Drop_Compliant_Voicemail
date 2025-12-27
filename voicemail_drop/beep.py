"""Energy-based voicemail beep detection."""

from typing import Callable, Optional

import numpy as np


class BeepDetector:
    """Detects voicemail beeps using signal energy analysis."""

    def __init__(
        self,
        sample_rate: int = 16000,
        min_beep_duration_ms: int = 150,
        max_beep_duration_ms: int = 500,
        energy_threshold_multiplier: float = 5.0,
        on_beep_detected: Optional[Callable[[float], None]] = None
    ):
        self.sample_rate = sample_rate
        self.min_beep_duration_ms = min_beep_duration_ms
        self.max_beep_duration_ms = max_beep_duration_ms
        self.energy_threshold_multiplier = energy_threshold_multiplier
        self.on_beep_detected = on_beep_detected

        self.baseline_energy: float = 0.0
        self.baseline_samples: int = 0
        self.high_energy_start: Optional[float] = None
        self.high_energy_duration_ms: float = 0
        self.beep_detected: bool = False

        self.speech_detected: bool = False

        self.recent_energies: list = []
        self.max_recent: int = 50

        self.consecutive_high_energy: int = 0
        self.min_consecutive_chunks: int = 2

    def set_speech_detected(self, detected: bool) -> None:
        """Update speech detection state from silence detector."""
        self.speech_detected = detected

    def process_chunk(
        self,
        audio_chunk: np.ndarray,
        start_time: float,
        end_time: float
    ) -> bool:
        """Process audio chunk and detect beep."""
        chunk_energy = np.sqrt(np.mean(audio_chunk ** 2))
        chunk_duration_ms = (end_time - start_time) * 1000

        self._update_baseline(chunk_energy)

        if not self.speech_detected:
            return False

        return self._detect_beep(chunk_energy, start_time, chunk_duration_ms)

    def _update_baseline(self, chunk_energy: float) -> None:
        """Maintain rolling baseline using median of lower 50% energies."""
        self.recent_energies.append(chunk_energy)
        if len(self.recent_energies) > self.max_recent:
            self.recent_energies.pop(0)

        if len(self.recent_energies) >= 10:
            sorted_energies = sorted(self.recent_energies)
            lower_half = sorted_energies[:len(sorted_energies) // 2]
            self.baseline_energy = max(np.median(lower_half), 0.001)

    def _detect_beep(
        self,
        chunk_energy: float,
        start_time: float,
        chunk_duration_ms: float
    ) -> bool:
        """Detect high-energy bursts matching beep characteristics."""
        threshold = self.baseline_energy * self.energy_threshold_multiplier
        is_high_energy = chunk_energy > threshold and chunk_energy > 0.15

        if is_high_energy:
            self.consecutive_high_energy += 1

            if self.consecutive_high_energy >= self.min_consecutive_chunks:
                if self.high_energy_start is None:
                    self.high_energy_start = start_time
                    self.high_energy_duration_ms = 0

                self.high_energy_duration_ms += chunk_duration_ms

        else:
            if self.high_energy_start is not None:
                beep_detected = self._evaluate_burst()
                self._reset_burst_state()
                return beep_detected
            self.consecutive_high_energy = 0

        return False

    def _evaluate_burst(self) -> bool:
        """Check if burst matches beep duration criteria."""
        duration = self.high_energy_duration_ms

        if self.min_beep_duration_ms <= duration <= self.max_beep_duration_ms:
            if not self.beep_detected:
                self.beep_detected = True

                if self.on_beep_detected:
                    self.on_beep_detected(self.high_energy_start)

                return True

        return False

    def _reset_burst_state(self) -> None:
        """Reset burst tracking state."""
        self.high_energy_start = None
        self.high_energy_duration_ms = 0
        self.consecutive_high_energy = 0
