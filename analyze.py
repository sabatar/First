#!/usr/bin/env python3
"""
UAS Telemetry Analyzer — CLI entry point

Usage:
    python analyze.py <telemetry_file> [--format text|json] [--verbose]

Supported formats: .csv, .json
"""

import argparse
import sys

from uas_telemetry import analyze, json_report, load, text_report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze UAS telemetry logs and report diagnostic issues."
    )
    parser.add_argument("file", help="Telemetry log file (.csv or .json)")
    parser.add_argument(
        "--format", choices=["text", "json"], default="text",
        help="Output format (default: text)"
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Include INFO-level events in text output"
    )
    args = parser.parse_args()

    try:
        frames = load(args.file)
    except FileNotFoundError:
        print(f"Error: File not found: {args.file}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Error loading telemetry: {exc}", file=sys.stderr)
        return 2

    if not frames:
        print("Error: Telemetry file contains no data.", file=sys.stderr)
        return 2

    try:
        summary = analyze(frames)
    except Exception as exc:
        print(f"Error during analysis: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json_report(summary))
    else:
        print(text_report(summary, verbose=args.verbose))

    # Exit code reflects severity: 2=critical, 1=warnings, 0=clean
    from uas_telemetry.models import Severity
    if any(e.severity == Severity.CRITICAL for e in summary.events):
        return 2
    if any(e.severity == Severity.WARNING for e in summary.events):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
