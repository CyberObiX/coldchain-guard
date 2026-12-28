# ColdChain Guard

A small tool that watches a fleet of cold boxes and fridges carrying
vaccines and medicines, and raises the alarm when a shipment goes
out of its safe temperature range — so a fridge failure is caught
in hours, not when the vaccines are already ruined.

## The problem

Vaccines and medicines spoil in transit when a fridge fails and
nobody notices. A cold box that sits at 13°C for two hours looks
fine again once it cools down — but the vaccines inside may
already be spoiled. Without a temperature log, nobody can tell
whether a shipment stayed cold the whole way, how long it was
warm, or whether it is still safe to use.

This tool shows how such a monitor would work: each shipment has
a temperature log (one reading every 15 minutes), a safe range
(e.g. 2–8°C for vaccines) and a route. It checks the latest
reading, works out the total time spent out of range, lists every
breach with its start, end, duration and peak temperature, gives a
spoilage verdict — SAFE, AT RISK or SPOILED — and keeps an alert
log of which shipments breached, when, and how badly.

## What it checks

| Check | Why it matters |
| --- | --- |
| Temperature status | IN RANGE, WARNING (within 0.5°C of a limit) or OUT OF RANGE, from the latest reading |
| Safe range | 2–8°C for vaccines, insulin and refrigerated medicines; 15–25°C for room-temperature medicines |
| Time out of range | Total minutes outside the safe range, added up across all breaches |
| Breaches | Each run of consecutive out-of-range readings, with start, end, duration, direction (too warm / too cold) and peak temperature |
| Spoilage verdict | SAFE / AT RISK / SPOILED, from the explained rule below |
| Alert log | One entry per breach: which shipment, when, how long, how serious, and what to do |

The spoilage rule is transparent: **a breach is a run of
consecutive readings outside the safe range, and each reading
stands for 15 minutes.**

- **SAFE** — no time out of range at all.
- **AT RISK** — some time out of range, but no single breach
  lasted 60 minutes or more. The shipment needs checking before
  use; the risk depends on the product.
- **SPOILED** — any single breach lasted 60 minutes or more.
  Treat the shipment as spoiled: do not use it until a qualified
  person clears it.

Two things the rule makes explicit: a temperature that recovers
afterwards does **not** undo a SPOILED verdict — the damage from
a long breach is already done — and freezing counts the same as
overheating: a breach below the low limit is as dangerous as one
above the high limit, especially for vaccines.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/coldchain-guard.git
cd coldchain-guard
```

## Run

**Command line — the built-in DEMO example (the full fleet report):**

```bash
python cli.py --example
```

**Command line — check one shipment:**

```bash
python cli.py --shipment CB-02
python cli.py --shipment "cold box 3"
```

**Command line — interactive (pick a shipment, view its log):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --example --json
python cli.py --shipment CB-05 --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8018
```

## Example

