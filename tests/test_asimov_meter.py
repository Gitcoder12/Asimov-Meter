import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from asimov_meter import Observation, build_report, load_ledger, save_ledger


def observation(**overrides):
    values = dict(
        id="obs-1", system="Example system", sector="education",
        indicator="completion_rate_change", direction="benefit", value=4.2,
        unit="percentage_points", period_start="2025-01-01", period_end="2025-03-31",
        population="One evaluated cohort", method="Pre/post study with stated comparison group",
        source_url="https://example.org/report", verification="reported", notes="",
        recorded_at="2025-04-01T00:00:00+00:00",
    )
    values.update(overrides)
    return Observation.from_dict(values)


class ObservationTests(unittest.TestCase):
    def test_rejects_non_http_source(self):
        with self.assertRaises(ValueError):
            observation(source_url="not-a-url")

    def test_rejects_reversed_period(self):
        with self.assertRaises(ValueError):
            observation(period_start="2025-04-01", period_end="2025-03-31")

    def test_rejects_non_finite_value(self):
        with self.assertRaises(ValueError):
            observation(value=float("nan"))

    def test_report_keeps_units_and_indicators_separate(self):
        report = build_report([
            observation(),
            observation(id="obs-2", value=2.0),
            observation(id="obs-3", indicator="energy_use", unit="kWh", value=8),
        ])
        self.assertEqual(report["observation_count"], 3)
        self.assertEqual(report["group_count"], 2)
        self.assertIn("do not establish causality", report["interpretation"])

    def test_atomic_ledger_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            save_ledger(path, [observation()])
            loaded = load_ledger(path)
            self.assertEqual(loaded[0].id, "obs-1")
            self.assertEqual(loaded[0].value, 4.2)

    def test_report_does_not_pool_different_populations_or_methods(self):
        report = build_report([
            observation(),
            observation(id="obs-2", population="A different cohort"),
            observation(id="obs-3", method="A different study design"),
        ])
        self.assertEqual(report["group_count"], 3)
        self.assertTrue(all("population" in group and "method" in group for group in report["groups"]))

    def test_ledger_rejects_duplicate_ids_before_saving(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            with self.assertRaisesRegex(ValueError, "duplicate observation IDs"):
                save_ledger(path, [observation(), observation()])
            self.assertFalse(path.exists())


    def test_rejects_credentials_malformed_ports_and_non_http_source_urls(self):
        for url in (
            "javascript:alert(1)",
            "file:///etc/passwd",
            "//example.org/report",
            "https://user:secret@example.org/report",
            "https://example.org:bad/report",
            "https://",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    observation(source_url=url)

    def test_recorded_at_requires_timezone_offset(self):
        with self.assertRaisesRegex(ValueError, "timezone offset"):
            observation(recorded_at="2025-04-01T00:00:00")
        with self.assertRaises(ValueError):
            observation(recorded_at="not a timestamp")

    def test_period_dates_require_iso_date_shape(self):
        for value in ("20250101", "2025-1-1", "yesterday"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    observation(period_start=value)

    def test_from_dict_normalizes_missing_required_fields(self):
        with self.assertRaisesRegex(ValueError, "fields are missing"):
            Observation.from_dict({"id": "missing-required-fields"})

    def test_ledger_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            path.write_text('[{"id":"one","id":"two"}]', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
                load_ledger(path)

    def test_ledger_file_size_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            path.write_text("[]" + (" " * 32), encoding="utf-8")
            with patch("asimov_meter.MAX_LEDGER_BYTES", 8):
                with self.assertRaisesRegex(ValueError, "size limit"):
                    load_ledger(path)

    def test_ledger_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            link = root / "link.json"
            target.write_text("[]", encoding="utf-8")
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                load_ledger(link)

    def test_save_ledger_rejects_duplicate_ids_before_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            with self.assertRaisesRegex(ValueError, "duplicate observation IDs"):
                save_ledger(path, [observation(), observation()])
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
