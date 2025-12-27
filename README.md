# Voicemail Drop Detection System

A compliance-safe system for detecting voicemail greetings and determining when to play a prerecorded message.

## Quick Start

```bash
pip install soundfile numpy webrtcvad scipy
python -m voicemail_drop.main audio.wav
```

## Project Structure

```
voicemail_drop/
├── stream.py      # Real-time audio streaming from WAV files
├── silence.py     # Silence detection using WebRTC VAD
├── beep.py        # Heuristic beep detection (energy-based)
├── decision.py    # Rule-based decision engine with adaptive restart
├── main.py        # Demo wiring
└── README.md
```

## How It Works

### Audio Pipeline

```
WAV File → stream.py → 100ms chunks → [BeepDetector] → DecisionEngine → PLAY/RESTART
                                    → [SilenceDetector] ↗
```

### Decision Rules

1. **Immediate response** - Start playback as soon as post-greeting silence is detected
2. **Continuous monitoring** - Keep monitoring for beeps after playback starts
3. **Adaptive restart** - If beep detected mid-playback, restart message from beginning
4. **Fail late, never early** - Better to miss than play to a human
5. **Safety buffer** - 400ms delay after trigger before playing

### Adaptive Restart Strategy

The system uses an adaptive restart approach for optimal compliance:

1. **Immediate Response**: Playback starts immediately when post-greeting silence is detected
2. **Continuous Monitoring**: Audio continues to be monitored for beeps after playback starts
3. **Automatic Restart**: If a beep is detected mid-playback, the system signals a restart

```
11.1s: Silence detected (1s after speech ended)
11.5s: Playback STARTS (silence + 400ms buffer)
       (continue monitoring for beeps...)
15.1s: BEEP detected mid-playback!
       → RESTART #1: Message will restart at 15.5s
16.1s: Monitoring ends (1s after beep)

FINAL: effective_playback = 15.5s, restarts = 1, trigger = beep
```

This ensures:
- Fast response times (no waiting for potential beeps)
- Compliance safety (beep naturally erases pre-beep audio, so restart ensures full message is heard)
- Best of both worlds for with-beep and without-beep scenarios

### Timing

| Event | Threshold |
|-------|-----------|
| Silence detection | 1000ms continuous |
| Beep detection | 100-300ms high-energy burst |
| Safety buffer | 400ms after trigger |
| Post-playback monitoring | 6s (to catch late beeps) |
| Post-beep monitoring | 1s (then stop) |
| Timeout | 60s maximum |

## Compliance Considerations

**Why this is safe:**

- Never triggers on speech - only on beep or extended silence
- Safety buffer ensures beep has fully completed
- Adaptive restart ensures consumer hears full message after beep
- Timeout prevents infinite waiting

**In production, you should:**

- Log all decision events for compliance auditing
- Record trigger timestamps, restarts, and final effective playback time
- Retain logs for dispute resolution

Example log format:
```
[DECISION] PLAY at 11.50s (trigger=silence)
[RESTART] BEEP at 15.10s - restart at 15.50s
[FINAL] effective_playback=15.50s, restarts=1, trigger=beep
```

## Edge Cases

| Scenario | System Behavior |
|----------|-----------------|
| **No beep** | Triggers on silence detection (requires 1s+ silence) |
| **Beep after playback starts** | Restarts message from beginning |
| **Multiple beeps** | Restarts on each beep (restart_count increments) |
| **Long greeting (>30s)** | Continues monitoring; timeout at 60s |
| **Background noise** | May miss beep; relies on silence trigger |
| **Intermittent silence** | Resets counter; requires continuous silence |

For production, these edge cases should be:
- Logged for analysis
- Tuned per carrier/voicemail system
- Handled conservatively (prefer false negative over false positive)

## Dual Detection Strategy

The system uses a conservative dual-detection approach:

### With Beep (Fast Path)
- Beeps must exceed an absolute energy threshold of 0.40 (very loud signals only)
- Only obvious, unmistakable beeps trigger immediate playback
- This avoids false positives from speech transients or background noise

### Without Beep (Fallback Path)
- Falls back to silence detection with a 1-second threshold
- Requires continuous silence after speech has been detected
- More reliable but slightly slower than beep detection

**Why this is intentionally conservative:**

The beep detector is tuned to have very few false positives at the cost of potentially missing some quieter beeps. This is by design - per the "fail late, never early" principle, it's better to fall back to silence detection than to accidentally trigger on speech. The silence detector will catch all cases where the beep detector doesn't fire.

## Beep Detection Limitations

The heuristic beep detector has known limitations:

- **No frequency analysis** - Real beeps are 400-1000Hz; we only check energy
- **High threshold** - Requires energy > 0.40, may miss quieter beeps
- **Calibration dependency** - Baseline requires clean audio in first 500ms

For production, consider:
- Adding FFT-based frequency detection
- Training a small ML classifier on labeled beep samples
- Carrier-specific tuning

## API Reference

### `stream_audio_realtime(wav_path, sample_rate=16000, chunk_duration_ms=100)`

Generator yielding `(audio_chunk, start_time, end_time)` tuples with real-time simulation.

### `SilenceDetector`

```python
detector = SilenceDetector(
    silence_threshold_ms=1000,
    on_silence_detected=lambda ts, dur: print(f"Silence at {ts}")
)
detector.process_chunk(audio, start, end)  # Returns True if silent
```

### `BeepDetector`

```python
detector = BeepDetector(
    min_beep_duration_ms=100,
    max_beep_duration_ms=300,
    on_beep_detected=lambda ts: print(f"Beep at {ts}")
)
detector.process_chunk(audio, start, end)  # Returns True if beep detected
```

### `VoicemailDropDecisionEngine`

```python
engine = VoicemailDropDecisionEngine(
    safety_buffer_ms=400,
    post_playback_monitor_s=6.0,
    post_beep_monitor_s=1.0,
    on_play_decision=lambda ts, src: print(f"Play at {ts}")
)
engine.register_beep(timestamp)
engine.register_silence(timestamp, duration)
result = engine.evaluate(current_time)  # Returns (play_at, source) or None

# After processing:
result = engine.get_final_result()
# {
#     "initial_trigger": 11.5,
#     "effective_playback": 15.5,
#     "restarts": 1,
#     "trigger_source": "beep"
# }
```

## License

MIT
