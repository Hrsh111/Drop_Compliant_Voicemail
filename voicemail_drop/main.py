"""Voicemail Drop System - detects voicemail greetings and triggers playback."""

from .stream import stream_audio_realtime, TARGET_SAMPLE_RATE
from .silence import SilenceDetector
from .beep import BeepDetector
from .decision import VoicemailDropDecisionEngine, TriggerSource


def run_voicemail_detection(wav_file: str) -> None:
    """Run the voicemail detection pipeline on a WAV file."""
    def on_play(timestamp: float, source: TriggerSource):
        print(f"\nPLAY VOICEMAIL at {timestamp:.2f}s (trigger: {source.value})")

    decision_engine = VoicemailDropDecisionEngine(
        safety_buffer_ms=400,
        post_playback_monitor_s=6.0,
        post_beep_monitor_s=1.0,
        timeout_s=60.0,
        on_play_decision=on_play
    )

    beep_detector = BeepDetector(
        sample_rate=TARGET_SAMPLE_RATE,
        min_beep_duration_ms=150,
        max_beep_duration_ms=1000,
        energy_threshold_multiplier=15.0,
        on_beep_detected=decision_engine.register_beep
    )

    silence_detector = SilenceDetector(
        sample_rate=TARGET_SAMPLE_RATE,
        silence_threshold_ms=1000,
        vad_aggressiveness=3,
        on_silence_detected=decision_engine.register_silence
    )

    print(f"Processing: {wav_file}")
    print(f"Sample Rate: {TARGET_SAMPLE_RATE}Hz | Safety Buffer: {decision_engine.safety_buffer_ms}ms | Silence Threshold: {silence_detector.silence_threshold_ms}ms")
    print("Mode: Adaptive Restart (start on silence, restart on mid-playback beep)\n")

    decision_engine.start_call(0.0)

    playback_started = False

    for audio_chunk, start_ts, end_ts in stream_audio_realtime(wav_file):
        silence_detector.process_chunk(audio_chunk, start_ts, end_ts)

        beep_detector.set_speech_detected(silence_detector.has_heard_speech())

        beep_detected = beep_detector.process_chunk(audio_chunk, start_ts, end_ts)

        if beep_detected:
            print(f"[{end_ts:05.2f}s] Beep detected")

        decision = decision_engine.evaluate(end_ts)

        if decision and not playback_started:
            playback_started = True

        if decision_engine.should_stop_monitoring(end_ts):
            break

    result = decision_engine.get_final_result()
    print(f"\n{'='*50}")
    print(f"FINAL: Voicemail effective playback at {result['effective_playback']:.2f}s")
    print(f"Restarts: {result['restarts']}")
    print(f"Trigger: {result['trigger_source']}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m voicemail_drop.main <audio.wav>")
        sys.exit(1)

    run_voicemail_detection(sys.argv[1])
