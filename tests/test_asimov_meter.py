from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

from asimov_meter import (
    Observation,
    build_report,
    export_csv,
    load_ledger,
    main,
    save_ledger,
)

ROOT = Path(__file__).resolve().parents[1]


def observation(**overrides: Any) -> Observation:
    values: dict[str, Any] = {
        "id": "obs-1",
        "system": "Example system",
        "sector": "education",
        "indicator": "completion_rate_change",
        "direction": "benefit",
        "value": 4.2,
        "unit": "percentage_points",
        "period_start": "2025-01-01",
        "period_end": "2025-03-31",
        "population": "One evaluated cohort",
        "method": "Pre/post study with stated comparison group",
        "source_url": "https://example.org/report",
        "verification": "reported",
        "notes": "",
        "recorded_at": "2025-04-01T00:00:00+00:00",
    }
    values.update(overrides)
    return Observation.from_dict(values)


class ObservationTests(unittest.TestCase):
    def test_rejects_non_http_and_malformed_sources(self) -> None:
        bad_urls = [
            "not-a-url",
            "ftp://example.org/report",
            "https://",
            "https://:80/report",
            "https://user@/report",
            "https://example.org:99999/report",
            "https://example.org:abc/report",
            "https://example.org/with space",
            "https://example.org/with\nnewline",
        ]
        for url in bad_urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                observation(source_url=url)

    def test_rejects_reversed_and_non_standard_periods(self) -> None:
        with self.assertRaises(ValueError):
            observation(period_start="2025-04-01", period_end="2025-03-31")
        for bad_date in ("20250101", "2025-W01-1", "2025-1-1", "2025-02-30", 20250101):
            with self.subTest(period_start=bad_date), self.assertRaises(ValueError):
                observation(period_start=bad_date)

    def test_rejects_non_finite_and_boolean_values(self) -> None:
        for bad_value in (float("nan"), float("inf"), float("-inf"), True, False, "4.2"):
            with self.subTest(value=bad_value), self.assertRaises(ValueError):
                observation(value=bad_value)

    def test_rejects_missing_unknown_and_invalid_field_types(self) -> None:
        with self.assertRaises(ValueError):
            Observation.from_dict({"id": "obs-1"})
        with self.assertRaises(ValueError):
            observation(unexpected_field="x")
        with self.assertRaises(ValueError):
            observation(notes=123)
        with self.assertRaises(ValueError):
            observation(recorded_at=12345)
        with self.assertRaises(ValueError):
            observation(recorded_at="2025-04-01")
        with self.assertRaises(ValueError):
            observation(direction="positive")
        with self.assertRaises(ValueError):
            observation(verification="verified")
        with self.assertRaises(ValueError):
            observation(system="   ")

    def test_report_keeps_units_and_indicators_separate(self) -> None:
        report = build_report([
            observation(),
            observation(id="obs-2", value=2.0),
            observation(id="obs-3", indicator="energy_use", unit="kWh", value=8),
        ])
        self.assertEqual(report["observation_count"], 3)
        self.assertEqual(report["group_count"], 2)
        self.assertIn("do not establish causality", report["interpretation"])

    def test_atomic_ledger_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            save_ledger(path, [observation()])
            loaded = load_ledger(path)
            self.assertEqual(loaded[0].id, "obs-1")
            self.assertEqual(loaded[0].value, 4.2)

    def test_report_does_not_pool_different_populations_or_methods(self) -> None:
        report = build_report([
            observation(),
            observation(id="obs-2", population="A different cohort"),
            observation(id="obs-3", method="A different study design"),
        ])
        self.assertEqual(report["group_count"], 3)
        self.assertTrue(all("population" in group and "method" in group for group in report["groups"]))

    def test_ledger_rejects_duplicate_ids_and_non_array_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            save_ledger(path, [observation(), observation()])
            with self.assertRaises(ValueError):
                load_ledger(path)
            path.write_text('{"not": "an array"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_ledger(path)

    def test_export_csv_round_trips_unicode_and_multiline_notes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "nested" / "observations.csv"
            record = observation(
                value=-1.75,
                notes='Cohort A — "quoted", line 1\nline 2 with café & 日本語',
            )
            export_csv(csv_path, [record])
            with csv_path.open("r", encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["id"], "obs-1")
            self.assertEqual(rows[0]["value"], "-1.75")
            self.assertEqual(rows[0]["notes"], record.notes)

    def test_cli_end_to_end_supports_ledger_before_and_after_subcommand(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.json"
            csv_out = Path(directory) / "out.csv"

            # Add using --ledger after subcommand, including negative value and Unicode notes
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                rc = main([
                    "add",
                    "--ledger", str(ledger),
                    "--system", "TutorBot",
                    "--sector", "education",
                    "--indicator", "error_rate_change",
                    "--direction", "benefit",
                    "--value", "-3.5",
                    "--unit", "percentage_points",
                    "--period-start", "2025-01-01",
                    "--period-end", "2025-02-01",
                    "--population", "Cohort A",
                    "--method", "Controlled trial",
                    "--source-url", "https://example.org/study-1",
                    "--notes", "Line 1\nLine 2 — café",
                ])
            self.assertEqual(rc, 0)
            added = json.loads(stdout.getvalue())
            self.assertEqual(added["value"], -3.5)
            self.assertEqual(added["verification"], "reported")

            # List using --ledger before subcommand
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                rc = main(["--ledger", str(ledger), "list"])
            self.assertEqual(rc, 0)
            listed = json.loads(stdout.getvalue())
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0]["id"], added["id"])

            # Report using --ledger after subcommand
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                rc = main(["report", "--ledger", str(ledger)])
            self.assertEqual(rc, 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["observation_count"], 1)
            self.assertEqual(report["group_count"], 1)
            self.assertEqual(report["groups"][0]["mean"], -3.5)

            # Export CSV using --ledger after subcommand
            rc = main(["export-csv", "--ledger", str(ledger), str(csv_out)])
            self.assertEqual(rc, 0)
            with csv_out.open("r", encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["system"], "TutorBot")

    def test_cli_returns_clean_error_for_malformed_ledger_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "bad.json"
            ledger.write_text(json.dumps([{"id": "incomplete"}]), encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                rc = main(["--ledger", str(ledger), "list"])
            self.assertEqual(rc, 2)
            self.assertIn("missing required observation fields", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_repository_ledger_and_schema_invariants(self) -> None:
        self.assertEqual(json.loads((ROOT / "data" / "observations.json").read_text(encoding="utf-8")), [])
        schema = json.loads((ROOT / "data" / "observation.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            schema["$id"],
            "https://github.com/Gitcoder12/Asimov-Meter/blob/main/data/observation.schema.json",
        )
        proc = subprocess.run(
            [sys.executable, str(ROOT / "asimov_meter.py"), "report"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["observation_count"], 0)


if __name__ == "__main__":
    unittest.main()
