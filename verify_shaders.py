"""GPU smoke checks for rendering, failed reload retention, and recovery; no audio capture."""

import tempfile
from pathlib import Path

import moderngl
import numpy as np

from shader_visualizer import SHADERS, ShaderProgram


def main():
    context = moderngl.create_standalone_context(require=330)
    framebuffer = context.simple_framebuffer((128, 128))
    framebuffer.use()
    context.viewport = (0, 0, 128, 128)
    shader = ShaderProgram(context, SHADERS / "fullscreen.vert")
    try:
        def pixels(volume):
            shader.render(128, 128, 0.5, volume, volume)
            return np.frombuffer(framebuffer.read(components=3), dtype=np.uint8).copy()

        assert shader.load(SHADERS / "01_orb.frag"), "Orb did not compile"
        quiet = pixels(0.0)
        loud = pixels(1.0)
        changed = np.count_nonzero(quiet != loud)
        assert changed > 1000, "iVolume did not change the rendered circle"
        print(f"PASS: iVolume changes {changed} color components.")

        for path in sorted(SHADERS.glob("*.frag")):
            assert shader.load(path), f"Could not compile {path.name}"
            assert np.ptp(pixels(0.5)) > 0, f"Blank image from {path.name}"
        print("PASS: all bundled shaders compile and render nonuniform images.")

        with tempfile.TemporaryDirectory(prefix="sound-buoy-shader-check-") as temp:
            path = Path(temp) / "reload.frag"
            path.write_text("""// void main() in a comment
void mainImage(out vec4 color, in vec2 pixel) {
    color = vec4(pixel.x / iResolution.x, iTime, iPeak * iResolution.z, 1.0);
}
""", encoding="utf-8")
            assert shader.load(path)
            assert np.allclose(pixels(1.0)[:3], [1, 128, 255], atol=1)
            path.write_text("""#version 330 core
uniform float u_volume;
out vec4 color;
void main() { color = vec4(u_volume); }
""", encoding="utf-8")
            assert shader.load(path)
            assert np.all(pixels(1.0) == 255)
            print("PASS: Image tabs and legacy GLSL both render.")

            path.write_text((SHADERS / "01_orb.frag").read_text(), encoding="utf-8")
            assert shader.load(path)
            before = pixels(0.5)
            old_program, old_vao = shader.program, shader.vao
            path.write_text("#version 330 core\nvoid main() { deliberate_compile_error; }\n", encoding="utf-8")
            print("Testing expected compiler failure:", flush=True)
            shader.reload_if_changed()
            assert shader.error, "Broken shader did not report an error"
            assert shader.program is old_program and shader.vao is old_vao
            assert np.array_equal(before, pixels(0.5)), "Failed reload changed the working image"
            print("PASS: failed reload preserves the working GPU program and image.")

            path.write_text((SHADERS / "02_ripples.frag").read_text(), encoding="utf-8")
            shader.reload_if_changed()
            assert not shader.error, "Repair did not clear error status"
            assert shader.program is not old_program
            assert not np.array_equal(before, pixels(0.5)), "Repair did not change the image"
            print("PASS: saving a repaired file automatically recovers.")
        assert context.error == "GL_NO_ERROR"
        print("All shader checks passed.")
    finally:
        shader.release()
        framebuffer.release()
        context.release()


if __name__ == "__main__":
    main()
