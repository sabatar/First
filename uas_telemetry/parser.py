import csv
import json
from pathlib import Path
from typing import List

from .models import FlightMode, TelemetryFrame


_MODE_MAP = {m.value: m for m in FlightMode}


def _parse_mode(raw: str) -> FlightMode:
    return _MODE_MAP.get(raw.strip().upper(), FlightMode.UNKNOWN)


def _row_to_frame(row: dict) -> TelemetryFrame:
    def f(key: str, default: float = 0.0) -> float:
        try:
            return float(row[key])
        except (KeyError, ValueError):
            return default

    def i(key: str, default: int = 0) -> int:
        try:
            return int(float(row[key]))
        except (KeyError, ValueError):
            return default

    def b(key: str) -> bool:
        val = row.get(key, "1")
        return str(val).strip().lower() in ("1", "true", "yes")

    return TelemetryFrame(
        timestamp=f("timestamp"),
        lat=f("lat"),
        lon=f("lon"),
        altitude_m=f("altitude_m"),
        airspeed_ms=f("airspeed_ms"),
        groundspeed_ms=f("groundspeed_ms"),
        vertical_speed_ms=f("vertical_speed_ms"),
        roll_deg=f("roll_deg"),
        pitch_deg=f("pitch_deg"),
        yaw_deg=f("yaw_deg"),
        battery_voltage=f("battery_voltage"),
        battery_percent=f("battery_percent"),
        rssi=i("rssi"),
        gps_sats=i("gps_sats"),
        hdop=f("hdop"),
        flight_mode=_parse_mode(row.get("flight_mode", "")),
        armed=b("armed"),
    )


def parse_csv(path: str | Path) -> List[TelemetryFrame]:
    frames: List[TelemetryFrame] = []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            frames.append(_row_to_frame(row))
    return frames


def parse_json(path: str | Path) -> List[TelemetryFrame]:
    with open(path) as fh:
        records = json.load(fh)
    if not isinstance(records, list):
        raise ValueError("JSON telemetry file must contain a top-level array of records")
    return [_row_to_frame({k: str(v) for k, v in rec.items()}) for rec in records]


def load(path: str | Path) -> List[TelemetryFrame]:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".csv":
        return parse_csv(p)
    if ext == ".json":
        return parse_json(p)
    raise ValueError(f"Unsupported file format: {ext!r}. Use .csv or .json")
