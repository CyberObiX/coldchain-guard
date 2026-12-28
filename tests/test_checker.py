"""Tests for ColdChain Guard."""

import json
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from checker import (  # noqa: E402
    DEMO_SHIPMENTS,
    READING_INTERVAL_MINUTES,
    SPOILAGE_THRESHOLD_MINUTES,
    Breach,
    Reading,
    Shipment,
    check_shipment,
    find_breaches,
    fleet_advice,
    fleet_report,
    format_duration,
    format_time,
    get_shipment,
    is_out_of_range,
    temperature_status,
    total_time_out_of_range,
    verdict_for_breaches,
)

HERE = Path(__file__).parent.parent

ALLOWED_AREAS = {"Keffi", "Abuja", "Lafia", "Makurdi"}


class TestDemoData(unittest.TestCase):
    def test_demo_fleet_has_six_shipments(self):
        self.assertEqual(len(DEMO_SHIPMENTS), 6)

    def test_every_demo_shipment_is_labelled_demo(self):
        for shipment in DEMO_SHIPMENTS:
            with self.subTest(name=shipment.name):
                self.assertIn("(DEMO)", shipment.name)

    def test_demo_routes_use_plausible_nigerian_towns(self):
        for shipment in DEMO_SHIPMENTS:
            with self.subTest(name=shipment.name):
                self.assertIn(shipment.origin, ALLOWED_AREAS)

    def test_demo_shipments_have_sensible_ranges(self):
        for shipment in DEMO_SHIPMENTS:
            with self.subTest(name=shipment.name):
                self.assertLess(shipment.min_c, shipment.max_c)
                self.assertGreaterEqual(shipment.min_c, -5)
                self.assertLessEqual(shipment.max_c, 30)

    def test_demo_readings_are_fifteen_minutes_apart(self):
        for shipment in DEMO_SHIPMENTS:
            for first, second in zip(shipment.readings,
                                     shipment.readings[1:]):
                delta = (second.timestamp - first.timestamp).total_seconds()
                self.assertEqual(delta, READING_INTERVAL_MINUTES * 60)

    def test_demo_readings_are_plausible_temperatures(self):
        for shipment in DEMO_SHIPMENTS:
            for reading in shipment.readings:
                self.assertGreater(reading.temp_c, -10)
                self.assertLess(reading.temp_c, 45)

    def test_demo_fleet_covers_all_three_verdicts(self):
        verdicts = {check_shipment(s).verdict for s in DEMO_SHIPMENTS}
        self.assertEqual(verdicts, {"SAFE", "AT RISK", "SPOILED"})

    def test_demo_sensor_ids_are_fictional(self):
        for shipment in DEMO_SHIPMENTS:
            self.assertTrue(shipment.sensor_id.startswith("DEMO-SEN-"))


class TestFormatting(unittest.TestCase):
    def test_format_duration(self):
        self.assertEqual(format_duration(0), "0m")
        self.assertEqual(format_duration(45), "45m")
        self.assertEqual(format_duration(60), "1h 00m")
        self.assertEqual(format_duration(90), "1h 30m")
        self.assertEqual(format_duration(120), "2h 00m")

    def test_format_time(self):
        self.assertEqual(format_time(datetime(2026, 12, 28, 6, 15)),
                         "28 Dec 2026 06:15")

    def test_is_out_of_range(self):
        shipment = DEMO_SHIPMENTS[0]  # 2–8°C
        self.assertFalse(is_out_of_range(4.5, shipment))
        self.assertFalse(is_out_of_range(2.0, shipment))
        self.assertFalse(is_out_of_range(8.0, shipment))
        self.assertTrue(is_out_of_range(8.1, shipment))
        self.assertTrue(is_out_of_range(1.9, shipment))


