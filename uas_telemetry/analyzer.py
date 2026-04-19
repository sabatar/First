"""
Diagnostic checks for UAS telemetry. Each check receives the full frame list
and appends DiagnosticEvent objects to the provided events list.
"""

import math
from typing import List

from .models import DiagnosticEvent, FlightMode, FlightSummary, Severity, TelemetryFrame

# ── Thresholds ────────────────────────────────────────────────────────────────
BATTERY_WARN_PERCENT = 30.0
BATTERY_CRITICAL_PERCENT = 15.0
BATTERY_WARN_VOLTAGE = 3.5    # per-cell equivalent (compared to raw pack voltage)
RSSI_WARN = 100
RSSI_CRITICAL = 70
GPS_SATS_MIN = 6
HDOP_WARN = 2.0
HDOP_CRITICAL = 5.0
ROLL_WARN_DEG = 45.0
PITCH_WARN_DEG = 45.0
VERTICAL_SPEED_WARN_MS = 8.0   # m/s descent rate
ALTITUDE_DROP_WARN_M = 10.0    # sudden drop in one frame
BATTERY_DRAIN_WARN_PCT_S = 0.5  # % per second — rapid drain indicator


def _evt(ts: float, sev: Severity, cat: str, msg: str, val=None, thresh=None) -> DiagnosticEvent:
    return DiagnosticEvent(timestamp=ts, severity=sev, category=cat, message=msg,
                           value=val, threshold=thresh)


# ── Individual checks ─────────────────────────────────────────────────────────