```bash
$ python cli.py --example

Cold-chain fleet report (DEMO data)
================================================================
Shipments: 6 | SAFE: 3 | AT RISK: 1 | SPOILED: 2

[SPOILED] Demo Cold Box 2 (DEMO) — CB-02 (Vaccines (DEMO))
  Route: Lafia → Demo Health Centre, Abuja | Sensor: DEMO-SEN-02
  Safe range: 2–8°C | Readings: 20 (every 15 minutes)
  Latest: 5.5°C | Highest: 13.1°C | Lowest: 4.8°C
  Status: IN RANGE | Time out of range: 2h 00m | Breaches: 1
  Breach: above the safe range, peak 13.1°C, 2h 00m (28 Dec 2026 08:00 – 28 Dec 2026 10:00)
  Demo Cold Box 2 (DEMO) (Vaccines (DEMO), Lafia → Demo Health Centre, Abuja, safe range 2–8°C): latest reading 5.5°C at 28 Dec 2026 10:45 — status IN RANGE, verdict SPOILED. A single breach lasted 2h 00m (threshold 60m) — treat the shipment as spoiled. A temperature that recovers afterwards does not undo this. (DEMO data)

[SPOILED] Demo Cold Box 5 (DEMO) — CB-05 (Vaccines (DEMO))
  Route: Makurdi → Demo Health Centre, Lafia | Sensor: DEMO-SEN-05
  Safe range: 2–8°C | Readings: 20 (every 15 minutes)
  Latest: 4.6°C | Highest: 5.1°C | Lowest: 0.5°C
  Status: IN RANGE | Time out of range: 1h 30m | Breaches: 1
  Breach: below the safe range, peak 0.5°C, 1h 30m (28 Dec 2026 08:00 – 28 Dec 2026 09:30)
  Demo Cold Box 5 (DEMO) (Vaccines (DEMO), Makurdi → Demo Health Centre, Lafia, safe range 2–8°C): latest reading 4.6°C at 28 Dec 2026 10:45 — status IN RANGE, verdict SPOILED. A single breach lasted 1h 30m (threshold 60m) — treat the shipment as spoiled. A temperature that recovers afterwards does not undo this. (DEMO data)

[AT RISK] Demo Cold Box 3 (DEMO) — CB-03 (Medicines (DEMO))
  Route: Keffi → Demo Clinic, Makurdi | Sensor: DEMO-SEN-03
  Safe range: 2–8°C | Readings: 20 (every 15 minutes)
  Latest: 4.5°C | Highest: 8.7°C | Lowest: 4.5°C
  Status: IN RANGE | Time out of range: 45m | Breaches: 1
  Breach: above the safe range, peak 8.7°C, 45m (28 Dec 2026 09:00 – 28 Dec 2026 09:45)
  Demo Cold Box 3 (DEMO) (Medicines (DEMO), Keffi → Demo Clinic, Makurdi, safe range 2–8°C): latest reading 4.5°C at 28 Dec 2026 11:45 — status IN RANGE, verdict AT RISK. 45m out of range in total, but the longest single breach was 45m — under the 60m spoilage threshold. Needs checking before use. (DEMO data)

[SAFE] Demo Cold Box 1 (DEMO) — CB-01 (Vaccines (DEMO))
  Route: Keffi → Demo Health Centre, Abuja | Sensor: DEMO-SEN-01
  Safe range: 2–8°C | Readings: 32 (every 15 minutes)
  Latest: 4.3°C | Highest: 7.6°C | Lowest: 4.2°C
  Status: IN RANGE | Time out of range: 0m | Breaches: 0
  Demo Cold Box 1 (DEMO) (Vaccines (DEMO), Keffi → Demo Health Centre, Abuja, safe range 2–8°C): latest reading 4.3°C at 28 Dec 2026 13:45 — status IN RANGE, verdict SAFE. No time out of range — every reading stayed inside the safe range. (DEMO data)

[SAFE] Demo Cold Box 6 (DEMO) — CB-06 (Room-temperature medicines (DEMO))
  Route: Abuja → Demo Clinic, Keffi | Sensor: DEMO-SEN-06
  Safe range: 15–25°C | Readings: 15 (every 15 minutes)
  Latest: 24.7°C | Highest: 24.7°C | Lowest: 19.5°C
  Status: WARNING | Time out of range: 0m | Breaches: 0
  Demo Cold Box 6 (DEMO) (Room-temperature medicines (DEMO), Abuja → Demo Clinic, Keffi, safe range 15–25°C): latest reading 24.7°C at 28 Dec 2026 11:30 — status WARNING, verdict SAFE. No time out of range — every reading stayed inside the safe range. (DEMO data)

[SAFE] Demo Fridge Unit 4 (DEMO) — FR-04 (Insulin (DEMO))
  Route: Abuja → Demo Health Centre, Keffi | Sensor: DEMO-SEN-04
  Safe range: 2–8°C | Readings: 24 (every 15 minutes)
  Latest: 4°C | Highest: 5°C | Lowest: 3.7°C
  Status: IN RANGE | Time out of range: 0m | Breaches: 0
  Demo Fridge Unit 4 (DEMO) (Insulin (DEMO), Abuja → Demo Health Centre, Keffi, safe range 2–8°C): latest reading 4°C at 28 Dec 2026 11:45 — status IN RANGE, verdict SAFE. No time out of range — every reading stayed inside the safe range. (DEMO data)

Alert log (DEMO):
  - CRITICAL: Demo Cold Box 2 (DEMO) rose to 13.1°C (limit 8°C) for 2h 00m (28 Dec 2026 08:00 – 28 Dec 2026 10:00). Treat as spoiled — do not use until a qualified person clears it.
  - CRITICAL: Demo Cold Box 5 (DEMO) fell to 0.5°C (limit 2°C) for 1h 30m (28 Dec 2026 08:00 – 28 Dec 2026 09:30). Treat as spoiled — do not use until a qualified person clears it.
  - WARNING: Demo Cold Box 3 (DEMO) rose to 8.7°C (limit 8°C) for 45m (28 Dec 2026 09:00 – 28 Dec 2026 09:45). Check the shipment before use.

What to do:
  - 2 shipments SPOILED in this DEMO fleet — quarantine them and do not use them until a qualified person clears them.
  - 1 shipment AT RISK — check each one before use.
  - This is DEMO data — every shipment, route, sensor and temperature reading is fictional and made up. It cannot certify a real vaccine or medicine as safe.
  - A SPOILED verdict in this demo means one breach lasted 60 minutes or more. A real spoilage decision needs the product's own stability data, a calibrated logger and, for vaccines, the vaccine vial monitor.
```