class TestBreachDetection(unittest.TestCase):
    def test_no_breach_when_all_in_range(self):
        # FR-04: every reading inside 2–8°C.
        self.assertEqual(find_breaches(DEMO_SHIPMENTS[3]), [])

    def test_cb02_single_long_breach_above(self):
        breaches = find_breaches(DEMO_SHIPMENTS[1])
        self.assertEqual(len(breaches), 1)
        breach = breaches[0]
        self.assertEqual(breach.direction, "above")
        self.assertEqual(breach.peak_temp_c, 13.1)
        self.assertEqual(breach.readings_count, 8)
        self.assertEqual(breach.duration_minutes, 120)
        self.assertEqual(format_time(breach.start), "28 Dec 2026 08:00")
        self.assertEqual(format_time(breach.end), "28 Dec 2026 10:00")

    def test_cb05_single_long_breach_below(self):
        breaches = find_breaches(DEMO_SHIPMENTS[4])
        self.assertEqual(len(breaches), 1)
        breach = breaches[0]
        self.assertEqual(breach.direction, "below")
        self.assertEqual(breach.peak_temp_c, 0.5)
        self.assertEqual(breach.readings_count, 6)
        self.assertEqual(breach.duration_minutes, 90)
        self.assertEqual(format_time(breach.start), "28 Dec 2026 08:00")
        self.assertEqual(format_time(breach.end), "28 Dec 2026 09:30")

    def test_cb03_single_short_breach(self):
        breaches = find_breaches(DEMO_SHIPMENTS[2])
        self.assertEqual(len(breaches), 1)
        self.assertEqual(breaches[0].duration_minutes, 45)
        self.assertEqual(breaches[0].peak_temp_c, 8.7)

    def test_two_separate_breaches_are_two_breaches(self):
        shipment = Shipment(
            shipment_id="TEST-1",
            name="Test Box (DEMO)",
            product="Vaccines (DEMO)",
            origin="Keffi",
            destination="Demo Health Centre, Abuja",
            min_c=2.0,
            max_c=8.0,
            sensor_id="DEMO-SEN-99",
            readings=[
                Reading(datetime(2026, 12, 28, 6, 0), 5.0),
                Reading(datetime(2026, 12, 28, 6, 15), 9.0),
                Reading(datetime(2026, 12, 28, 6, 30), 5.0),
                Reading(datetime(2026, 12, 28, 6, 45), 9.5),
                Reading(datetime(2026, 12, 28, 7, 0), 5.0),
            ],
        )
        breaches = find_breaches(shipment)
        self.assertEqual(len(breaches), 2)
        self.assertEqual(total_time_out_of_range(shipment), 30)

    def test_total_time_out_of_range(self):
        self.assertEqual(total_time_out_of_range(DEMO_SHIPMENTS[1]), 120)
        self.assertEqual(total_time_out_of_range(DEMO_SHIPMENTS[2]), 45)
        self.assertEqual(total_time_out_of_range(DEMO_SHIPMENTS[0]), 0)


class TestStatus(unittest.TestCase):
    def test_in_range_when_latest_comfortably_inside(self):
        # CB-01 latest reading 4.3°C, range 2–8°C.
        self.assertEqual(temperature_status(DEMO_SHIPMENTS[0]),
                         "IN RANGE")

    def test_warning_when_latest_near_the_limit(self):
        # CB-06 latest reading 24.7°C, range 15–25°C.
        self.assertEqual(temperature_status(DEMO_SHIPMENTS[5]),
                         "WARNING")

    def test_out_of_range_when_latest_outside(self):
        shipment = Shipment(
            shipment_id="TEST-2",
            name="Test Box (DEMO)",
            product="Vaccines (DEMO)",
            origin="Keffi",
            destination="Demo Health Centre, Abuja",
            min_c=2.0,
            max_c=8.0,
            sensor_id="DEMO-SEN-99",
            readings=[
                Reading(datetime(2026, 12, 28, 6, 0), 5.0),
                Reading(datetime(2026, 12, 28, 6, 15), 11.2),
            ],
        )
        self.assertEqual(temperature_status(shipment), "OUT OF RANGE")

    def test_no_readings_raises(self):
        shipment = Shipment(
            shipment_id="TEST-3",
            name="Test Box (DEMO)",
            product="Vaccines (DEMO)",
            origin="Keffi",
            destination="Demo Health Centre, Abuja",
            min_c=2.0,
            max_c=8.0,
            sensor_id="DEMO-SEN-99",
            readings=[],
        )
        with self.assertRaises(ValueError):
            temperature_status(shipment)


