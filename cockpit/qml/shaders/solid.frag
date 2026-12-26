VARYING vec3 place;
VARYING vec4 paint;

float chance(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 43758.5); }

// How near the closest edge of the cell is, as a thin anti-aliased line.
float line(vec2 p, vec2 size, float wide) {
    vec2 e = (0.5 - abs(fract(p / size) - 0.5)) * size;
    vec2 soft = fwidth(p) + 0.001;
    vec2 near = 1.0 - smoothstep(vec2(wide), vec2(wide) + soft, e);
    // Far away a line is thinner than a pixel: let it fade.
    return max(near.x, near.y) * clamp(size.x * 0.12 / max(soft.x, soft.y), 0.0, 1.0);
}

void MAIN() {
    vec3 color = paint.rgb;
    float kind = paint.a * 5.0;
    vec3 n = normalize(NORMAL);
    float rim = pow(1.0 - clamp(dot(n, VIEW_VECTOR), 0.0, 1.0), 3.0);
    float rough = 0.42, metal = 0.25;
    vec3 glow = vec3(0.0);
    // Both sides alike, as on a real hull.
    vec2 p = vec2(abs(place.x) + panel.x * 0.31, place.z);
    if (kind < 1.5) {
        vec2 big = floor(p / panel);
        float pick = chance(big);
        vec2 cell = pick > 0.72 ? panel * vec2(0.5, 1.0) : pick > 0.5 ? panel * vec2(1.0, 0.5) : panel;
        float seams = seam * line(p, cell, panel.x * 0.006);
        float hatch = seam * step(0.90, chance(big + 7.0)) * step(0.5, fract(place.z / panel.y * 7.0));
        float shade = chance(floor(p / cell) + big);
        color *= 0.93 + 0.12 * shade * seam;
        color *= (1.0 - 0.55 * seams) * (1.0 - 0.30 * hatch);
        rough = 0.36 + 0.18 * shade;
        metal = kind < 0.5 ? 0.30 : 0.65;
        float burn = step(1.02 - worn * 0.8, chance(floor(place.xz / 5.0) + floor(place.y / 5.0)));
        color = mix(color, vec3(0.30, 0.02, 0.015), burn * worn);
        glow += burn * worn * vec3(0.5, 0.06, 0.02);
    } else if (kind < 2.5) {
        rough = 0.05; metal = 0.6;
        glow = glass.rgb * (0.05 + 0.75 * rim);
    } else if (kind < 3.5) {
        glow = mix(color, vec3(1.0), 0.35) * power * 3.0;
        color = vec3(0.02);
    } else if (kind < 4.5) {
        rough = 0.9; metal = 0.0;
        color *= 0.85 + 0.25 * step(0.5, fract(place.y * 0.45)) * step(0.5, fract((place.x + place.z) * 0.45));
    } else {
        rough = 0.5; metal = 0.1;
        glow = color * (0.18 + 0.55 * pulse);
    }
    BASE_COLOR = vec4(color, 1.0);
    ROUGHNESS = rough;
    METALNESS = metal;
    EMISSIVE_COLOR = glow + edge.rgb * rim * 0.45;
}