def check_battery(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    prev_pct = None
    prev_ts = None
    for f in frames:
        # State-of-charge thresholds
        if f.battery_percent <= BATTERY_CRITICAL_PERCENT:
            events.append(_evt(f.timestamp, Severity.CRITICAL, "battery",
                               f"Battery critically low: {f.battery_percent:.1f}%",
                               f.battery_percent, BATTERY_CRITICAL_PERCENT))
        elif f.battery_percent <= BATTERY_WARN_PERCENT:
            events.append(_evt(f.timestamp, Severity.WARNING, "battery",
                               f"Battery low: {f.battery_percent:.1f}%",
                               f.battery_percent, BATTERY_WARN_PERCENT))

        # Rapid drain detection
        if prev_pct is not None and prev_ts is not None:
            dt = f.timestamp - prev_ts
            if dt > 0:
                drain_rate = (prev_pct - f.battery_percent) / dt
                if drain_rate >= BATTERY_DRAIN_WARN_PCT_S:
                    events.append(_evt(f.timestamp, Severity.WARNING, "battery",
                                       f"Rapid battery drain: {drain_rate:.2f}%/s",
                                       drain_rate, BATTERY_DRAIN_WARN_PCT_S))
        prev_pct = f.battery_percent
        prev_ts = f.timestamp


def check_gps(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for f in frames:
        if f.gps_sats < GPS_SATS_MIN:
            events.append(_evt(f.timestamp, Severity.CRITICAL, "gps",
                               f"Insufficient GPS satellites: {f.gps_sats}",
                               f.gps_sats, GPS_SATS_MIN))
        if f.hdop >= HDOP_CRITICAL:
            events.append(_evt(f.timestamp, Severity.CRITICAL, "gps",
                               f"GPS accuracy very poor: HDOP={f.hdop:.2f}",
                               f.hdop, HDOP_CRITICAL))
        elif f.hdop >= HDOP_WARN:
            events.append(_evt(f.timestamp, Severity.WARNING, "gps",
                               f"GPS accuracy degraded: HDOP={f.hdop:.2f}",
                               f.hdop, HDOP_WARN))


def check_rc_signal(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for f in frames:
        if f.rssi <= RSSI_CRITICAL:
            events.append(_evt(f.timestamp, Severity.CRITICAL, "rc_signal",
                               f"RC signal critically weak: RSSI={f.rssi}",
                               f.rssi, RSSI_CRITICAL))
        elif f.rssi <= RSSI_WARN:
            events.append(_evt(f.timestamp, Severity.WARNING, "rc_signal",
                               f"RC signal weak: RSSI={f.rssi}",
                               f.rssi, RSSI_WARN))


def check_attitude(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for f in frames:
        if abs(f.roll_deg) >= ROLL_WARN_DEG:
            events.append(_evt(f.timestamp, Severity.WARNING, "attitude",
                               f"Excessive roll: {f.roll_deg:.1f}°",
                               abs(f.roll_deg), ROLL_WARN_DEG))
        if abs(f.pitch_deg) >= PITCH_WARN_DEG:
            events.append(_evt(f.timestamp, Severity.WARNING, "attitude",
                               f"Excessive pitch: {f.pitch_deg:.1f}°",
                               abs(f.pitch_deg), PITCH_WARN_DEG))


def check_vertical_speed(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for f in frames:
        if f.vertical_speed_ms <= -VERTICAL_SPEED_WARN_MS:
            events.append(_evt(f.timestamp, Severity.WARNING, "vertical_speed",
                               f"High descent rate: {f.vertical_speed_ms:.1f} m/s",
                               f.vertical_speed_ms, -VERTICAL_SPEED_WARN_MS))


def check_altitude_drops(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for i in range(1, len(frames)):
        drop = frames[i - 1].altitude_m - frames[i].altitude_m
        if drop >= ALTITUDE_DROP_WARN_M:
            events.append(_evt(frames[i].timestamp, Severity.CRITICAL, "altitude",
                               f"Sudden altitude drop: {drop:.1f} m in one frame",
                               drop, ALTITUDE_DROP_WARN_M))


def check_flight_mode_changes(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for i in range(1, len(frames)):
        prev, curr = frames[i - 1].flight_mode, frames[i].flight_mode
        if prev != curr:
            events.append(_evt(frames[i].timestamp, Severity.INFO, "flight_mode",
                               f"Mode change: {prev.value} → {curr.value}"))


def check_disarm(frames: List[TelemetryFrame], events: List[DiagnosticEvent]) -> None:
    for i in range(1, len(frames)):
        if frames[i - 1].armed and not frames[i].armed:
            events.append(_evt(frames[i].timestamp, Severity.INFO, "arming",
                               "Vehicle disarmed mid-flight" if frames[i].altitude_m > 1.0
                               else "Vehicle disarmed"))
        elif not frames[i - 1].armed and frames[i].armed:
            events.append(_evt(frames[i].timestamp, Severity.INFO, "arming",
                               "Vehicle armed"))


# ── Distance helper ───────────────────────────────────────────────────────────

def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


# ── Main entry point ──────────────────────────────────────────────────────────

def analyze(frames: List[TelemetryFrame]) -> FlightSummary:
    if not frames:
        raise ValueError("No telemetry frames to analyze")

    events: List[DiagnosticEvent] = []

    check_battery(frames, events)
    check_gps(frames, events)
    check_rc_signal(frames, events)
    check_attitude(frames, events)
    check_vertical_speed(frames, events)
    check_altitude_drops(frames, events)
    check_flight_mode_changes(frames, events)
    check_disarm(frames, events)

    # Deduplicate consecutive identical warnings (keeps first occurrence of each run)
    deduped: List[DiagnosticEvent] = []
    prev_key = None
    for e in sorted(events, key=lambda x: x.timestamp):
        key = (e.category, e.message)
        if key != prev_key:
            deduped.append(e)
        prev_key = key

    total_dist = sum(
        _haversine_m(frames[i - 1].lat, frames[i - 1].lon, frames[i].lat, frames[i].lon)
        for i in range(1, len(frames))
    )

    seen_modes = []
    for f in frames:
        if not seen_modes or seen_modes[-1] != f.flight_mode:
            seen_modes.append(f.flight_mode)

    return FlightSummary(
        duration_s=frames[-1].timestamp - frames[0].timestamp,
        max_altitude_m=max(f.altitude_m for f in frames),
        max_groundspeed_ms=max(f.groundspeed_ms for f in frames),
        min_battery_voltage=min(f.battery_voltage for f in frames),
        min_battery_percent=min(f.battery_percent for f in frames),
        min_rssi=min(f.rssi for f in frames),
        min_gps_sats=min(f.gps_sats for f in frames),
        total_distance_m=total_dist,
        flight_modes=seen_modes,
        events=deduped,
    )