class TestVerdicts(unittest.TestCase):
    def test_no_breach_is_safe(self):
        verdict, reason = verdict_for_breaches([])
        self.assertEqual(verdict, "SAFE")
        self.assertIn("No time out of range", reason)

    def test_short_breach_is_at_risk(self):
        breach = Breach(
            start=datetime(2026, 12, 28, 9, 0),
            end=datetime(2026, 12, 28, 9, 45),
            duration_minutes=45,
            direction="above",
            peak_temp_c=8.7,
            readings_count=3,
        )
        verdict, reason = verdict_for_breaches([breach])
        self.assertEqual(verdict, "AT RISK")
        self.assertIn("45m", reason)

    def test_breach_at_threshold_is_spoiled(self):
        breach = Breach(
            start=datetime(2026, 12, 28, 8, 0),
            end=datetime(2026, 12, 28, 9, 0),
            duration_minutes=SPOILAGE_THRESHOLD_MINUTES,
            direction="above",
            peak_temp_c=10.0,
            readings_count=4,
        )
        verdict, _reason = verdict_for_breaches([breach])
        self.assertEqual(verdict, "SPOILED")

    def test_breach_just_under_threshold_is_at_risk(self):
        breach = Breach(
            start=datetime(2026, 12, 28, 8, 0),
            end=datetime(2026, 12, 28, 8, 45),
            duration_minutes=SPOILAGE_THRESHOLD_MINUTES - 15,
            direction="above",
            peak_temp_c=10.0,
            readings_count=3,
        )
        verdict, _reason = verdict_for_breaches([breach])
        self.assertEqual(verdict, "AT RISK")

    def test_two_short_breaches_do_not_add_up_to_spoiled(self):
        # Two 45-minute breaches = 90 minutes total, but no single
        # breach reaches the 60-minute threshold.
        breaches = [
            Breach(datetime(2026, 12, 28, 8, 0),
                   datetime(2026, 12, 28, 8, 45), 45, "above", 9.0, 3),
            Breach(datetime(2026, 12, 28, 10, 0),
                   datetime(2026, 12, 28, 10, 45), 45, "above", 9.2, 3),
        ]
        verdict, _reason = verdict_for_breaches(breaches)
        self.assertEqual(verdict, "AT RISK")


class TestShipmentCheck(unittest.TestCase):
    def test_cb02_spoiled_despite_recovery(self):
        # CB-02 recovered to 5.5°C, but the 120-minute breach
        # already spoiled it.
        result = check_shipment(DEMO_SHIPMENTS[1])
        self.assertEqual(result.verdict, "SPOILED")
        self.assertEqual(result.status, "IN RANGE")
        self.assertEqual(result.time_out_minutes, 120)
        self.assertEqual(result.current_temp_c, 5.5)
        self.assertEqual(result.max_temp_c, 13.1)
        self.assertEqual(result.min_temp_c, 4.8)

    def test_cb05_spoiled_by_freezing(self):
        result = check_shipment(DEMO_SHIPMENTS[4])
        self.assertEqual(result.verdict, "SPOILED")
        self.assertEqual(result.time_out_minutes, 90)
        self.assertEqual(result.min_temp_c, 0.5)

    def test_cb03_at_risk(self):
        result = check_shipment(DEMO_SHIPMENTS[2])
        self.assertEqual(result.verdict, "AT RISK")
        self.assertEqual(result.time_out_minutes, 45)

    def test_cb01_safe(self):
        result = check_shipment(DEMO_SHIPMENTS[0])
        self.assertEqual(result.verdict, "SAFE")
        self.assertEqual(result.time_out_minutes, 0)
        self.assertEqual(result.max_temp_c, 7.6)

    def test_cb06_warning_status_but_safe_verdict(self):
        result = check_shipment(DEMO_SHIPMENTS[5])
        self.assertEqual(result.status, "WARNING")
        self.assertEqual(result.verdict, "SAFE")

    def test_reason_names_the_shipment_and_verdict(self):
        result = check_shipment(DEMO_SHIPMENTS[1])
        self.assertIn("Demo Cold Box 2 (DEMO)", result.reason)
        self.assertIn("SPOILED", result.reason)
        self.assertIn("DEMO data", result.reason)


