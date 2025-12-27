"""Real-time audio streaming from WAV files."""

import time
from typing import Generator, Tuple

import numpy as np
import soundfile as sf
from scipy.signal import resample


TARGET_SAMPLE_RATE = 16000


def stream_audio_realtime(
    wav_path: str,
    chunk_duration_ms: int = 100
) -> Generator[Tuple[np.ndarray, float, float], None, None]:
    """Stream audio from WAV file in real-time, resampled to 16kHz."""
    with sf.SoundFile(wav_path) as audio_file:
        original_rate = audio_file.samplerate
        channels = audio_file.channels

        original_chunk_size = int(original_rate * chunk_duration_ms / 1000)
        target_chunk_size = int(TARGET_SAMPLE_RATE * chunk_duration_ms / 1000)

        chunk_index = 0

        while True:
            chunk = audio_file.read(original_chunk_size)

            if len(chunk) == 0:
                break

            if channels > 1:
                chunk = np.mean(chunk, axis=1)

            if original_rate != TARGET_SAMPLE_RATE:
                chunk = resample(chunk, target_chunk_size)

            start_time = chunk_index * chunk_duration_ms / 1000
            end_time = start_time + chunk_duration_ms / 1000

            time.sleep(chunk_duration_ms / 1000)

            yield chunk, start_time, end_time

            chunk_index += 1
