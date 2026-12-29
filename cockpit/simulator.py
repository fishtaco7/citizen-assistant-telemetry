"""A stand-in for the game's telemetry service, for the demo and the tests.

It speaks the real protocol, so everything after the network is exercised.
"""
from __future__ import annotations

import json
import math
import time
from concurrent import futures
from pathlib import Path

import grpc

from .client import SERVICE
from .pb import api_pb2, types_pb2 as t

PASSPHRASE = "demo"
ACTIONS = json.loads((Path(__file__).with_name("data") / "actions.json")
                     .read_text(encoding="utf-8"))
SCENES = ("foot", "flight", "quantum", "landed", "mining")


class Simulator:
    def __init__(self, scene: str | None = None, port: int = 0):
        """``scene`` fixes one situation; None walks through all of them."""
        self.scene = scene
        self.sent: list[tuple[str, int]] = []
        self.on = {"weapons": True, "engines": True, "shields": True,
                   "lights": False, "gear": False, "gsafe": True,
                   "proximity": True, "coupled": True, "limiter": False,
                   "vtol": False,
                   "gravity": True, "esp": True, "nav": False,
                   "gimbals": True, "stagger": False, "power": True}
        self.warnings: dict[str, int] = {}      # annunciator -> its state
        self.doors_open = False
        self.vitals: dict[str, float] = {}     # to try out low levels
        self.surroundings = {}          # readings to show instead
        self._started = time.monotonic()
        self._sequence = 0
        self._server = grpc.server(futures.ThreadPoolExecutor(8))
        handlers = {
            "TelemetryStream": grpc.unary_stream_rpc_method_handler(
                self._stream, api_pb2.TelemetryStreamRequest.FromString,
                api_pb2.TelemetryStreamResponse.SerializeToString),
            "TriggerGameAction": grpc.unary_unary_rpc_method_handler(
                self._trigger, api_pb2.TriggerGameActionRequest.FromString,
                api_pb2.TriggerGameActionResponse.SerializeToString),
            "ListTriggerableActions": grpc.unary_unary_rpc_method_handler(
                self._list, api_pb2.ListTriggerableActionsRequest.FromString,
                api_pb2.ListTriggerableActionsResponse.SerializeToString)}
        self._server.add_generic_rpc_handlers(
            (grpc.method_handlers_generic_handler(
                SERVICE.strip("/"), handlers),))
        self.port = self._server.add_insecure_port(f"127.0.0.1:{port}")
        self.address = f"127.0.0.1:{self.port}"
        self._server.start()

    def stop(self) -> None:
        self._server.stop(0.2)

    # ------------------------------------------------------------------
    @staticmethod
    def _check(context) -> None:
        sent = dict(context.invocation_metadata()).get("authorization")
        if sent != f"Bearer {PASSPHRASE}":
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "passphrase")

    def _list(self, _request, context):
        self._check(context)
        return api_pb2.ListTriggerableActionsResponse(actions=[
            api_pb2.TriggerableAction(action_name=name,
                                      category=row["category"],
                                      holdable=row["holdable"])
            for name, row in ACTIONS.items()])

    def _trigger(self, request, context):
        self._check(context)
        name = request.action_name
        self.sent.append((name, request.hold_ms))
        if name not in ACTIONS:
            return api_pb2.TriggerGameActionResponse(status=2)
        if name in ("v_close_all_doors", "v_open_all_doors"):
            self.doors_open = name == "v_open_all_doors"
        if name == "toggleEquipHelmet":       # shows the low-level warnings
            self.vitals = ({} if self.vitals else
                           {"oxygen": 18, "thirst": 9})
        for key, word in (("weapons", "v_power_toggle_weapons"),
                          ("engines", "v_power_toggle_thrusters"),
                          ("shields", "v_power_toggle_shields"),
                          ("power", "v_power_toggle"), ("lights", "v_lights"),
                          ("gear", "v_toggle_landing_system"),
                          ("vtol", "v_vtol_toggle"),
                          ("gsafe", "v_ifcs_toggle_gforce_safety"),
                          ("proximity", "v_ifcs_proximity_assist_toggle"),
                          ("coupled", "v_ifcs_vector_decoupling_toggle"),
                          ("limiter", "v_ifcs_speed_limiter_toggle"),
                          ("gravity", "v_ifcs_gravity_compensation_toggle"),
                          ("esp", "v_ifcs_toggle_esp"),
                          ("nav", "v_master_mode_cycle"),
                          ("gimbals", "v_weapon_gimbals_state_toggle"),
                          ("stagger", "v_weapon_staggered_fire_toggle")):
            if name == word:
                self.on[key] = not self.on[key]
        return api_pb2.TriggerGameActionResponse(status=1)

    def _stream(self, _request, context):
        self._check(context)
        last = None
        while context.is_active():
            now = time.monotonic() - self._started
            scene = self.scene or SCENES[int(now / 12) % len(SCENES)]
            yield self._frame(scene, now, last)
            last = scene
            time.sleep(0.05)

    # ------------------------------------------------------------------
    def _frame(self, scene: str, now: float, last: str | None):
        self._sequence += 1
        wave = math.sin(now / 3)
        out = api_pb2.TelemetryStreamResponse()
        out.header.sequence = self._sequence
        out.header.game_time_unix_ms = int(time.time() * 1000)
        out.game.state = t.GAME_STATE_IN_GAME
        out.game.game_mode = "SC_Default"
        out.game.debug.fps = 88 + 4 * wave
        out.game.debug.network.ping_ms = 34 + 3 * wave
        out.game.debug.server.fps = 27.5
        self._actor(out.actor, scene, wave, last is None)
        if scene != last and last is not None:
            kind = (t.GameEvent.GAME_EVENT_TYPE_ACTOR_LEAVE_SEAT
                    if scene == "foot"
                    else t.GameEvent.GAME_EVENT_TYPE_ACTOR_ENTER_SEAT)
            out.events.events.add(type=kind)
        if scene != "foot":
            self._vehicle(out.vehicle.state, scene, wave, now)
            self._weapons(out.weapons)
        return out

    def _actor(self, actor, scene, wave, first) -> None:
        vitals = actor.vitals
        for name, value, top in (("health", 86, 100), ("oxygen", 97, 100),
                                 ("hunger", 71, 100), ("thirst", 38, 100),
                                 ("body_temperature", 36.8, 45)):
            value = self.vitals.get(name, value)
            gauge = getattr(vitals, name)
            gauge.current, gauge.max = value, top
        vitals.heart_rate = 92 + 6 * wave
        vitals.gravity, vitals.pressure = 0.98, 0.42
        actor.environment.external_temperature = -15.2 + wave
        actor.environment.ambient_radiation_rate = 0.01
        actor.environment.breathable_atmosphere = False
        for name, value in self.surroundings.items():
            setattr(actor.environment, name, value)
        state = actor.state
        state.player_name = "DemoPilot"
        state.uec_balance = 1_284_650
        for key, name in (("nyx", "Nyx"), ("nyx1", "Nyx I"),
                          ("west", "Western Expanse")):
            state.location.hierarchy.add(id=key, display_name=name)
        state.location.jurisdiction.display_name = "People's Alliance"
        state.tracked_contract.revision = 1
        if first:
            details = state.tracked_contract.details
            details.title = "Junior Haul: Ore for Levski"
            details.giver_name = "Covalex Independent Contractors"
            details.current_objective.text = "Deliver 3/5 boxes to Levski"
            details.objectives_completed, details.objectives_total = 1, 3
            details.ends_at_unix_ms = int((time.time() + 2700) * 1000)
        if scene == "foot":
            state.locomotion = t.ACTOR_LOCOMOTION_STATE_ON_FOOT
            return
        state.locomotion = t.ACTOR_LOCOMOTION_STATE_SEATED
        state.crew_role = t.ACTOR_CREW_ROLE_PILOT
        state.operator_mode = {
            "mining": t.ACTOR_OPERATOR_MODE_MINING,
            "quantum": t.ACTOR_OPERATOR_MODE_QUANTUM_NAVIGATION,
        }.get(scene, t.ACTOR_OPERATOR_MODE_FLIGHT)

    def _vehicle(self, state, scene, wave, now) -> None:
        on = self.on
        state.name = "MISC Prospector" if scene == "mining" else "Anvil Hornet F7C"
        state.manufacturer = ("Musashi Industrial & Starflight Concern"
                              if scene == "mining" else "Anvil Aerospace")
        state.type = t.VEHICLE_TYPE_SPACESHIP
        state.lights_enabled = on["lights"]
        state.health = 0.93
        state.doors.open_state = 1 if self.doors_open else 2
        state.doors.lock_state = 2
        for name in ("pwr", "wpn", "thr", "shld", "cool", "qdrv", "radr",
                     "prox", "hit", "misl"):
            setattr(state.annunciators, name, 1)
        for name, key in (("wpn", "weapons"), ("thr", "engines"),
                          ("shld", "shields"), ("pwr", "power")):
            if not on[key]:
                setattr(state.annunciators, name, 2)
        state.annunciators.cool = 4
        for name, value in self.warnings.items():
            setattr(state.annunciators, name, value)
        power = state.power
        power.powerplants, power.engines = on["power"], on["engines"]
        power.weapons = on["weapons"]
        power.shield_generators = power.shield_emitters = on["shields"]
        power.coolers = power.life_support = power.sensors = True
        state.shields.level = 0.82 if on["shields"] else 0
        state.shields.faces.extend([1.0, 0.64, 0.9, 0.74])
        state.master_mode.mode = 1 if on["nav"] or scene == "quantum" else 2
        state.master_mode.spooled = True
        flight = state.flight
        flight.state.gear = 3 if on["gear"] else 1
        flight.state.vtol = 3 if on["vtol"] else 1
        dials = flight.instruments
        fast = scene == "quantum"
        dials.speed = 60_000_000 if fast else 131 + 20 * wave
        dials.hydrogen_fuel, dials.quantum_fuel = 0.83, 0.57
        dials.g_meter.current, dials.g_meter.max = 1.9 + wave, 6.2
        dials.boost.reserves = 0.92
        if not fast:
            dials.altitude = 7452 + 90 * wave
            dials.radar_altitude = 612 + 80 * wave
        dials.vertical_speed_indicator = 28.5 * wave
        dials.heading = (271 + now * 2) % 360
        dials.atmospheric_density = 0.38
        for name, key in (("ifcs_coupled", "coupled"),
                          ("ifcs_g_safe", "gsafe"), ("ifcs_esp", "esp"),
                          ("ifcs_gravity_compensation", "gravity"),
                          ("ifcs_speed_limiter", "limiter"),
                          ("ifcs_proximity_assist", "proximity")):
            setting = getattr(flight.settings, name)
            setting.enabled, setting.active = True, on[key]
        travel = state.quantum_travel
        travel.state = t.QUANTUM_TRAVEL_STATE_IDLE
        if fast:
            travel.state = t.QUANTUM_TRAVEL_STATE_TRAVELING
            travel.spool_ratio = travel.calibration_ratio = 1
            travel.destination.display_name = "Levski"
            travel.eta_seconds = 74 - now % 60
            travel.remaining_distance_m = 4.4e9 * (1 - now % 60 / 74)
        if scene == "landed":
            flight.state.is_landed, flight.state.gear = True, 3
            state.health = 0.71
            dials.speed = dials.vertical_speed_indicator = 0
            dials.radar_altitude = 0
            dials.hydrogen_fuel, dials.quantum_fuel = 0.38, 0.97
            dials.g_meter.current = 1

    def _weapons(self, weapons) -> None:
        weapons.preset_name = "All Weapons"
        weapons.settings.gimbals_locked = self.on["gimbals"]
        weapons.settings.staggered_fire = self.on["stagger"]
        for index, name in enumerate(("CF-227 Badger Laser Repeater",
                                      "CF-227 Badger Laser Repeater",
                                      "M4A Laser Cannon")):
            weapons.weapons.add(name=name, is_powered=self.on["weapons"],
                                ready_to_fire=self.on["weapons"],
                                contained_in_preset=index < 2)
        weapons.countermeasures.add(type=1, amount=23)
        weapons.countermeasures.add(type=2, amount=5)
