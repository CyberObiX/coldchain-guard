"""ColdChain Guard — cold-chain temperature monitoring and spoilage
alerts (DEMO data).

What this tool does:
  1. Tracks a fictional DEMO fleet of cold boxes, fridges and
     vaccine shipments, each with a timestamped temperature log,
     a safe range (e.g. 2–8°C for vaccines) and a route.
  2. Checks each shipment's temperature status — IN RANGE, WARNING
     or OUT OF RANGE — from its latest reading.
  3. Works out the total time each shipment spent out of range,
     and lists every breach (a run of consecutive out-of-range
     readings) with its start, end, duration and peak temperature.
  4. Gives a spoilage-risk verdict — SAFE, AT RISK or SPOILED —
     from a simple, explained rule (see ``verdict_for_breaches``).
  5. Builds an alert log: which shipments breached, when, for how
     long, and how serious the breach was.

What it does NOT do: there are no live sensors behind this tool
and no real temperature data. Every shipment, route, sensor and
reading in the built-in list is fictional and labelled DEMO, and
the numbers are made up. A verdict here cannot certify a real
vaccine or medicine as safe — real cold-chain decisions need a
calibrated logger, the product's own stability data and, for
vaccines, the vaccine vial monitor and the manufacturer's guidance.
Do not use this tool to decide whether a real shipment is safe to
use.

Spoilage-risk rule (explained in full in ``verdict_for_breaches``):
  A breach is a run of consecutive readings outside the safe range.
  Each reading stands for one 15-minute logging interval, so a
  breach of N readings lasted N x 15 minutes.
  SAFE     — no time out of range at all.
  AT RISK  — some time out of range, but no single breach lasted
             60 minutes or more. The shipment needs checking
             before use; the risk depends on the product.
  SPOILED  — any single breach lasted 60 minutes or more. Treat
             the shipment as spoiled in this demo: do not use it
             until a qualified person clears it.
  A temperature that recovers afterwards does NOT undo a spoilage
  verdict — the damage from a long breach is already done.

Temperature status (from the latest reading):
  OUT OF RANGE — the latest reading is outside the safe range.
  WARNING      — the latest reading is inside the range but within
                 0.5°C of either limit.
  IN RANGE     — the latest reading is comfortably inside the range.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

#: Minutes one reading stands for in the DEMO logs.
READING_INTERVAL_MINUTES = 15

#: A single continuous breach lasting this long (or more) means SPOILED.
SPOILAGE_THRESHOLD_MINUTES = 60

#: A reading this close (in °C) to a limit, while still in range,
#: counts as WARNING.
WARNING_MARGIN_C = 0.5

STATUS = ("IN RANGE", "WARNING", "OUT OF RANGE")
VERDICTS = ("SAFE", "AT RISK", "SPOILED")

VERDICT_SEVERITY = {"SPOILED": 0, "AT RISK": 1, "SAFE": 2}


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Reading:
    """One temperature reading from a DEMO sensor."""

    timestamp: datetime
    temp_c: float  # temperature in degrees Celsius (demo figure)


@dataclass
class Shipment:
    """One fictional cold-chain shipment in the DEMO fleet."""

    shipment_id: str  # e.g. "CB-01"
    name: str  # always ends with "(DEMO)" — fictional, invented name
    product: str  # what is being carried, e.g. "Vaccines (DEMO)"
    origin: str  # town the fictional shipment left from
    destination: str  # town it is heading to
    min_c: float  # low end of the safe range
    max_c: float  # high end of the safe range
    sensor_id: str  # fictional sensor id, e.g. "DEMO-SEN-01"
    readings: list[Reading] = field(default_factory=list)

    @property
    def safe_range(self) -> str:
        return f"{self.min_c:g}–{self.max_c:g}°C"

    @property
    def latest(self) -> Reading | None:
        return self.readings[-1] if self.readings else None


@dataclass
class Breach:
    """One run of consecutive out-of-range readings."""

    start: datetime  # first out-of-range reading
    end: datetime  # last out-of-range reading + one interval
    duration_minutes: int  # readings in the run x 15 minutes
    direction: str  # "above" (too warm) or "below" (too cold)
    peak_temp_c: float  # worst temperature in the run
    readings_count: int


@dataclass
class Alert:
    """One alert-log entry for a breach."""

    shipment_id: str
    shipment_name: str
    start: datetime
    end: datetime
    duration_minutes: int
    direction: str
    peak_temp_c: float
    severity: str  # "CRITICAL" (spoiled) or "WARNING" (at risk)
    message: str


@dataclass
class ShipmentResult:
    """One shipment, checked: status, breaches and verdict."""

    shipment: Shipment
    status: str  # IN RANGE / WARNING / OUT OF RANGE
    verdict: str  # SAFE / AT RISK / SPOILED
    time_out_minutes: int  # total minutes outside the safe range
    breaches: list[Breach] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    current_temp_c: float | None = None
    max_temp_c: float | None = None
    min_temp_c: float | None = None
    reason: str = ""  # plain-language explanation of the verdict


@dataclass
class FleetReport:
    """The full result of checking the whole DEMO fleet."""

    results: list[ShipmentResult] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def safe_count(self) -> int:
        return sum(1 for r in self.results if r.verdict == "SAFE")

    @property
    def at_risk_count(self) -> int:
        return sum(1 for r in self.results if r.verdict == "AT RISK")

    @property
    def spoiled_count(self) -> int:
        return sum(1 for r in self.results if r.verdict == "SPOILED")

    @property
    def worst(self) -> ShipmentResult | None:
        return self.results[0] if self.results else None


# ---------------------------------------------------------------------------
# DEMO fleet (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional shipments for demonstration only. ***
# These shipments, cold boxes, fridges, routes, sensors and
# temperature readings do not exist. Their names were invented for
# this project, and every reading is made up. The towns (Keffi,
# Abuja, Lafia, Makurdi) are real places used only to make the demo
# feel concrete; no real company, hospital, pharmacy, distributor
# or organisation in any of them is named here.

def _readings(start: datetime, temps: list[float]) -> list[Reading]:
    """Build a 15-minute reading log from a list of temperatures."""
    return [
        Reading(
            timestamp=start + timedelta(minutes=READING_INTERVAL_MINUTES * i),
            temp_c=temp,
        )
        for i, temp in enumerate(temps)
    ]


_DAY = datetime(2026, 12, 28)

DEMO_SHIPMENTS: list[Shipment] = [
    Shipment(
        shipment_id="CB-01",
        name="Demo Cold Box 1 (DEMO)",
        product="Vaccines (DEMO)",
        origin="Keffi",
        destination="Demo Health Centre, Abuja",
        min_c=2.0,
        max_c=8.0,
        sensor_id="DEMO-SEN-01",
        readings=_readings(_DAY.replace(hour=6, minute=0), [
            4.2, 4.5, 4.8, 5.1, 5.0, 5.4, 5.2, 5.6,
            6.1, 6.4, 7.6, 6.8, 6.2, 5.9, 5.5, 5.3,
            5.0, 4.9, 4.7, 4.6, 4.8, 5.0, 5.2, 5.1,
            4.9, 4.7, 4.5, 4.4, 4.6, 4.8, 4.5, 4.3,
        ]),
    ),
    Shipment(
        shipment_id="CB-02",
        name="Demo Cold Box 2 (DEMO)",
        product="Vaccines (DEMO)",
        origin="Lafia",
        destination="Demo Health Centre, Abuja",
        min_c=2.0,
        max_c=8.0,
        sensor_id="DEMO-SEN-02",
        readings=_readings(_DAY.replace(hour=6, minute=0), [
            4.8, 5.0, 5.2, 5.1, 5.3, 5.5, 5.4, 5.6,
            8.4, 9.1, 10.2, 11.0, 11.8, 12.4, 12.9, 13.1,
            7.5, 6.8, 6.1, 5.5,
        ]),
    ),
    Shipment(
        shipment_id="CB-03",
        name="Demo Cold Box 3 (DEMO)",
        product="Medicines (DEMO)",
        origin="Keffi",
        destination="Demo Clinic, Makurdi",
        min_c=2.0,
        max_c=8.0,
        sensor_id="DEMO-SEN-03",
        readings=_readings(_DAY.replace(hour=7, minute=0), [
            4.5, 4.7, 4.9, 5.0, 5.2, 5.1, 5.4, 5.6,
            8.3, 8.7, 8.2, 6.9, 6.2, 5.8, 5.4, 5.1,
            4.9, 4.7, 4.6, 4.5,
        ]),
    ),
    Shipment(
        shipment_id="FR-04",
        name="Demo Fridge Unit 4 (DEMO)",
        product="Insulin (DEMO)",
        origin="Abuja",
        destination="Demo Health Centre, Keffi",
        min_c=2.0,
        max_c=8.0,
        sensor_id="DEMO-SEN-04",
        readings=_readings(_DAY.replace(hour=6, minute=0), [
            3.8, 4.0, 4.1, 4.3, 4.2, 4.5, 4.4, 4.6,
            4.8, 4.7, 4.9, 5.0, 4.8, 4.6, 4.5, 4.3,
            4.2, 4.1, 4.0, 3.9, 3.8, 3.7, 3.9, 4.0,
        ]),
    ),
    Shipment(
        shipment_id="CB-05",
        name="Demo Cold Box 5 (DEMO)",
        product="Vaccines (DEMO)",
        origin="Makurdi",
        destination="Demo Health Centre, Lafia",
        min_c=2.0,
        max_c=8.0,
        sensor_id="DEMO-SEN-05",
        readings=_readings(_DAY.replace(hour=6, minute=0), [
            5.1, 5.0, 4.8, 4.6, 4.4, 4.2, 3.9, 3.5,
            1.4, 0.8, 0.5, 0.9, 1.2, 1.6, 3.1, 3.8,
            4.2, 4.5, 4.7, 4.6,
        ]),
    ),
    Shipment(
        shipment_id="CB-06",
        name="Demo Cold Box 6 (DEMO)",
        product="Room-temperature medicines (DEMO)",
        origin="Abuja",
        destination="Demo Clinic, Keffi",
        min_c=15.0,
        max_c=25.0,
        sensor_id="DEMO-SEN-06",
        readings=_readings(_DAY.replace(hour=8, minute=0), [
            19.5, 20.1, 20.8, 21.4, 22.0, 22.6, 23.1, 23.8,
            24.2, 24.5, 24.1, 23.6, 23.0, 22.4, 24.7,
        ]),
    ),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def format_time(moment: datetime) -> str:
    """Format a timestamp as e.g. "28 Dec 2026 06:15"."""
    return moment.strftime("%d %b %Y %H:%M")


def format_duration(minutes: int) -> str:
    """Format a duration in minutes as e.g. "45m" or "2h 00m"."""
    if minutes < 60:
        return f"{minutes}m"
    hours, rest = divmod(minutes, 60)
    return f"{hours}h {rest:02d}m"


def is_out_of_range(temp_c: float, shipment: Shipment) -> bool:
    """True if a temperature is outside the shipment's safe range."""
    return temp_c < shipment.min_c or temp_c > shipment.max_c


