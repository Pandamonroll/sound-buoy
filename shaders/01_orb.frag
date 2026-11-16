#version 330 core

uniform vec2 u_resolution;
uniform float u_volume;  // Smoothed RMS times sensitivity, clamped to 0..1.
out vec4 frag_color;

void main() {
    vec2 p = (2.0 * gl_FragCoord.xy - u_resolution) / min(u_resolution.x, u_resolution.y);
    float distance_from_center = length(p);
    float radius = 0.22 + 0.48 * u_volume;
    float edge = fwidth(distance_from_center);
    float circle = 1.0 - smoothstep(radius - edge, radius + edge, distance_from_center);

    vec3 paper = vec3(0.957, 0.941, 0.906);
    vec3 coral = vec3(0.855, 0.392, 0.247);
    frag_color = vec4(mix(paper, coral, circle), 1.0);
}
