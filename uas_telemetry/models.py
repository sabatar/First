from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class FlightMode(str, Enum):
    STABILIZE = "STABILIZE"
    LOITER = "LOITER"
    AUTO = "AUTO"
    RTL = "RTL"
    LAND = "LAND"
    GUIDED = "GUIDED"
    ACRO = "ACRO"
    UNKNOWN = "UNKNOWN"


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class TelemetryFrame:
    timestamp: float          # seconds since epoch
    lat: float                # degrees
    lon: float                # degrees
    altitude_m: float         # meters above home
    airspeed_ms: float        # m/s
    groundspeed_ms: float     # m/s
    vertical_speed_ms: float  # m/s, positive = climbing
    roll_deg: float           # degrees
    pitch_deg: float          # degrees
    yaw_deg: float            # degrees
    battery_voltage: float    # volts
    battery_percent: float    # 0-100
    rssi: int                 # RC signal strength 0-255
    gps_sats: int             # satellite count
    hdop: float               # horizontal dilution of precision
    flight_mode: FlightMode = FlightMode.UNKNOWN
    armed: bool = True

    @property
    def gps_ok(self) -> bool:
        return self.gps_sats >= 6 and self.hdop <= 2.0

    @property
    def rc_ok(self) -> bool:
        return self.rssi >= 70


@dataclass
class DiagnosticEvent:
    timestamp: float
    severity: Severity
    category: str
    message: str
    value: Optional[float] = None
    threshold: Optional[float] = None


@dataclass
class FlightSummary:
    duration_s: float
    max_altitude_m: float
    max_groundspeed_ms: float
    min_battery_voltage: float
    min_battery_percent: float
    min_rssi: int
    min_gps_sats: int
    total_distance_m: float
    flight_modes: list = field(default_factory=list)
    events: list = field(default_factory=list)  # list[DiagnosticEvent]
