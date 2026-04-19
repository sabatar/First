"""
Formats FlightSummary results as human-readable text or structured JSON.
"""

import json
from dataclasses import asdict
from typing import List

from .models import DiagnosticEvent, FlightSummary, Severity

_SEV_SYMBOLS = {
    Severity.INFO: "[INFO    ]",
    Severity.WARNING: "[WARNING ]",
    Severity.CRITICAL: "[CRITICAL]",
}

_SEV_ORDER = {Severity.CRITICAL: 0, Severity.WARNING: 1, Severity.INFO: 2}


def _format_duration(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"


def _severity_counts(events: List[DiagnosticEvent]) -> dict:
    counts = {s: 0 for s in Severity}
    for e in events:
        counts[e.severity] += 1
    return counts


def text_report(summary: FlightSummary, verbose: bool = False) -> str:
    lines = []
    sep = "─" * 60

    lines.append(sep)
    lines.append("  UAS TELEMETRY DIAGNOSTIC REPORT")
    lines.append(sep)

    counts = _severity_counts(summary.events)
    lines.append(f"  Duration          : {_format_duration(summary.duration_s)}")
    lines.append(f"  Max Altitude      : {summary.max_altitude_m:.1f} m")
    lines.append(f"  Max Groundspeed   : {summary.max_groundspeed_ms:.1f} m/s")
    lines.append(f"  Distance Flown    : {summary.total_distance_m:.0f} m")
    lines.append(f"  Min Battery       : {summary.min_battery_percent:.1f}%  "
                 f"({summary.min_battery_voltage:.2f} V)")
    lines.append(f"  Min RSSI          : {summary.min_rssi}")
    lines.append(f"  Min GPS Sats      : {summary.min_gps_sats}")
    lines.append(f"  Flight Modes      : {' → '.join(m.value for m in summary.flight_modes)}")
    lines.append("")
    lines.append(f"  Events  CRITICAL={counts[Severity.CRITICAL]}  "
                 f"WARNING={counts[Severity.WARNING]}  "
                 f"INFO={counts[Severity.INFO]}")
    lines.append(sep)

    if not summary.events:
        lines.append("  No diagnostic events detected.")
    else:
        sorted_events = sorted(summary.events,
                               key=lambda e: (_SEV_ORDER[e.severity], e.timestamp))

        # Always show CRITICAL; show WARNING; show INFO only if verbose
        for e in sorted_events:
            if e.severity == Severity.INFO and not verbose:
                continue
            ts_str = f"t={e.timestamp:>8.1f}s"
            symbol = _SEV_SYMBOLS[e.severity]
            extra = ""
            if e.value is not None and e.threshold is not None:
                extra = f"  (val={e.value:.2f}, thresh={e.threshold:.2f})"
            lines.append(f"  {symbol} {ts_str}  [{e.category}]  {e.message}{extra}")

        if not verbose and counts[Severity.INFO] > 0:
            lines.append(f"\n  (use --verbose to show {counts[Severity.INFO]} INFO events)")

    lines.append(sep)

    # Overall health verdict
    if counts[Severity.CRITICAL] > 0:
        verdict = "FAIL  — critical issues detected"
    elif counts[Severity.WARNING] > 0:
        verdict = "WARN  — review warnings before next flight"
    else:
        verdict = "PASS  — no significant issues detected"
    lines.append(f"  Overall: {verdict}")
    lines.append(sep)

    return "\n".join(lines)


def json_report(summary: FlightSummary) -> str:
    d = asdict(summary)
    # asdict converts enums to their values already (via dataclass recursion)
    # but we need to handle nested enum fields manually for FlightMode list
    d["flight_modes"] = [m.value for m in summary.flight_modes]
    d["events"] = [
        {
            "timestamp": e.timestamp,
            "severity": e.severity.value,
            "category": e.category,
            "message": e.message,
            "value": e.value,
            "threshold": e.threshold,
        }
        for e in summary.events
    ]
    return json.dumps(d, indent=2)
