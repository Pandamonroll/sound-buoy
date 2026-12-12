void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = (2.0 * fragCoord - iResolution.xy) / min(iResolution.x, iResolution.y);
    float distance_from_center = length(p);
    float radius = 0.22 + 0.48 * iVolume;
    float edge = fwidth(distance_from_center);
    float circle = 1.0 - smoothstep(radius - edge, radius + edge, distance_from_center);

    vec3 paper = vec3(0.957, 0.941, 0.906);
    vec3 coral = vec3(0.855, 0.392, 0.247);
    fragColor = vec4(mix(paper, coral, circle), 1.0);
}
