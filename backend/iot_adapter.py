"""Optional AWS IoT Core MQTT validation and simulation telemetry adapter."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from threading import Event, Lock
from uuid import UUID

from backend.cloud_config import CloudConfig, get_config


ROBOT_ID = re.compile(r"^R-[A-Za-z0-9-]{1,20}$")
STATUSES = {"IDLE", "NAVIGATING", "PICKING", "WAITING", "RETURNING", "CHARGING", "OFFLINE"}
COMMANDS = {"START_TASK", "PAUSE", "RESUME", "RETURN_TO_CHARGER", "STOP"}


class IoTError(RuntimeError):
    pass


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO-8601 string.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be valid ISO-8601.") from exc
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a timezone.")
    return parsed


def validate_telemetry(payload: dict, *, rows=14, cols=20) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Telemetry must be a JSON object.")
    robot_id = str(payload.get("robot_id", ""))
    if not ROBOT_ID.fullmatch(robot_id):
        raise ValueError("Unknown or malformed robot_id.")
    stamp = _timestamp(payload.get("timestamp"))
    position = payload.get("position")
    if (not isinstance(position, dict) or not isinstance(position.get("x"), int) or isinstance(position.get("x"), bool)
            or not isinstance(position.get("y"), int) or isinstance(position.get("y"), bool)):
        raise ValueError("position must contain integer x and y coordinates.")
    if not 0 <= position["x"] < cols or not 0 <= position["y"] < rows:
        raise ValueError("robot position is outside the configured warehouse grid.")
    battery = payload.get("battery_pct")
    if not isinstance(battery, (int, float)) or isinstance(battery, bool) or not 0 <= battery <= 100:
        raise ValueError("battery_pct must be between 0 and 100.")
    status = str(payload.get("status", ""))
    if status not in STATUSES:
        raise ValueError("robot status is not supported.")
    task = payload.get("current_task")
    if task is not None and (not isinstance(task, str) or len(task) > 128):
        raise ValueError("current_task must be a string no longer than 128 characters.")
    error = payload.get("error")
    if error is not None and (not isinstance(error, str) or len(error) > 256):
        raise ValueError("error must be a string no longer than 256 characters.")
    simulated = payload.get("simulated", False)
    if not isinstance(simulated, bool):
        raise ValueError("simulated must be a boolean.")
    return {"robot_id": robot_id, "timestamp": stamp.isoformat(), "position": dict(position),
            "status": status, "battery_pct": float(battery), "current_task": task,
            "error": error, "simulated": simulated}


def validate_command(payload: dict, *, now=None, max_age_seconds=300) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Command must be a JSON object.")
    try:
        command_id = str(UUID(str(payload.get("command_id"))))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("command_id must be a UUID.") from exc
    robot_id = str(payload.get("robot_id", ""))
    if not ROBOT_ID.fullmatch(robot_id):
        raise ValueError("Unknown or malformed robot_id.")
    command_type = str(payload.get("command_type", "")).upper()
    if command_type not in COMMANDS:
        raise ValueError("Unsupported robot command.")
    stamp = _timestamp(payload.get("timestamp"))
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Server clock must be timezone aware.")
    if abs((now - stamp.astimezone(timezone.utc)).total_seconds()) > max_age_seconds:
        raise ValueError("Command timestamp is outside the accepted freshness window.")
    params = payload.get("parameters", {})
    if not isinstance(params, dict) or len(json.dumps(params).encode()) > 2048:
        raise ValueError("Command parameters must be a small JSON object.")
    if command_type == "START_TASK" and (not isinstance(params.get("order_id"), int)
                                          or isinstance(params.get("order_id"), bool)
                                          or params.get("order_id") <= 0):
        raise ValueError("START_TASK requires an integer order_id parameter.")
    if command_type != "START_TASK" and params:
        raise ValueError(f"{command_type} does not accept parameters.")
    return {"command_id": command_id, "robot_id": robot_id, "timestamp": stamp.isoformat(),
            "command_type": command_type, "parameters": params}


class CommandLedger:
    """Durable command-id deduplication in a separate local SQLite file."""
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as con:
            con.execute("""CREATE TABLE IF NOT EXISTS processed_commands(
                command_id TEXT PRIMARY KEY, robot_id TEXT NOT NULL,
                status TEXT NOT NULL, processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        self._lock = Lock()

    def claim(self, command: dict) -> bool:
        with self._lock, sqlite3.connect(self.path) as con:
            cur = con.execute("INSERT OR IGNORE INTO processed_commands(command_id,robot_id,status) VALUES(?,?,'RECEIVED')",
                              (command["command_id"], command["robot_id"]))
            return cur.rowcount == 1

    def acknowledge(self, command_id: str, status: str):
        with self._lock, sqlite3.connect(self.path) as con:
            con.execute("UPDATE processed_commands SET status=? WHERE command_id=?", (str(status)[:32], str(command_id)))

    def acknowledge_robot(self, command_id: str, robot_id: str, status: str) -> bool:
        with self._lock, sqlite3.connect(self.path) as con:
            cur = con.execute("UPDATE processed_commands SET status=? WHERE command_id=? AND robot_id=?",
                              (str(status)[:32], str(command_id), str(robot_id)))
            return cur.rowcount == 1


def process_acknowledgement(payload: dict, ledger: CommandLedger) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Acknowledgement must be a JSON object.")
    try:
        command_id = str(UUID(str(payload.get("command_id"))))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Acknowledgement command_id must be a UUID.") from exc
    robot_id = str(payload.get("robot_id", ""))
    if not ROBOT_ID.fullmatch(robot_id):
        raise ValueError("Acknowledgement robot_id is malformed.")
    status = str(payload.get("status", "")).upper()
    if status not in {"ACCEPTED", "COMPLETED", "REJECTED", "FAILED"}:
        raise ValueError("Acknowledgement status is unsupported.")
    if not ledger.acknowledge_robot(command_id, robot_id, status):
        raise ValueError("Acknowledgement does not match a published command.")
    return {"command_id": command_id, "robot_id": robot_id, "status": status}


class IoTCoreAdapter:
    def __init__(self, endpoint: str, region: str, client_id: str,
                 certificate: Path | str, private_key: Path | str, root_ca: Path | str,
                 mqtt_client=None):
        if not endpoint or not region or not client_id:
            raise ValueError("IoT endpoint, AWS region, and client id are required.")
        self.endpoint, self.region, self.client_id = endpoint, region, client_id
        self.certificate, self.private_key, self.root_ca = map(Path, (certificate, private_key, root_ca))
        if not all(path.is_file() for path in (self.certificate, self.private_key, self.root_ca)):
            raise ValueError("IoT TLS certificate, private key, and root CA must be existing local files.")
        self.client = mqtt_client
        self.connected = False
        self._ledger = None
        self.last_message_error = None
        self._connect_event = Event()
        self._connect_error = None

    @classmethod
    def from_config(cls, *, client_id, certificate, private_key, root_ca, config=None, mqtt_client=None):
        cfg = (config or get_config(service="iot")).validate("iot")
        if cfg.iot_backend != "aws_iot":
            raise IoTError("AWS IoT is not configured; the local robot simulator remains active.")
        if mqtt_client is None:
            try:
                import paho.mqtt.client as mqtt
                mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
            except ImportError as exc:
                raise IoTError("AWS IoT support is optional; install requirements-cloud.txt.") from exc
        adapter = cls(cfg.iot_endpoint, cfg.aws_region, client_id, certificate, private_key, root_ca, mqtt_client)
        adapter.client.tls_set(ca_certs=str(adapter.root_ca), certfile=str(adapter.certificate),
                               keyfile=str(adapter.private_key))
        return adapter

    def connect(self):
        try:
            self._connect_event.clear()
            self._connect_error = None
            self.connected = False
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.on_message = self._on_message
            self.client.connect(self.endpoint, port=8883, keepalive=30)
            self.client.loop_start()
            if not self._connect_event.wait(timeout=10):
                self.disconnect()
                raise IoTError("IoT Core connection timed out; local simulation remains available.")
            if self._connect_error:
                raise IoTError("IoT Core rejected the TLS/MQTT client identity.")
            return {"status": "connected", "endpoint": self.endpoint, "client_id": self.client_id}
        except Exception as exc:
            self.connected = False
            if isinstance(exc, IoTError):
                raise
            raise IoTError(f"IoT MQTT connection failed ({type(exc).__name__}); local simulation remains available.") from exc

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        value = getattr(reason_code, "value", reason_code)
        if value != 0:
            self._connect_error = True
            self._connect_event.set()
            self.connected = False
            return
        self.connected = True
        client.subscribe("smartfulfill/robots/+/acknowledgements", qos=1)
        self._connect_event.set()

    def _on_disconnect(self, client, userdata, disconnect_flags=None, reason_code=None, properties=None):
        self.connected = False

    def publish_telemetry(self, telemetry: dict):
        normalized = validate_telemetry(telemetry)
        if not self.connected:
            raise IoTError("IoT Core is disconnected; telemetry was not published.")
        topic = f"smartfulfill/robots/{normalized['robot_id']}/telemetry"
        result = self.client.publish(topic, json.dumps(normalized, separators=(",", ":")), qos=1)
        if getattr(result, "rc", 1) != 0:
            raise IoTError("IoT Core rejected telemetry publish.")
        return topic

    def publish_command(self, command: dict, ledger: CommandLedger):
        normalized = validate_command(command)
        if not self.connected:
            raise IoTError("IoT Core is disconnected; command was not published.")
        if not ledger.claim(normalized):
            return {"status": "duplicate", "command_id": normalized["command_id"]}
        self._ledger = ledger
        topic = f"smartfulfill/robots/{normalized['robot_id']}/commands"
        result = self.client.publish(topic, json.dumps(normalized, separators=(",", ":")), qos=1)
        if getattr(result, "rc", 1) != 0:
            ledger.acknowledge(normalized["command_id"], "PUBLISH_FAILED")
            raise IoTError("IoT Core rejected command publish.")
        return {"status": "published", "command_id": normalized["command_id"], "topic": topic}

    def _on_message(self, client, userdata, message):
        try:
            if not message.topic.endswith("/acknowledgements") or self._ledger is None:
                return
            payload = json.loads(message.payload.decode("utf-8"))
            process_acknowledgement(payload, self._ledger)
            self.last_message_error = None
        except Exception as exc:
            self.last_message_error = type(exc).__name__

    def disconnect(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
        self.connected = False


def publish_simulated_telemetry(adapter: IoTCoreAdapter, robot_snapshots):
    """Explicitly publish caller-supplied digital-twin snapshots as simulated."""
    published = []
    for robot in robot_snapshots:
        raw_state = robot["state"]
        state = {"RETURNING_TO_CHARGE": "RETURNING", "RETURNING_TO_CHARGER": "RETURNING"}.get(raw_state, raw_state)
        payload = {
            "robot_id": robot["robot_id"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "position": {"x": int(robot["display_x"]), "y": int(robot["display_y"])},
            "status": state if state in STATUSES else "IDLE",
            "battery_pct": float(robot["battery_pct"]),
            "current_task": str(robot.get("current_job_id") or "") or None,
            "error": None,
            "simulated": True,
        }
        published.append(adapter.publish_telemetry(payload))
    return published
