.pragma library
function num(v, d) {
    if (v === undefined || v === null || isNaN(v)) return "—"
    return Number(v).toLocaleString(Qt.locale("en_US"), "f", d || 0)
}
function pct(v) { return v === undefined || v === null ? "—" : Math.round(v * 100) + "%" }
function speed(v) {
    if (v === undefined) return ["—", "m/s"]
    return v >= 10000 ? [num(v / 1000, v < 1e6 ? 1 : 0), "km/s"] : [num(v), "m/s"]
}
function distance(m) {
    if (m === undefined) return "—"
    if (m >= 1e9) return num(m / 1e9, 1) + " Gm"
    if (m >= 1e6) return num(m / 1e6, 1) + " Mm"
    return m >= 10000 ? num(m / 1000, 1) + " km" : num(m) + " m"
}
function clock(s) {
    if (s === undefined || s < 0) return "—"
    s = Math.round(s)
    var h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = s % 60
    return (h ? h + ":" + (m < 10 ? "0" : "") : "") + m + ":" + (x < 10 ? "0" : "") + x
}
// "ACTOR_OPERATOR_MODE_MINING" with prefix "ACTOR_OPERATOR_MODE_" -> "MINING"
function word(v, prefix) {
    v = (v || "").replace(prefix, "").replace(/_/g, " ")
    return v === "UNSPECIFIED" ? "" : v
}
// The game leaves out numbers that are zero.
function share(g) { return g && g.max ? (g.current || 0) / g.max : 0 }
// What about your body needs you right now, as panel titles.
function critical(actor) {
    var v = (actor && actor.vitals) || {}, e = (actor && actor.environment) || {}, out = []
    var low = [["OXYGEN", v.oxygen], ["FOOD", v.hunger], ["WATER", v.thirst]]
    for (var i = 0; i < low.length; i++) if (low[i][1] && low[i][1].max && share(low[i][1]) < 0.25) out.push(low[i][0])
    var heat = v.body_temperature && v.body_temperature.current
    if (heat && (heat < 34 || heat > 40)) out.push("BODY")
    if (e.ambient_radiation_rate > 0.5) out.push("RADIATION")
    return out
}
function level(v) { return v < 0.25 ? "#e86a6a" : v < 0.5 ? "#ffb020" : "#3fcfae" }
function need(v) { return v < 0.5 ? "#e86a6a" : v < 0.95 ? "#ffb020" : "#5ed68a" }
// The ship's own warning lights, by what they stand for.
var SYSTEMS = { pwr: "POWER", wpn: "WEAPONS", thr: "THRUSTERS", shld: "SHIELDS", cool: "COOLING",
                qdrv: "QUANTUM DRIVE", radr: "RADAR", prox: "PROXIMITY", hit: "HIT", misl: "MISSILE" }
function lamp(v) {
    v = v || ""
    if (v.indexOf("MAJOR") >= 0) return "#e86a6a"
    if (v.indexOf("MINOR") >= 0) return "#ffb020"
    return v.indexOf("NOMINAL") >= 0 ? "#5ed68a" : "#3a4754"
}
