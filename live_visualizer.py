"""A small desktop canvas driven by real system-output audio levels."""

import math
import threading
import time
import tkinter as tk
from collections import deque

from audio_input import AudioInput


class SoundBuoy:
    PAPER = "#f4f0e7"
    INK = "#183b40"
    MUTED = "#6b7e79"
    GRID = "#e3dfd4"
    CORAL = "#da643f"
    TEAL = "#237e79"

    def __init__(self, root):
        self.root = root
        self.root.title("Sound Buoy - live music visualizer")
        self.root.geometry("680x640")
        self.root.minsize(540, 550)
        self.root.configure(bg=self.PAPER)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Escape>", lambda event: self.close())
        self.root.bind("<space>", lambda event: self.freeze())
        self.closing = self.frozen = False
        self.level = 0.0
        self.history = deque([0.0] * 180, maxlen=180)
        self.last_tick = time.monotonic()
        self.last_history = 0.0
        self.gain = tk.DoubleVar(value=25)
        self.status = tk.StringVar(value="Starting audio capture...")

        header = tk.Frame(root, bg=self.PAPER)
        header.pack(fill="x", padx=30, pady=(24, 0))
        tk.Label(header, text="SOUND BUOY", font=("Consolas", 11),
                 fg=self.TEAL, bg=self.PAPER).pack(anchor="w")
        tk.Label(header, text="A little motion from your music.", font=("Georgia", 22),
                 fg=self.INK, bg=self.PAPER).pack(anchor="w", pady=(6, 0))
        tk.Label(header, textvariable=self.status, font=("Consolas", 10),
                 fg=self.MUTED, bg=self.PAPER, wraplength=580, justify="left").pack(anchor="w", pady=(8, 0))

        self.canvas = tk.Canvas(root, bg=self.PAPER, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=24, pady=12)
        footer = tk.Frame(root, bg=self.PAPER)
        footer.pack(fill="x", padx=30, pady=(0, 18))
        tk.Label(footer, text="SENSITIVITY", font=("Consolas", 10),
                 bg=self.PAPER, fg=self.MUTED).grid(row=0, column=0, sticky="w")
        slider = tk.Scale(footer, variable=self.gain, from_=1, to=100,
                          orient="horizontal", bg=self.PAPER, fg=self.INK,
                          troughcolor=self.GRID, highlightthickness=0,
                          activebackground=self.TEAL, font=("Consolas", 10))
        slider.grid(row=0, column=1, sticky="ew", padx=12)
        self.freeze_button = tk.Button(footer, text="Freeze visuals", command=self.freeze,
                                      bg=self.PAPER, fg=self.INK, relief="flat",
                                      font=("Consolas", 10), padx=12, pady=6)
        self.freeze_button.grid(row=0, column=2)
        tk.Button(footer, text="Close", command=self.close, bg=self.INK,
                  fg=self.PAPER, relief="flat", font=("Consolas", 10),
                  padx=16, pady=6).grid(row=0, column=3, padx=(8, 0))
        footer.columnconfigure(1, weight=1)
        tk.Label(footer, text="System output only / no audio saved / Esc to close",
                 font=("Consolas", 9), fg=self.MUTED, bg=self.PAPER).grid(
                     row=1, column=0, columnspan=4, sticky="w", pady=(12, 0))
        self.audio = AudioInput()
        self.tick()

    def freeze(self):
        if self.closing:
            return
        self.frozen = not self.frozen
        self.freeze_button.configure(text="Resume visuals" if self.frozen else "Freeze visuals")

    def tick(self):
        if self.closing:
            return
        now = time.monotonic()
        dt = min(0.2, now - self.last_tick)
        self.last_tick = now
        state = self.audio.snapshot()
        fresh = now - state["updated"] < 0.4
        rms = state["rms"] if fresh else 0.0
        peak = state["peak"] if fresh else 0.0
        if state["error"]:
            self.status.set("Capture error: " + state["error"])
        elif self.frozen:
            self.status.set("Visuals frozen / audio capture still active")
        elif peak > 1e-7:
            self.status.set("LIVE / responding to your system audio")
        elif state["chunks"]:
            self.status.set("SILENT / play music through your default output")
        else:
            self.status.set(state["status"])
        if not self.frozen:
            target = min(1.0, rms * self.gain.get())
            tau = 0.045 if target > self.level else 0.18
            self.level += (target - self.level) * (1 - math.exp(-dt / tau))
            if now - self.last_history >= 1 / 30:
                self.history.append(self.level)
                self.last_history = now
            self.draw(rms, peak)
        self.root.after(33, self.tick)

    def draw(self, rms, peak):
        c = self.canvas
        c.delete("all")
        width, height = c.winfo_width(), c.winfo_height()
        if width < 10 or height < 10:
            return
        cx, cy = width / 2, (height - 80) / 2
        limit = max(30, min(width * 0.3, (height - 110) * 0.47))
        for x in range(16, width, 24):
            for y in range(12, height - 60, 24):
                c.create_oval(x, y, x + 1, y + 1, fill=self.GRID, outline="")
        c.create_line(cx - limit - 22, cy, cx + limit + 22, cy, fill=self.GRID)
        c.create_line(cx, cy - limit - 22, cx, cy + limit + 22, fill=self.GRID)
        for fraction in (0.5, 0.75, 1.0):
            radius = limit * fraction
            c.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                          outline=self.GRID, dash=(2, 5))
        radius = limit * (0.22 + 0.6 * self.level)
        for offset in (12, 24):
            ring = radius + offset * (0.25 + self.level)
            c.create_oval(cx - ring, cy - ring, cx + ring, cy + ring,
                          outline=self.CORAL, width=1)
        c.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                      fill=self.CORAL, outline="")
        c.create_text(cx, cy, text=f"{self.level:.2f}", fill=self.PAPER,
                      font=("Consolas", 14, "bold"))
        db = 20 * math.log10(max(rms, 1e-10))
        db_text = f"{db:.1f} dBFS" if rms > 1e-10 else "-inf dBFS"
        c.create_text(12, height - 85, anchor="w", text=f"RMS {rms:.5f}  /  {db_text}",
                      fill=self.INK, font=("Consolas", 10))
        c.create_text(width - 12, height - 85, anchor="e", text=f"PEAK {peak:.5f}",
                      fill=self.MUTED, font=("Consolas", 10))
        points = []
        for index, value in enumerate(self.history):
            points.extend((12 + index * (width - 24) / (len(self.history) - 1),
                           height - 15 - value * 52))
        c.create_line(12, height - 15, width - 12, height - 15, fill=self.GRID)
        c.create_line(*points, fill=self.TEAL, width=2)
        c.create_text(12, height - 2, anchor="sw", text="LAST 6 SECONDS",
                      fill=self.MUTED, font=("Consolas", 8))

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.status.set("Stopping audio capture...")
        threading.Thread(target=self.audio.stop, daemon=True).start()
        self.wait_for_stop()

    def wait_for_stop(self):
        if self.audio.stopped.is_set():
            self.root.destroy()
        else:
            self.root.after(50, self.wait_for_stop)


if __name__ == "__main__":
    root = tk.Tk()
    SoundBuoy(root)
    root.mainloop()
