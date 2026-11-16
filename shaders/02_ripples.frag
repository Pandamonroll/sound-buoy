#version 330 core

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_volume;
out vec4 frag_color;

void main() {
    vec2 p = (2.0 * gl_FragCoord.xy - u_resolution) / min(u_resolution.x, u_resolution.y);
    float radius = length(p);
    float waves = 0.5 + 0.5 * cos(radius * 28.0 - u_time * 1.8 - u_volume * 8.0);
    float rings = pow(waves, 10.0) * exp(-radius * 1.6);
    vec3 paper = vec3(0.957, 0.941, 0.906);
    vec3 teal = vec3(0.137, 0.494, 0.475);
    float strength = rings * (0.16 + 0.84 * u_volume);
    frag_color = vec4(mix(paper, teal, strength), 1.0);
}
