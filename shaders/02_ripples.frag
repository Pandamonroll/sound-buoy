void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = (2.0 * fragCoord - iResolution.xy) / min(iResolution.x, iResolution.y);
    float radius = length(p);
    float waves = 0.5 + 0.5 * cos(radius * 28.0 - iTime * 1.8 - iVolume * 8.0);
    float rings = pow(waves, 10.0) * exp(-radius * 1.6);
    vec3 paper = vec3(0.957, 0.941, 0.906);
    vec3 teal = vec3(0.137, 0.494, 0.475);
    float strength = rings * (0.16 + 0.84 * iVolume);
    fragColor = vec4(mix(paper, teal, strength), 1.0);
}
