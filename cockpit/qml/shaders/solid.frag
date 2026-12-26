VARYING vec3 place;
VARYING vec4 paint;
VARYING vec3 corner;
VARYING vec3 facing;
VARYING vec3 at;

float chance(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 43758.5); }

// How near the closest edge of the cell is, as a thin anti-aliased line.
float line(vec2 p, vec2 size) {
    vec2 e = (0.5 - abs(fract(p / size) - 0.5)) * size;
    vec2 soft = fwidth(p) + 0.001;
    vec2 near = 1.0 - smoothstep(soft * 0.4, soft * 1.3, e);
    // Where cells are only pixels wide, let the lines fade.
    return max(near.x, near.y) * clamp(size.x * 0.1 / max(soft.x, soft.y), 0.0, 1.0);
}

void MAIN() {
    float kind = paint.a * 5.0;
    vec3 tint = paint.rgb;
    vec3 n = normalize(facing);
    float face = abs(dot(n, normalize(CAMERA_POSITION - at)));
    float rim = pow(1.0 - face, 2.2);
    vec3 far = corner / (fwidth(corner) + 0.00001);
    float edge = 1.0 - smoothstep(0.5, 1.6, min(far.x, min(far.y, far.z)));

    // Light from above keeps the form readable; the rest is glow.
    float body = 0.13 + 0.26 * clamp(n.y * 0.7 + 0.35, 0.0, 1.0) + 0.08 * face;
    float lines = 0.0;
    vec2 p = vec2(abs(place.x) + panel.x * 0.31, mix(place.z, place.y, upright));
    if (kind < 1.5) {
        vec2 big = floor(p / panel);
        float pick = chance(big);
        vec2 cell = pick > 0.72 ? panel * vec2(0.5, 1.0) : pick > 0.5 ? panel * vec2(1.0, 0.5) : panel;
        vec2 small = floor(p / (panel * 0.25));
        lines = seam * (0.42 * line(p, cell) + 0.20 * line(p, panel * 0.25) * step(0.62, chance(small + big)));
        body += seam * 0.09 * (chance(floor(p / cell) + big) - 0.4);
        body += seam * 0.16 * step(0.93, chance(small + 3.0));
        if (kind > 0.5) body *= 0.72;
        // Lost hull: patches that burn red and flicker out.
        float burn = step(1.02 - worn * 0.8, chance(floor(place.xz / 5.0) + floor(place.y / 5.0))) * worn;
        tint = mix(tint, vec3(1.0, 0.16, 0.10), min(1.0, burn * 1.6));
        body += burn * 0.35;
    } else if (kind < 2.5) {
        tint = glass.rgb;
        body = 0.30 + 0.5 * rim + 0.25 * smoothstep(0.75, 1.0, n.y);
    } else if (kind < 3.5) {
        tint = mix(tint, vec3(1.0), 0.55 * power);
        body = 0.35 + 0.65 * power; rim = 0.0;
    } else if (kind < 4.5) {
        // Cloth: a fine weave.
        lines = 0.10 * (0.5 + 0.5 * sin(place.y * 3.0)) * (0.5 + 0.5 * sin((place.x + place.z) * 3.0));
    } else {
        body = 0.34 + 0.34 * pulse + 0.15 * face;
    }
    // Scan lines, one every four pixels of the screen.
    float scan = 0.88 + 0.12 * sin(FRAGCOORD.y * 1.5708);
    float sweep = exp(-pow((at.y - low - fract(now * 0.16) * (high - low) * 1.5) / 5.0, 2.0));
    float light = (body + lines) * scan + 0.80 * rim + 0.60 * edge + 0.22 * sweep;
    vec3 color = tint * light + vec3(0.55) * max(0.0, light - 0.75) * (0.35 + edge);
    // Whatever is dark lets the ring behind it show.
    BASE_COLOR = vec4(0.0, 0.0, 0.0, clamp(0.55 + light * 0.6, 0.0, 1.0));
    SPECULAR_AMOUNT = 0.0;
    EMISSIVE_COLOR = min(color, vec3(1.0));
}