# ---------------------------------------------------------------------------
# Breach detection
# ---------------------------------------------------------------------------


def find_breaches(shipment: Shipment) -> list[Breach]:
    """Find every run of consecutive out-of-range readings.

    Each reading stands for one 15-minute logging interval, so a
    run of N readings lasted N x 15 minutes, ending one interval
    after the last out-of-range reading.
    """
    breaches: list[Breach] = []
    run: list[Reading] = []

    def close_run() -> None:
        if not run:
            return
        above = run[0].temp_c > shipment.max_c
        peak = (
            max(r.temp_c for r in run)
            if above
            else min(r.temp_c for r in run)
        )
        breaches.append(Breach(
            start=run[0].timestamp,
            end=run[-1].timestamp + timedelta(
                minutes=READING_INTERVAL_MINUTES),
            duration_minutes=len(run) * READING_INTERVAL_MINUTES,
            direction="above" if above else "below",
            peak_temp_c=peak,
            readings_count=len(run),
        ))

    for reading in shipment.readings:
        if is_out_of_range(reading.temp_c, shipment):
            run.append(reading)
        else:
            close_run()
            run = []
    close_run()
    return breaches


def total_time_out_of_range(shipment: Shipment) -> int:
    """Total minutes the shipment spent outside its safe range."""
    return sum(b.duration_minutes for b in find_breaches(shipment))


