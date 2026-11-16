"""Shared threaded system-output capture for the desktop visualizers."""

import math
import threading
import time

import numpy as np
from pysysaudio import SystemAudioRecorder


class AudioInput:
    def __init__(self):
        self.lock = threading.Lock()
        self.control = threading.Lock()
        self.stopping = threading.Event()
        self.stopped = threading.Event()
        self.recorder = SystemAudioRecorder(format="numpy", dtype="float32")
        self.started = False
        self.state = dict(rms=0.0, peak=0.0, updated=0.0, chunks=0,
                          status="Starting audio capture...", error=None)
        threading.Thread(target=self.run, daemon=True).start()

    def snapshot(self):
        with self.lock:
            return self.state.copy()

    def run(self):
        try:
            with self.control:
                if self.stopping.is_set():
                    return
                self.recorder.start_recording()
                self.started = True
            with self.lock:
                self.state["status"] = "Listening to default system output"
            reported_signal = False
            for samples in self.recorder.stream():
                if self.stopping.is_set():
                    break
                if not samples.size:
                    continue
                rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
                peak = float(np.max(np.abs(samples)))
                if not math.isfinite(rms) or not math.isfinite(peak):
                    raise ValueError("Audio stream contains non-finite samples")
                with self.lock:
                    self.state.update(rms=rms, peak=peak, updated=time.monotonic(),
                                      chunks=self.state["chunks"] + 1)
                if peak > 1e-7 and not reported_signal:
                    print(f"Live signal detected: RMS={rms:.6f}, peak={peak:.6f}", flush=True)
                    reported_signal = True
        except Exception as error:
            with self.lock:
                self.state["error"] = str(error)
            print(f"Audio error: {error}", flush=True)
        finally:
            self.stop()
            self.stopped.set()

    def stop(self):
        self.stopping.set()
        with self.control:
            if self.started:
                try:
                    self.recorder.stop_recording()
                    print(f"Capture stopped. Dropped frames: {self.recorder.dropped_frames}", flush=True)
                except Exception as error:
                    with self.lock:
                        self.state["error"] = str(error)
                    print(f"Stop error: {error}", flush=True)
                finally:
                    self.started = False