class TestLookup(unittest.TestCase):
    def test_lookup_by_id(self):
        self.assertEqual(get_shipment("CB-02").shipment_id, "CB-02")

    def test_lookup_by_id_case_insensitive(self):
        self.assertEqual(get_shipment("cb-05").shipment_id, "CB-05")

    def test_lookup_by_name_substring(self):
        self.assertEqual(get_shipment("cold box 3").shipment_id, "CB-03")
        self.assertEqual(get_shipment("fridge unit").shipment_id, "FR-04")

    def test_lookup_unknown_raises(self):
        for bad in ("", "CB-99", "nowhere", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    get_shipment(bad)


class TestFleetReport(unittest.TestCase):
    def test_counts(self):
        report = fleet_report()
        self.assertEqual(report.total, 6)
        self.assertEqual(report.safe_count, 3)
        self.assertEqual(report.at_risk_count, 1)
        self.assertEqual(report.spoiled_count, 2)

    def test_results_ranked_worst_first(self):
        report = fleet_report()
        ids = [r.shipment.shipment_id for r in report.results]
        self.assertEqual(ids, ["CB-02", "CB-05", "CB-03",
                               "CB-01", "CB-06", "FR-04"])

    def test_worst_property(self):
        report = fleet_report()
        self.assertEqual(report.worst.shipment.shipment_id, "CB-02")
        self.assertEqual(report.worst.verdict, "SPOILED")

    def test_alert_log_has_three_entries_earliest_first(self):
        report = fleet_report()
        self.assertEqual(len(report.alerts), 3)
        self.assertEqual(
            [a.shipment_id for a in report.alerts],
            ["CB-02", "CB-05", "CB-03"],
        )
        self.assertEqual(
            [a.severity for a in report.alerts],
            ["CRITICAL", "CRITICAL", "WARNING"],
        )

    def test_alert_messages_state_the_action(self):
        report = fleet_report()
        self.assertIn("Treat as spoiled", report.alerts[0].message)
        self.assertIn("Check the shipment before use",
                      report.alerts[2].message)

    def test_advice_warns_about_spoiled_shipments(self):
        advice = fleet_advice(fleet_report())
        self.assertTrue(advice[0].startswith("2 shipments SPOILED"))
        self.assertTrue(any("DEMO data" in a for a in advice))
        self.assertTrue(any("vaccine vial monitor" in a for a in advice))


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Demo Cold Box 2 (DEMO)", result.stdout)
        self.assertIn("SPOILED", result.stdout)
        self.assertIn("AT RISK", result.stdout)
        self.assertIn("SAFE", result.stdout)
        self.assertIn("Alert log", result.stdout)
        self.assertIn("DEMO data", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertTrue(data["demo"])
        self.assertEqual(data["total"], 6)
        self.assertEqual(data["safe"], 3)
        self.assertEqual(data["at_risk"], 1)
        self.assertEqual(data["spoiled"], 2)
        self.assertEqual(len(data["alerts"]), 3)
        first = data["results"][0]
        self.assertEqual(first["shipment_id"], "CB-02")
        self.assertEqual(first["verdict"], "SPOILED")
        self.assertEqual(first["time_out_minutes"], 120)
        self.assertTrue(first["demo"])

    def test_cli_shipment_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--shipment", "CB-05"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Demo Cold Box 5 (DEMO)", result.stdout)
        self.assertIn("SPOILED", result.stdout)
        self.assertIn("1h 30m", result.stdout)
        self.assertIn("Temperature log", result.stdout)
        self.assertIn("OUT OF RANGE", result.stdout)

    def test_cli_shipment_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--shipment", "CB-03", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["shipment_id"], "CB-03")
        self.assertEqual(data["verdict"], "AT RISK")
        self.assertEqual(len(data["readings"]), 20)
        self.assertEqual(len(data["breaches"]), 1)

    def test_cli_interactive_pick_and_quit(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--interactive"],
            input="2\nn\n",
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Demo Cold Box 2 (DEMO)", result.stdout)
        self.assertIn("SPOILED", result.stdout)

    def test_cli_invalid_shipment_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--shipment", "CB-99"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