# ---------------------------------------------------------------------------
# Status and verdicts
# ---------------------------------------------------------------------------


def temperature_status(shipment: Shipment) -> str:
    """Status from the latest reading: IN RANGE / WARNING / OUT OF RANGE.

    OUT OF RANGE — the latest reading is outside the safe range.
    WARNING      — the latest reading is inside the range but within
                   0.5°C of either limit.
    IN RANGE     — the latest reading is comfortably inside the range.
    """
    latest = shipment.latest
    if latest is None:
        raise ValueError(
            f"{shipment.name} has no temperature readings."
        )
    if is_out_of_range(latest.temp_c, shipment):
        return "OUT OF RANGE"
    if (
        latest.temp_c <= shipment.min_c + WARNING_MARGIN_C
        or latest.temp_c >= shipment.max_c - WARNING_MARGIN_C
    ):
        return "WARNING"
    return "IN RANGE"


def verdict_for_breaches(breaches: list[Breach]) -> tuple[str, str]:
    """Return (verdict, reason) for a list of breaches.

    SAFE     — no time out of range at all.
    AT RISK  — some time out of range, but no single breach lasted
               60 minutes or more. Needs checking before use.
    SPOILED  — any single breach lasted 60 minutes or more. In
               this demo the shipment is treated as spoiled.
    A temperature that recovers afterwards does not undo a
    SPOILED verdict — the damage from a long breach is already
    done.
    """
    if not breaches:
        return "SAFE", (
            "No time out of range — every reading stayed inside "
            "the safe range."
        )
    total = sum(b.duration_minutes for b in breaches)
    longest = max(b.duration_minutes for b in breaches)
    if longest >= SPOILAGE_THRESHOLD_MINUTES:
        return "SPOILED", (
            f"A single breach lasted {format_duration(longest)} "
            f"(threshold {SPOILAGE_THRESHOLD_MINUTES}m) — treat "
            "the shipment as spoiled. A temperature that recovers "
            "afterwards does not undo this."
        )
    return "AT RISK", (
        f"{format_duration(total)} out of range in total, but the "
        f"longest single breach was {format_duration(longest)} — "
        f"under the {SPOILAGE_THRESHOLD_MINUTES}m spoilage "
        "threshold. Needs checking before use."
    )


