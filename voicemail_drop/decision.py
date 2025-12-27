"""Rule-based decision engine for compliance-safe voicemail dropping."""
from enum import Enum
from typing import Callable, Optional, Tuple
class TriggerSource(Enum):
    """Playback trigger source."""
    NONE = "none"
    BEEP = "beep"
    SILENCE = "silence"
    TIMEOUT = "timeout"


class VoicemailDropDecisionEngine:
    """Decides when to start playing a prerecorded voicemail message."""

    def __init__(
        self,
        safety_buffer_ms: int = 400,
        post_playback_monitor_s: float = 6.0,
        post_beep_monitor_s: float = 1.0,
        timeout_s: float = 60.0,
        on_play_decision: Optional[Callable[[float, TriggerSource], None]] = None
    ):
        if not 300 <= safety_buffer_ms <= 500:
            print(f"[WARNING] safety_buffer_ms={safety_buffer_ms} outside 300-500ms range")

        self.safety_buffer_ms = safety_buffer_ms
        self.post_playback_monitor_s = post_playback_monitor_s
        self.post_beep_monitor_s = post_beep_monitor_s
        self.timeout_s = timeout_s
        self.on_play_decision = on_play_decision

        self.beep_timestamp: Optional[float] = None
        self.silence_timestamp: Optional[float] = None
        self.call_start_time: Optional[float] = None
        self.decision_made: bool = False

        self.playback_started: bool = False
        self.playback_start_time: Optional[float] = None
        self.restart_count: int = 0
        self.effective_playback_time: Optional[float] = None

    def start_call(self, timestamp: float) -> None:
        """Mark the start of call processing."""
        self.call_start_time = timestamp

    def register_beep(self, timestamp: float) -> None:
        """Register beep event; triggers restart if playback already started."""
        if self.decision_made:
            return

        self.beep_timestamp = timestamp
        buffer_s = self.safety_buffer_ms / 1000

        if self.playback_started:
            self.restart_count += 1
            restart_time = timestamp + buffer_s
            self.effective_playback_time = restart_time
            print(f"[{timestamp:.2f}s] BEEP detected mid-playback - RESTART #{self.restart_count}")
            print(f"[RESTART] Message will restart at {restart_time:.2f}s")

    def register_silence(self, silence_start: float, duration: float) -> None:
        """Register silence threshold event."""
        if self.decision_made or self.playback_started:
            return

        threshold_reached_at = silence_start + duration
        self.silence_timestamp = threshold_reached_at

    def evaluate(self, current_time: float) -> Optional[Tuple[float, TriggerSource]]:
        """Evaluate whether to trigger voicemail playback."""
        if self.decision_made:
            return None

        if self._check_timeout(current_time):
            return None

        if self.beep_timestamp is not None and not self.playback_started:
            return self._trigger_from_beep(current_time)

        if self.silence_timestamp is not None and not self.playback_started:
            return self._trigger_from_silence(current_time)

        return None

    def _trigger_from_beep(self, current_time: float) -> Optional[Tuple[float, TriggerSource]]:
        """Trigger playback based on beep detection."""
        buffer_s = self.safety_buffer_ms / 1000
        play_at = self.beep_timestamp + buffer_s

        if current_time >= play_at:
            self._trigger_playback(play_at, TriggerSource.BEEP)
            return (play_at, TriggerSource.BEEP)

        return None

    def _trigger_from_silence(self, current_time: float) -> Optional[Tuple[float, TriggerSource]]:
        """Trigger playback based on silence detection."""
        buffer_s = self.safety_buffer_ms / 1000
        play_at = self.silence_timestamp + buffer_s

        if current_time >= play_at:
            self._trigger_playback(play_at, TriggerSource.SILENCE)
            print(f"[{current_time:.2f}s] Playback STARTED (continuing to monitor for beeps...)")
            return (play_at, TriggerSource.SILENCE)

        return None

    def _trigger_playback(self, timestamp: float, source: TriggerSource) -> None:
        """Start playback (can be restarted if beep detected later)."""
        self.playback_started = True
        self.playback_start_time = timestamp
        self.effective_playback_time = timestamp

        if self.on_play_decision:
            self.on_play_decision(timestamp, source)

    def should_stop_monitoring(self, current_time: float) -> bool:
        """Check if monitoring period is over."""
        if self.decision_made:
            return True

        if self._check_timeout(current_time):
            return True

        if self.beep_timestamp is not None:
            return current_time >= self.beep_timestamp + self.post_beep_monitor_s

        if self.playback_started and self.playback_start_time is not None:
            return current_time >= self.playback_start_time + self.post_playback_monitor_s

        return False

    def get_final_result(self) -> dict:
        """Return final playback info."""
        return {
            "initial_trigger": self.playback_start_time,
            "effective_playback": self.effective_playback_time,
            "restarts": self.restart_count,
            "trigger_source": "beep" if self.beep_timestamp else "silence"
        }

    def _check_timeout(self, current_time: float) -> bool:
        """Check if timeout exceeded."""
        if self.call_start_time is None:
            return False

        if current_time - self.call_start_time > self.timeout_s:
            self.decision_made = True
            print(f"Timeout after {self.timeout_s}s - aborting")
            return True
        return False
