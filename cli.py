"""Command-line interface for ColdChain Guard.

Usage:
    python cli.py --example
    python cli.py --shipment CB-02
    python cli.py --shipment "cold box 3"
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

All shipments, routes, sensors and temperature readings are
fictional DEMO data. This tool has no live sensors and no real
temperature data, and a verdict here cannot certify a real vaccine
or medicine as safe.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    DEMO_SHIPMENTS,
    FleetReport,
    ShipmentResult,
    check_shipment,
    fleet_advice,
    fleet_report,
    format_duration,
    format_time,
    get_shipment,
)


def _print_shipment(result: ShipmentResult, show_log: bool = True) -> None:
    s = result.shipment
    print(f"\n[{result.verdict}] {s.name} — {s.shipment_id} "
          f"({s.product})")
    print(f"  Route: {s.origin} → {s.destination} "
          f"| Sensor: {s.sensor_id}")
    print(f"  Safe range: {s.safe_range} "
          f"| Readings: {len(s.readings)} (every 15 minutes)")
    print(f"  Latest: {result.current_temp_c:g}°C "
          f"| Highest: {result.max_temp_c:g}°C "
          f"| Lowest: {result.min_temp_c:g}°C")
    print(f"  Status: {result.status} "
          f"| Time out of range: {format_duration(result.time_out_minutes)} "
          f"| Breaches: {len(result.breaches)}")
    if result.breaches:
        for breach in result.breaches:
            direction = "above" if breach.direction == "above" else "below"
            print(f"  Breach: {direction} the safe range, "
                  f"peak {breach.peak_temp_c:g}°C, "
                  f"{format_duration(breach.duration_minutes)} "
                  f"({format_time(breach.start)} – "
                  f"{format_time(breach.end)})")
    print(f"  {result.reason}")
    if show_log:
        print("  Temperature log (DEMO):")
        for reading in s.readings:
            out = (
                reading.temp_c < s.min_c or reading.temp_c > s.max_c
            )
            flag = "  <-- OUT OF RANGE" if out else ""
            print(f"    {format_time(reading.timestamp)}  "
                  f"{reading.temp_c:5.1f}°C{flag}")


def _print_report(report: FleetReport) -> None:
    print("\nCold-chain fleet report (DEMO data)")
    print("=" * 64)
    print(f"Shipments: {report.total} | SAFE: {report.safe_count} "
          f"| AT RISK: {report.at_risk_count} "
          f"| SPOILED: {report.spoiled_count}")
    for result in report.results:
        _print_shipment(result, show_log=False)
    print("\nAlert log (DEMO):")
    if not report.alerts:
        print("  No alerts — no shipment went out of range.")
    else:
        for alert in report.alerts:
            print(f"  - {alert.message}")
    print("\nWhat to do:")
    for tip in fleet_advice(report):
        print(f"  - {tip}")


def _shipment_json(result: ShipmentResult) -> dict:
    s = result.shipment
    return {
        "shipment_id": s.shipment_id,
        "name": s.name,
        "product": s.product,
        "origin": s.origin,
        "destination": s.destination,
        "min_c": s.min_c,
        "max_c": s.max_c,
        "safe_range": s.safe_range,
        "sensor_id": s.sensor_id,
        "status": result.status,
        "verdict": result.verdict,
        "time_out_minutes": result.time_out_minutes,
        "time_out": format_duration(result.time_out_minutes),
        "current_temp_c": result.current_temp_c,
        "max_temp_c": result.max_temp_c,
        "min_temp_c": result.min_temp_c,
        "breaches": [
            {
                "start": format_time(b.start),
                "end": format_time(b.end),
                "duration_minutes": b.duration_minutes,
                "duration": format_duration(b.duration_minutes),
                "direction": b.direction,
                "peak_temp_c": b.peak_temp_c,
                "readings_count": b.readings_count,
            }
            for b in result.breaches
        ],
        "alerts": [a.message for a in result.alerts],
        "reason": result.reason,
        "readings": [
            {
                "timestamp": format_time(r.timestamp),
                "temp_c": r.temp_c,
                "out_of_range": r.temp_c < s.min_c or r.temp_c > s.max_c,
            }
            for r in s.readings
        ],
        "demo": True,
    }


def _report_json(report: FleetReport) -> dict:
    return {
        "demo": True,
        "total": report.total,
        "safe": report.safe_count,
        "at_risk": report.at_risk_count,
        "spoiled": report.spoiled_count,
        "results": [_shipment_json(r) for r in report.results],
        "alerts": [a.message for a in report.alerts],
        "advice": fleet_advice(report),
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> None:
    print("ColdChain Guard — check a DEMO cold-chain shipment.\n"
          "All data is fictional DEMO data; no live sensors.\n")
    while True:
        print("Shipments:")
        for i, shipment in enumerate(DEMO_SHIPMENTS, start=1):
            print(f"  {i}. {shipment.shipment_id} — {shipment.name} "
                  f"({shipment.product}, {shipment.origin} → "
                  f"{shipment.destination}, {shipment.safe_range})")
        choice = _ask("\nPick a shipment number or id "
                      "(or 'all' for the full fleet report, "
                      "'q' to quit): ")
        if choice.lower() in ("q", "quit", "exit"):
            print("Goodbye.")
            return
        if choice.lower() == "all":
            _print_report(fleet_report())
            return
        shipment = None
        if choice.isdigit():
            index = int(choice) - 1
            if 0 <= index < len(DEMO_SHIPMENTS):
                shipment = DEMO_SHIPMENTS[index]
        if shipment is None:
            try:
                shipment = get_shipment(choice)
            except ValueError as exc:
                print(f"Error: {exc}")
                continue
        result = check_shipment(shipment)
        _print_shipment(result)
        again = _ask("\nCheck another shipment? (y/n): ")
        if again.lower() not in ("y", "yes"):
            return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check fictional DEMO cold-chain shipments — "
                    "temperature status, time out of range, spoilage "
                    "verdicts and an alert log. All data is fictional "
                    "DEMO data; no live sensors."
    )
    parser.add_argument("--shipment",
                        help="Shipment id or name to check "
                             "(e.g. CB-02, 'cold box 3')")
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in DEMO example: the full "
                             "fleet report")
    parser.add_argument("--interactive", action="store_true",
                        help="Pick a shipment interactively and view "
                             "its log")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON")
    args = parser.parse_args(argv)

    if args.example:
        report = fleet_report()
        if args.json:
            print(json.dumps(_report_json(report), indent=2))
        else:
            _print_report(report)
        return 0

    if args.shipment:
        try:
            shipment = get_shipment(args.shipment)
        except ValueError as exc:
            print(f"Error: {exc}")
            return 2
        result = check_shipment(shipment)
        if args.json:
            print(json.dumps(_shipment_json(result), indent=2))
        else:
            _print_shipment(result)
        return 0

    if args.interactive or len(sys.argv) == 1:
        _interactive()
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
