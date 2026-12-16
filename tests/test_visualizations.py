"""Tests for company mind maps and comparable trend charts."""

from __future__ import annotations

import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from visualizations import company_mindmap, compatible_trend_chart, load_company_catalogue

ROOT = Path(__file__).resolve().parents[1]


class VisualizationTests(unittest.TestCase):
    def test_catalogue_is_sourced_and_mindmap_contains_key_organizations(self):
        catalogue = load_company_catalogue(ROOT / "data" / "company_landscape.json")
        diagram = company_mindmap(catalogue)
        self.assertIn("OpenAI", diagram)
        self.assertIn("NVIDIA", diagram)
        self.assertIn("Neuralink", diagram)
        self.assertIn("Gemini Robotics 2.5", diagram)

    def test_trend_chart_uses_one_compatible_group_only(self):
        base = {
            "system": "Example model",
            "sector": "research",
            "indicator": "task_success",
            "unit": "percentage_points",
            "population": "evaluation cohort A",
            "method": "fixed benchmark v1",
        }
        observations = [
            {**base, "period_start": "2026-02-01", "value": 72.0},
            {**base, "period_start": "2026-01-01", "value": 68.0},
        ]
        chart = compatible_trend_chart(observations)
        self.assertIn("xychart-beta", chart)
        self.assertIn('"2026-01-01", "2026-02-01"', chart)
        self.assertIn("68, 72", chart)

    def test_trend_chart_rejects_mixed_units(self):
        first = {
            "system": "Example", "sector": "research", "indicator": "latency",
            "unit": "milliseconds", "population": "same", "method": "same",
            "period_start": "2026-01-01", "value": 100,
        }
        second = {**first, "unit": "seconds", "period_start": "2026-02-01", "value": 0.1}
        with self.assertRaises(ValueError):
            compatible_trend_chart([first, second])

    def test_catalogue_rejects_missing_source_url(self):
        bad = {
            "schema_version": "1.0",
            "companies": [{"company": "Example", "products": [{"name": "Model"}]}],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "catalogue.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_company_catalogue(path)


    def test_catalogue_rejects_unsafe_and_malformed_urls(self):
        for url in (
            "javascript:alert(1)",
            "file:///etc/passwd",
            "//example.org/model",
            "https://user:secret@example.org/model",
            "https://example.org:bad/model",
            "https://",
        ):
            bad = {
                "schema_version": "1.0",
                "companies": [{
                    "company": "Example",
                    "sector": "Research",
                    "products": [{"name": "Model", "source_url": url}],
                }],
            }
            with self.subTest(url=url), tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "catalogue.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_company_catalogue(path)

    def test_catalogue_rejects_symlink_and_oversized_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            target = root / "target.json"
            link = root / "link.json"
            target.write_text(
                json.dumps({"schema_version": "1.0", "companies": [{"company": "A", "sector": "B", "products": []}]}),
                encoding="utf-8",
            )
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                load_company_catalogue(link)

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "large.json"
            path.write_text(" " * 32, encoding="utf-8")
            with patch("visualizations.MAX_CATALOGUE_BYTES", 16):
                with self.assertRaisesRegex(ValueError, "5 MB"):
                    load_company_catalogue(path)

    def test_mindmap_collapses_newlines_and_mermaid_delimiters(self):
        diagram = company_mindmap({
            "companies": [{
                "company": "Example" + chr(10) + "  root((Injected))",
                "sector": "Research | fake node",
                "products": [{"name": "Model" + chr(10) + "  evil"}],
            }]
        })
        self.assertEqual(diagram.count("mindmap"), 1)
        self.assertNotIn("root((Injected))", diagram)
        self.assertNotIn("|", diagram)
        self.assertIn("Example root Injected", diagram)

    def test_chart_rejects_non_finite_values_and_bad_dates(self):
        base = {
            "system": "Example",
            "sector": "research",
            "indicator": "task_success",
            "unit": "percent",
            "population": "cohort A",
            "method": "benchmark v1",
            "period_start": "2026-01-01",
            "value": 10.0,
        }
        for value in (float("nan"), float("inf"), -float("inf"), True):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "finite numbers"):
                    compatible_trend_chart([{**base, "value": value}])
        for period in ("20260101", "2026-1-1", "not-a-date"):
            with self.subTest(period=period):
                with self.assertRaisesRegex(ValueError, "ISO dates"):
                    compatible_trend_chart([{**base, "period_start": period}])

    def test_chart_title_is_sanitized_before_mermaid_emission(self):
        base = {
            "system": "Example" + chr(10) + "  root((Injected))",
            "sector": "research",
            "indicator": "task_success",
            "unit": "percent",
            "population": "cohort A",
            "method": "benchmark v1",
            "period_start": "2026-01-01",
            "value": 10.0,
        }
        chart = compatible_trend_chart([base])
        self.assertNotIn("root((Injected))", chart)


if __name__ == "__main__":
    unittest.main()
