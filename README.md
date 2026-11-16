# Sound Buoy

A small Python + GLSL playground that responds to the music playing on your
computer. Full sail ahead.

## Quick start on macOS

Clone this repository, open a terminal in its root directory, and run:

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -u shader_visualizer.py
```

Use Python 3.11 or later and macOS 14.2 or later. Play music, then grant
system-audio recording permission when prompted. Start with sensitivity 60;
increase it with the Up arrow if the circle barely moves. The macOS path is
implemented but has not yet been tested on a Mac.

If macOS asks which application to allow, it may identify the terminal or Python
launcher. You can check its access in System Settings > Privacy & Security >
Screen & System Audio Recording. Restart the script after granting access if
the first attempt did not capture audio.

## Quick start on Windows

From the cloned repository's root directory:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -u shader_visualizer.py
```

You can select another installed Python 3.11+ version with `py`. Neither platform
requires activation of the virtual environment or a virtual audio-routing driver.

## Requirements

- Python 3.11 or later.
- Windows 10 or later, or macOS 14.2 or later.
- On macOS, grant system-audio recording access when prompted.

The probe captures the default system output, not microphone or audio-interface
input channels. No virtual audio driver is required and no audio file is saved.
Play music through the default output device before starting.

## Audio capture probe

From the repository root, with the environment above:

```powershell
.\.venv\Scripts\python.exe audio_meter.py --seconds 15
```

If music produces only zeros, add `--test-tone --seconds 4` to play a quiet,
one-second 440 Hz tone through the Windows default output. This checks the capture
path with a known source; it does not prove capture of a separately routed music
player. The generated tone stays in memory.

On macOS, use `.venv/bin/python audio_meter.py --seconds 15`. To check capture
without rendering, start with this probe and look for `SIGNAL DETECTED`.

## Live desktop window

The optional original Tkinter meter can run from the repository root:

```powershell
.\.venv\Scripts\pythonw.exe live_visualizer.py
```

The coral orb grows with real RMS volume; the teal trail shows roughly the last
six seconds. Adjust sensitivity to suit playback volume. Silence settles the
orb back to its resting size. Freeze visuals (or Space) freezes the drawing but
keeps capture running; Close (or Escape) stops capture and exits. This Tkinter
canvas is a visible audio proof of concept, before the GLSL renderer.

On macOS, run `.venv/bin/python live_visualizer.py` from this directory using a
Python build that includes Tkinter. This GUI has not yet been verified on a Mac.

## GLSL playground

From the repository root, use `python.exe` to keep the console available for
shader compiler messages:

```powershell
.\.venv\Scripts\python.exe -u shader_visualizer.py
```

On macOS, run `.venv/bin/python shader_visualizer.py` from this directory.
ModernGL and GLFW are included in requirements.txt. The renderer requests an
OpenGL 3.3 core profile and uses framebuffer pixel dimensions for high-DPI screens.
The complete audio + rendering path still needs verification on a Mac.

- `1` / `2`: select the circle or ripple shader.
- `Tab`: cycle through all `.frag` files in `shaders/`, sorted by filename.
- Save a shader: automatically reload within about a quarter second.
- `R`: explicitly reload the selected fragment shader and shared vertex shader.
- `Up` / `Down`: increase / decrease sensitivity (default gain 60).
- `Space`: freeze the image and shader clock; audio capture continues.
- `Escape` or the window close button: stop capture and exit.

The window title reports the selected file, live/silent/error status, volume, and
sensitivity. Full compiler output goes to the console and `shader-errors.log`
beside the Python script. A bad edit keeps the last successfully linked shader
rendering. Fix and save the file to recover. A failed initial compilation leaves
a plain background and an error indicator until you repair the shader.

Start editing `shaders/01_orb.frag`: it is just a circle whose radius follows
`u_volume`. `02_ripples.frag` adds slowly traveling rings. Both are plain GLSL
330 files. `fullscreen.vert` draws a single full-window triangle.

Available uniforms (unused ones may be omitted):

| Uniform | GLSL type | Value |
| --- | --- | --- |
| `u_resolution` | `vec2` | Framebuffer width and height in pixels |
| `u_time` | `float` | Animation seconds, excluding paused time |
| `u_volume` | `float` | Smoothed RMS times sensitivity, clamped to 0..1 |
| `u_peak` | `float` | Current peak times sensitivity, clamped to 0..1 |

The circle rests at a small size during silence. The ripple shader also uses
`u_time`, so its rings drift gently even when quiet. No audio files are saved.

Run GPU checks (without audio capture):

```powershell
.\.venv\Scripts\python.exe verify_shaders.py
```

These check the volume-driven image, compile both shaders, deliberately break a
temporary shader to verify the working image survives, then repair it to test
automatic reload recovery. The compiler error during this test is intentional.

API references: [ModernGL programs](https://moderngl.readthedocs.io/en/stable/reference/context.html)
and [GLFW window contexts](https://www.glfw.org/docs/latest/window_guide.html).

## Terminal meter

RMS and peak are linear full-scale amplitudes. The bar uses a smoothed RMS with
visual gain (`--gain 4` by default); that gain does not affect captured audio.
The summary counts processed frames and reports queue drops from the library.
Only numerical levels are printed. Exit codes: 0 signal, 1 error, 2 no signal,
130 interrupted. The probe stops after the requested duration even with no audio.

For quiet playback, use `--gain 20` to make the bar easier to see without changing
the playback volume.

This uses [pysysaudio](https://github.com/scottjg/pysysaudio), whose native backends
are WASAPI loopback on Windows and Core Audio process taps on macOS. macOS support
must be checked on a Mac; a Windows result alone does not establish portability.

## Local verification

Windows, Python 3.13.3, pysysaudio 0.2.0, NumPy 2.5.5:

- A 15-second silent pass terminated normally with exit code 2 and no drops.
- The quiet test tone produced nonzero samples, then returned to silence.
- A separate 12-second pass without the test tone received changing system
  playback: 861 chunks, 581280 processed frames, 579 nonzero chunks, maximum RMS
  0.021823, maximum peak 0.068329, and zero dropped frames. Exit code 0.
- No captured audio was written to disk. macOS has not been tested.
- The Tkinter window was verified on the interactive Windows desktop, both at
  silence and with live audio. The orb and level history responded to playback,
  and sensitivity was adjusted interactively.
- The GLSL renderer ran on the AMD Radeon 780M with OpenGL 3.3. Both shaders
  rendered in the desktop window, and the `2` shortcut switched to ripples.
- GPU smoke checks passed: volume changes rendered pixels, both shaders compile,
  an invalid edit preserves the working image, and a repaired save reloads.
