"""Audio-driven GLSL playground. Save a shader to reload; errors keep the last good frame."""

import argparse
import logging
import math
from pathlib import Path
import re
import sys
import time

import glfw
import moderngl

from audio_input import AudioInput
from audio_meter import positive_number

ROOT = Path(__file__).resolve().parent
SHADERS = ROOT / "shaders"
LOGGER = logging.getLogger("shaders")


def fragment_source(path):
    """Wrap a Shadertoy Image tab, leaving standalone GLSL programs intact."""
    source = path.read_text(encoding="utf-8-sig")
    code = re.sub(r"//[^\n]*|/\*.*?\*/", " ", source, flags=re.S)
    if re.search(r"\bvoid\s+main\s*\(", code) or not re.search(r"\bvoid\s+mainImage\s*\(", code):
        return source

    return """#version 330 core
uniform vec3 iResolution;
uniform float iTime;
uniform float iVolume;
uniform float iPeak;
out vec4 buoyColor;
#line 1
""" + source + """
void main() {
    mainImage(buoyColor, gl_FragCoord.xy);
}
"""


class ShaderProgram:
    """Replace GPU objects only after the candidate compiles and links."""

    def __init__(self, context, vertex_path):
        self.context = context
        self.vertex_path = vertex_path
        self.path = None
        self.program = self.vao = None
        self.signature = None
        self.error = False

    def file_signature(self):
        result = []
        for path in (self.vertex_path, self.path):
            try:
                stat = path.stat()
                result.append((stat.st_mtime_ns, stat.st_size))
            except OSError:
                result.append(None)
        return tuple(result)

    def load(self, path):
        self.path = path
        self.signature = self.file_signature()
        candidate = None
        try:
            candidate = self.context.program(
                vertex_shader=self.vertex_path.read_text(encoding="utf-8-sig"),
                fragment_shader=fragment_source(path),
            )
            vao = self.context.vertex_array(candidate, [])
        except (OSError, UnicodeError, moderngl.Error) as error:
            if candidate is not None:
                candidate.release()
            self.error = True
            LOGGER.error("Shader reload failed: %s\nVertex: %s\n%s\nKeeping the last working shader.",
                         path, self.vertex_path, error)
            return False
        self.release()
        self.program, self.vao = candidate, vao
        self.error = False
        print(f"Shader loaded: {path}", flush=True)
        return True

    def reload_if_changed(self):
        if self.file_signature() != self.signature:
            self.load(self.path)

    def render(self, width, height, elapsed, volume, peak):
        if self.program is None:
            self.context.clear(0.957, 0.941, 0.906)
            return
        for name, value in (("iResolution", (float(width), float(height), 1.0)),
                            ("iTime", elapsed), ("iVolume", volume), ("iPeak", peak),
                            ("u_resolution", (float(width), float(height))),
                            ("u_time", elapsed), ("u_volume", volume), ("u_peak", peak)):
            uniform = self.program.get(name, None)
            if uniform is not None:
                uniform.value = value
        self.vao.render(mode=moderngl.TRIANGLES, vertices=3)

    def release(self):
        if self.vao is not None:
            self.vao.release()
        if self.program is not None:
            self.program.release()
        self.program = self.vao = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gain", type=positive_number, default=60.0)
    parser.add_argument("--shader", type=Path, help="initial fragment shader (default: 01_orb.frag)")
    parser.add_argument("--seconds", type=positive_number, help="optional automatic exit for testing")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(ROOT / "shader-errors.log", encoding="utf-8", delay=True)])
    glfw.set_error_callback(lambda code, message: LOGGER.error("GLFW %s: %s", code, message))
    if not glfw.init():
        return 1
    window = context = shader = audio = None
    try:
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
        window = glfw.create_window(800, 650, "Sound Buoy / GLSL", None, None)
        if not window:
            raise RuntimeError("Could not create an OpenGL 3.3 window")
        glfw.make_context_current(window)
        glfw.swap_interval(1)
        context = moderngl.create_context(require=330)
        print(f"OpenGL {context.info['GL_VERSION']} / {context.info['GL_RENDERER']}", flush=True)
        print("1/2 or Tab: switch | R: reload | Up/Down: sensitivity | Space: freeze | Esc: close", flush=True)
        print(f"Edit shaders in {SHADERS}; saves reload automatically.", flush=True)
        print(f"Compiler errors: terminal and {ROOT / 'shader-errors.log'}", flush=True)
        shader = ShaderProgram(context, SHADERS / "fullscreen.vert")
        shader.load(args.shader.resolve() if args.shader else SHADERS / "01_orb.frag")
        audio = AudioInput()
        paused = False
        gain = args.gain
        level = peak = elapsed = 0.0

        def on_key(window, key, scancode, action, mods):
            nonlocal paused, gain
            if action not in (glfw.PRESS, glfw.REPEAT):
                return
            if key == glfw.KEY_ESCAPE:
                glfw.set_window_should_close(window, True)
            elif key in (glfw.KEY_UP, glfw.KEY_DOWN):
                gain = max(0.1, min(1000.0, gain * (1.15 if key == glfw.KEY_UP else 1 / 1.15)))
            elif action == glfw.PRESS:
                if key == glfw.KEY_SPACE:
                    paused = not paused
                elif key == glfw.KEY_R:
                    shader.load(shader.path)
                else:
                    paths = sorted(SHADERS.glob("*.frag"))
                    if paths and key == glfw.KEY_TAB:
                        index = (paths.index(shader.path) + 1) % len(paths) if shader.path in paths else 0
                        shader.load(paths[index])
                    elif glfw.KEY_1 <= key <= glfw.KEY_9 and key - glfw.KEY_1 < len(paths):
                        shader.load(paths[key - glfw.KEY_1])

        glfw.set_key_callback(window, on_key)
        begin = last = last_watch = last_title = time.monotonic()
        while not glfw.window_should_close(window):
            glfw.poll_events()
            now = time.monotonic()
            dt = min(0.2, now - last)
            last = now
            if args.seconds and now - begin >= args.seconds:
                break
            if now - last_watch >= 0.25:
                shader.reload_if_changed()
                last_watch = now
            state = audio.snapshot()
            fresh = now - state["updated"] < 0.4
            rms = state["rms"] if fresh else 0.0
            if not paused:
                elapsed += dt
                target = min(1.0, rms * gain)
                tau = 0.045 if target > level else 0.18
                level += (target - level) * (1.0 - math.exp(-dt / tau))
                peak = min(1.0, state["peak"] * gain) if fresh else 0.0
            if now - last_title >= 0.25:
                status = ("SHADER ERROR - see terminal" if shader.error else
                          "AUDIO ERROR - see terminal" if state["error"] else
                          "FROZEN" if paused else "LIVE" if rms > 1e-7 else "SILENT")
                glfw.set_window_title(window, f"Sound Buoy / {shader.path.name} / {status} / "
                                      f"volume {level:.2f} / gain {gain:.0f} / R reload, Tab switch")
                last_title = now
            width, height = glfw.get_framebuffer_size(window)
            if width and height:
                context.viewport = (0, 0, width, height)
                shader.render(width, height, elapsed, level, peak)
                glfw.swap_buffers(window)
            else:
                glfw.wait_events_timeout(0.1)
        return 0
    except (Exception, KeyboardInterrupt) as error:
        LOGGER.error("Visualizer stopped: %s", error)
        return 1
    finally:
        if audio is not None:
            audio.stop()
            if not audio.stopped.wait(timeout=3):
                LOGGER.error("Audio reader did not stop within three seconds")
        if shader is not None:
            shader.release()
        if context is not None:
            context.release()
        if window is not None:
            glfw.destroy_window(window)
        glfw.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
