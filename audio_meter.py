"""Short system-output capture probe; no microphone capture or audio files."""

import argparse
import math
import queue
import sys
import threading
import time


def positive_number(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=positive_number, default=15.0)
    parser.add_argument("--gain", type=positive_number, default=4.0,
                        help="visual gain for the bar only (default: 4)")
    parser.add_argument("--test-tone", action="store_true",
                        help="Windows only: play a quiet, one-second diagnostic tone")
    args = parser.parse_args()
    if args.test_tone and sys.platform != "win32":
        parser.error("--test-tone is only supported on Windows")

    try:
        import numpy as np
        from importlib.metadata import version
        from pysysaudio import SystemAudioRecorder
    except ImportError as error:
        print(f"Missing dependency: {error}. Install requirements.txt.", file=sys.stderr)
        return 1

    readings = queue.Queue()
    recorder = SystemAudioRecorder(
        sample_rate=48000, channels=2, format="numpy", dtype="float32"
    )

    def read_audio():
        try:
            for samples in recorder.stream():
                if not samples.size:
                    continue
                rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
                peak = float(np.max(np.abs(samples)))
                readings.put((rms, peak, len(samples)))
        except Exception as error:
            readings.put(error)

    print(f"pysysaudio {version('pysysaudio')} on {sys.platform}", flush=True)
    print(f"Listening to default system output for {args.seconds:g}s; "
          "no audio file is saved. Ctrl+C stops early.", flush=True)
    chunks = frames = nonzero_chunks = 0
    max_rms = max_peak = level = 0.0
    reader = None
    tone = None
    started = False
    interrupted = False
    error = None
    begin = time.monotonic()
    last_display = begin
    try:
        recorder.start_recording()
        started = True
        reader = threading.Thread(target=read_audio, daemon=True)
        reader.start()
        if args.test_tone:
            import io
            import wave
            import winsound

            # Generated PCM stays in memory; it is never saved as a file.
            samples = np.arange(48000, dtype=np.float64) / 48000
            envelope = np.minimum(1.0, np.minimum(samples, 1.0 - samples) / 0.02)
            pcm = (0.03 * envelope * np.sin(2 * np.pi * 440 * samples) * 32767).astype("<i2")
            wav_bytes = io.BytesIO()
            with wave.open(wav_bytes, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(48000)
                wav.writeframes(pcm.tobytes())
            print("Playing a quiet one-second 440 Hz test tone.", flush=True)

            def play_tone():
                try:
                    winsound.PlaySound(wav_bytes.getvalue(), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
                except Exception as caught:
                    readings.put(caught)

            tone = threading.Thread(target=play_tone, daemon=True)
            tone.start()
        begin = time.monotonic()
        deadline = begin + args.seconds
        while time.monotonic() < deadline:
            try:
                reading = readings.get(timeout=min(0.1, max(0.001, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if isinstance(reading, Exception):
                raise reading
            rms, peak, count = reading
            if not math.isfinite(rms) or not math.isfinite(peak):
                raise ValueError("Audio stream returned non-finite samples")
            chunks += 1
            frames += count
            nonzero_chunks += peak > 1e-7
            max_rms = max(max_rms, rms)
            max_peak = max(max_peak, peak)
            now = time.monotonic()
            if now - last_display >= 0.1:
                target = min(1.0, rms * args.gain)
                level += (target - level) * (1 - math.exp(-(now - last_display) / 0.08))
                filled = round(level * 30)
                bar = "#" * filled + "-" * (30 - filled)
                dbfs = 20 * math.log10(max(rms, 1e-10))
                print(f"\r[{bar}] RMS {rms:.5f}  {dbfs:6.1f} dBFS  "
                      f"peak {peak:.5f}  {now - begin:4.1f}s", end="", flush=True)
                last_display = now
    except KeyboardInterrupt:
        interrupted = True
    except Exception as caught:
        error = caught
    finally:
        if started:
            try:
                recorder.stop_recording()
            except Exception as caught:
                error = error or caught
        if reader is not None:
            reader.join(timeout=2)
            if reader.is_alive():
                error = error or RuntimeError("Audio reader did not stop within two seconds")
        if tone is not None:
            tone.join(timeout=2)
        print()

    print(f"Processed: {chunks} chunks, {frames} frames; "
          f"nonzero chunks: {nonzero_chunks}; dropped frames: {recorder.dropped_frames}")
    print(f"Maximum RMS: {max_rms:.6f}; maximum peak: {max_peak:.6f}")
    if error is not None:
        print(f"CAPTURE ERROR: {error}", file=sys.stderr)
        return 1
    if interrupted:
        print("Stopped by user.")
        return 130
    if not nonzero_chunks:
        print("NO SIGNAL: play music through the default output device and retry.")
        return 2
    print("SIGNAL DETECTED: system-output samples are available for shader input.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