# ---------------------------------------------------------------------------
# Checking
# ---------------------------------------------------------------------------


def build_alerts(shipment: Shipment,
                 breaches: list[Breach]) -> list[Alert]:
    """Build one alert-log entry per breach, worst first."""
    alerts: list[Alert] = []
    for breach in breaches:
        critical = breach.duration_minutes >= SPOILAGE_THRESHOLD_MINUTES
        severity = "CRITICAL" if critical else "WARNING"
        where = (
            f"rose to {breach.peak_temp_c:g}°C (limit "
            f"{shipment.max_c:g}°C)"
            if breach.direction == "above"
            else f"fell to {breach.peak_temp_c:g}°C (limit "
                 f"{shipment.min_c:g}°C)"
        )
        alerts.append(Alert(
            shipment_id=shipment.shipment_id,
            shipment_name=shipment.name,
            start=breach.start,
            end=breach.end,
            duration_minutes=breach.duration_minutes,
            direction=breach.direction,
            peak_temp_c=breach.peak_temp_c,
            severity=severity,
            message=(
                f"{severity}: {shipment.name} {where} for "
                f"{format_duration(breach.duration_minutes)} "
                f"({format_time(breach.start)} – "
                f"{format_time(breach.end)}). "
                + (
                    "Treat as spoiled — do not use until a "
                    "qualified person clears it."
                    if critical
                    else "Check the shipment before use."
                )
            ),
        ))
    return alerts