All shipment names, routes, sensors and temperature readings in
the examples are fictional DEMO data. No real company, hospital,
pharmacy, distributor, person or organisation is named.

## Project structure

```
coldchain-guard/
├── checker.py             # temperature engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8018)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **There are no live sensors behind this tool.** It does not
  read a thermometer, a data logger, a fridge or any device. It
  checks only its own built-in list of made-up readings.
- **All data is fictional DEMO data.** The six shipments, their
  names, routes, sensors and every temperature reading were
  invented for this project so the monitoring logic can be
  demonstrated and tested. No real company, hospital, pharmacy,
  distributor, person or organisation is named anywhere in this
  project.
- **It cannot certify a real vaccine or medicine as safe.** A
  SAFE verdict here means "safe in the fictional demo data",
  nothing more. A real spoilage decision needs a calibrated
  logger, the product's own stability data, the manufacturer's
  guidance and, for vaccines, the vaccine vial monitor. Never
  use this tool to decide whether a real shipment is safe to
  use — if a real shipment went out of range, quarantine it and
  get a qualified person to check it.
- **The 60-minute spoilage rule is a demo rule, not a standard.**
  Real cold-chain limits depend on the product, how far out of
  range it went, and for how long; some vaccines tolerate a
  short excursion and some do not. This tool's rule is a simple,
  explained stand-in so the logic can be shown and tested.
- **It cannot send SMS alerts or contact anyone.** The "alert
  log" is a list printed by this tool, not a live alerting
  system — a real deployment would need sensors, connectivity
  and a messaging service.
- **It cannot monitor a fridge in real time.** Readings here are
  a fixed, made-up log; nothing updates while the tool runs.

## Notes and limits

- Readings are spaced 15 minutes apart, and a breach of N
  readings counts as N × 15 minutes out of range. A real logger
  might sample more often and catch shorter excursions.
- The latest reading alone can mislead: Demo Cold Box 2 reads
  a healthy 5.5°C at the end of its log, but it spent two hours
  at up to 13.1°C earlier — which is why the verdict comes from
  the breach log, not the latest reading.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
