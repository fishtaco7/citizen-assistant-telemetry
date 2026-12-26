"""Connection to the game's own telemetry service (gRPC on this PC).

Star Citizen 5.0 hosts it; see proto/ for CIG's schema. It is off until the
player turns on Options > Comms, FOIP, VR & Head Tracking > Game Telemetry.
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import grpc
from google.protobuf.json_format import MessageToDict

from .pb import api_pb2

SERVICE = "/sc.game.telemetry.v1.GameTelemetryService/"
RETRY_SECONDS = 3.0

RESULTS = {1: "ok", 2: "Not available in this game version",
           3: "Not available right now", 4: "Too fast, try again",
           5: "The game could not do that", 6: "Cannot be held",
           7: "Blocked by the game right now"}


def to_dict(message) -> dict:
    return MessageToDict(message, preserving_proto_field_name=True,
                         always_print_fields_with_no_presence=True)


class TelemetryClient:
    """Keeps the newest frame in ``frame``; reconnects by itself.

    ``status`` is one of: off, connecting, live, passphrase, waiting.
    """

    def __init__(self, address: str, passphrase: str):
        self.address = address
        self.passphrase = passphrase
        self.status = "off"
        self.frame: dict = {}
        self.events: list[str] = []
        self.contract: dict = {}
        self.actions: dict[str, bool] = {}      # name -> holdable
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._channel = None
        self._pool = ThreadPoolExecutor(1, thread_name_prefix="game-action")

    # ------------------------------------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="telemetry")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        channel = self._channel
        if channel is not None:
            channel.close()
        if self._thread is not None:
            self._thread.join(3.0)
        self._pool.shutdown(wait=False, cancel_futures=True)
        self.status = "off"

    def take_events(self) -> list[str]:
        with self._lock:
            events, self.events = self.events, []
        return events

    # ------------------------------------------------------------------
    @property
    def _metadata(self):
        return (("authorization", f"Bearer {self.passphrase}"),)

    def _call(self, name: str, request, reply, timeout: float = 4.0):
        channel = self._channel
        if channel is None:
            raise ConnectionError("Not connected to the game")
        call = channel.unary_unary(
            SERVICE + name,
            request_serializer=type(request).SerializeToString,
            response_deserializer=reply.FromString)
        return call(request, metadata=self._metadata, timeout=timeout)

    def _run(self) -> None:
        while not self._stop.is_set():
            if not self.passphrase:
                self.status = "passphrase"
                self._stop.wait(RETRY_SECONDS)
                continue
            self.status = "connecting"
            self._channel = grpc.insecure_channel(self.address)
            try:
                self._stream()
                self.status = "waiting"
            except grpc.RpcError as exc:
                self.status = ("passphrase" if exc.code()
                               == grpc.StatusCode.UNAUTHENTICATED
                               else "waiting")
            except ValueError:              # channel closed by stop()
                self.status = "waiting"
            finally:
                self._channel.close()
                self._channel = None
                self.frame = {}
                self.actions = {}
                self.contract = {}
            self._stop.wait(RETRY_SECONDS)

    def _stream(self) -> None:
        call = self._channel.unary_stream(
            SERVICE + "TelemetryStream",
            request_serializer=(
                api_pb2.TelemetryStreamRequest.SerializeToString),
            response_deserializer=api_pb2.TelemetryStreamResponse.FromString)
        frames = 0
        for reply in call(api_pb2.TelemetryStreamRequest(),
                          metadata=self._metadata):
            self.status = "live"
            frame = to_dict(reply)
            tracked = (frame.get("actor", {}).get("state", {})
                       .get("tracked_contract"))
            if tracked is None:
                self.contract = {}
            elif "details" in tracked:      # only sent when something changed
                self.contract = tracked["details"]
            new = [event.get("type", "")
                   for event in frame.get("events", {}).get("events", [])]
            with self._lock:
                self.events.extend(new)
                self.frame = frame
            # The list stays empty until the player is in the world.
            if not self.actions and frames % 100 == 0:
                self._pool.submit(self._load_actions)
            frames += 1

    def _load_actions(self) -> None:
        try:
            reply = self._call("ListTriggerableActions",
                               api_pb2.ListTriggerableActionsRequest(),
                               api_pb2.ListTriggerableActionsResponse)
            self.actions = {action.action_name: action.holdable
                            for action in reply.actions}
        except (grpc.RpcError, ConnectionError, ValueError):
            pass

    # ------------------------------------------------------------------
    def trigger(self, action: str, done, hold_ms: int = 0) -> None:
        """Send one game action; ``done(action, result)`` runs on a thread."""
        def work():
            request = api_pb2.TriggerGameActionRequest(action_name=action)
            if hold_ms:
                request.hold_ms = hold_ms
            try:
                reply = self._call("TriggerGameAction", request,
                                   api_pb2.TriggerGameActionResponse)
                result = RESULTS.get(reply.status, "The game did not answer")
            except grpc.RpcError as exc:
                result = ("Turn on Game Telemetry Actions in the game"
                          if exc.code() in (grpc.StatusCode.UNIMPLEMENTED,
                                            grpc.StatusCode.PERMISSION_DENIED)
                          else "The game did not answer")
            except (ConnectionError, ValueError):
                result = "Not connected to the game"
            done(action, result)
        self._pool.submit(work)