def check_shipment(shipment: Shipment) -> ShipmentResult:
    """Check one shipment: status, breaches, verdict and alerts."""
    breaches = find_breaches(shipment)
    status = temperature_status(shipment)
    verdict, reason = verdict_for_breaches(breaches)
    temps = [r.temp_c for r in shipment.readings]
    latest = shipment.latest
    full_reason = (
        f"{shipment.name} ({shipment.product}, "
        f"{shipment.origin} → {shipment.destination}, safe range "
        f"{shipment.safe_range}): latest reading "
        f"{latest.temp_c:g}°C at {format_time(latest.timestamp)} — "
        f"status {status}, verdict {verdict}. {reason} (DEMO data)"
    )
    return ShipmentResult(
        shipment=shipment,
        status=status,
        verdict=verdict,
        time_out_minutes=sum(b.duration_minutes for b in breaches),
        breaches=breaches,
        alerts=build_alerts(shipment, breaches),
        current_temp_c=latest.temp_c if latest else None,
        max_temp_c=max(temps) if temps else None,
        min_temp_c=min(temps) if temps else None,
        reason=full_reason,
    )


def get_shipment(query: str | None) -> Shipment:
    """Find one DEMO shipment by id or part of its name.

    Matches the shipment id (e.g. "CB-02") or a case-insensitive
    part of the name (e.g. "cold box 2"). Raises ValueError if
    nothing matches.
    """
    cleaned = str(query or "").strip().lower()
    if not cleaned:
        raise ValueError("Give a shipment id or name, e.g. CB-02.")
    for shipment in DEMO_SHIPMENTS:
        if cleaned == shipment.shipment_id.lower():
            return shipment
    for shipment in DEMO_SHIPMENTS:
        if cleaned in shipment.name.lower():
            return shipment
    raise ValueError(
        f"No DEMO shipment matches {query!r}. Shipments: "
        + ", ".join(s.shipment_id for s in DEMO_SHIPMENTS)
        + "."
    )


def fleet_report() -> FleetReport:
    """Check the whole DEMO fleet.

    Results are ranked worst first — SPOILED, then AT RISK, then
    SAFE; ties break on total time out of range (longest first).
    The alert log collects every breach, earliest first.
    """
    results = [check_shipment(s) for s in DEMO_SHIPMENTS]
    results.sort(key=lambda r: (
        VERDICT_SEVERITY[r.verdict],
        -r.time_out_minutes,
        r.shipment.shipment_id,
    ))
    alerts = [a for r in results for a in r.alerts]
    alerts.sort(key=lambda a: a.start)
    return FleetReport(results=results, alerts=alerts)


def fleet_advice(report: FleetReport) -> list[str]:
    """Plain-language advice for a fleet report."""
    advice = [
        "This is DEMO data — every shipment, route, sensor and "
        "temperature reading is fictional and made up. It cannot "
        "certify a real vaccine or medicine as safe.",
        "A SPOILED verdict in this demo means one breach lasted "
        "60 minutes or more. A real spoilage decision needs the "
        "product's own stability data, a calibrated logger and, "
        "for vaccines, the vaccine vial monitor.",
        "A temperature that recovers after a breach does not undo "
        "the damage — check the breach log, not just the latest "
        "reading.",
        "Freezing is as dangerous as overheating for vaccines: a "
        "breach below the low limit counts the same as one above "
        "the high limit.",
    ]
    if report.spoiled_count:
        noun = "shipment" if report.spoiled_count == 1 else "shipments"
        advice.insert(0, (
            f"{report.spoiled_count} {noun} SPOILED in this "
            "DEMO fleet — quarantine them and do not use them "
            "until a qualified person clears them."
        ))
    if report.at_risk_count:
        noun = "shipment" if report.at_risk_count == 1 else "shipments"
        advice.insert(1 if report.spoiled_count else 0, (
            f"{report.at_risk_count} {noun} AT RISK — check "
            "each one before use."
        ))
    return advice
