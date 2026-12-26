VARYING vec3 place;
VARYING vec4 paint;
VARYING vec3 corner;
VARYING vec3 facing;
VARYING vec3 at;
void MAIN() {
    place = VERTEX;
    paint = COLOR;
    corner = TANGENT;               // not a tangent: see edges() in solid.py
    facing = NORMAL_MATRIX * NORMAL;
    at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
