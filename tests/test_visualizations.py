"""Tests for company mind maps and comparable trend charts."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from asimov_meter import Observation
from visualizations import (
    company_mindmap,
    compatible_trend_chart,
    load_company_catalogue,
)

ROOT = Path(__file__).resolve().parents[1]


class VisualizationTests(unittest.TestCase):
    def test_catalogue_is_sourced_and_mindmap_contains_key_organizations(self) -> None:
        catalogue = load_company_catalogue(ROOT / "data" / "company_landscape.json")
        diagram = company_mindmap(catalogue)
        self.assertIn("OpenAI", diagram)
        self.assertIn("NVIDIA", diagram)
        self.assertIn("Neuralink", diagram)
        self.assertIn("Gemini Robotics 2.5", diagram)

    def test_trend_chart_uses_one_compatible_group_only(self) -> None:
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

    def test_trend_chart_accepts_observation_dataclass_instances(self) -> None:
        first = Observation.from_dict({
            "id": "obs-1",
            "system": "Example model",
            "sector": "research",
            "indicator": "task_success",
            "direction": "benefit",
            "value": -0.0,
            "unit": "percentage_points",
            "period_start": "2026-01-01",
            "period_end": "2026-01-31",
            "population": "cohort A",
            "method": "benchmark v1",
            "source_url": "https://example.org/r1",
            "verification": "reported",
        })
        second = Observation.from_dict({
            "id": "obs-2",
            "system": "Example model",
            "sector": "research",
            "indicator": "task_success",
            "direction": "benefit",
            "value": 5.5,
            "unit": "percentage_points",
            "period_start": "2026-02-01",
            "period_end": "2026-02-28",
            "population": "cohort A",
            "method": "benchmark v1",
            "source_url": "https://example.org/r2",
            "verification": "reported",
        })
        chart = compatible_trend_chart([second, first])
        self.assertIn('"2026-01-01", "2026-02-01"', chart)
        self.assertIn("line [0, 5.5]", chart)

    def test_trend_chart_rejects_mixed_units_non_finite_and_invalid_dates(self) -> None:
        base = {
            "system": "Example",
            "sector": "research",
            "indicator": "latency",
            "unit": "milliseconds",
            "population": "same",
            "method": "same",
            "period_start": "2026-01-01",
            "value": 100,
        }
        second = {**base, "unit": "seconds", "period_start": "2026-02-01", "value": 0.1}
        with self.assertRaises(ValueError):
            compatible_trend_chart([base, second])
        with self.assertRaises(ValueError):
            compatible_trend_chart([])
        for bad_value in (float("nan"), float("inf"), float("-inf"), True, "100"):
            with self.subTest(value=bad_value), self.assertRaises(ValueError):
                compatible_trend_chart([{**base, "value": bad_value}])
        for bad_date in (None, "", "20260101", "not-a-date"):
            with self.subTest(period_start=bad_date), self.assertRaises(ValueError):
                compatible_trend_chart([{**base, "period_start": bad_date}])
        with self.assertRaises(ValueError):
            compatible_trend_chart([{**base, "unit": "   "}])

    def test_mindmap_and_trend_chart_neutralize_mermaid_injection(self) -> None:
        catalogue = {
            "schema_version": "1.0",
            "companies": [
                {
                    "company": "Acme\nclick Evil javascript:alert(1)",
                    "sector": None,
                    "products": [{"name": 'Bot "Alpha" [v1]\\`test`', "source_url": "https://example.org/bot"}],
                },
            ],
        }
        diagram = company_mindmap(catalogue)
        lines = diagram.splitlines()
        self.assertEqual(len(lines), 5)
        self.assertIn("Unclassified", lines[3])
        self.assertNotIn("javascript:alert(1)", diagram)
        self.assertIn("Acme click Evil javascript:alert1", lines[2])
        self.assertNotIn("\\", lines[4])
        self.assertNotIn("`", lines[4])

    def test_catalogue_rejects_invalid_structure_and_urls(self) -> None:
        bad_payloads: list[object] = [
            [],
            {"schema_version": "2.0", "companies": []},
            {
                "schema_version": "1.0",
                "companies": [{"company": "Example", "products": [{"name": "Model"}]}],
            },
            {
                "schema_version": "1.0",
                "companies": [
                    {"company": "Example", "products": [{"name": "Model", "source_url": "https://"}]},
                ],
            },
            {
                "schema_version": "1.0",
                "companies": [
                    {
                        "company": "Example",
                        "sector": None,
                        "products": [{"name": "Model", "source_url": "https://example.org/m"}],
                    },
                ],
            },
            {
                "schema_version": "1.0",
                "companies": [
                    {"company": "Example", "products": []},
                    {"company": " Example ", "products": []},
                ],
            },
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            for idx, bad in enumerate(bad_payloads):
                path = Path(temp_dir) / f"catalogue_{idx}.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.subTest(idx=idx), self.assertRaises(ValueError):
                    load_company_catalogue(path)

    def test_render_company_mindmap_script_runs_from_any_cwd(self) -> None:
        script = ROOT / "tools" / "render_company_mindmap.py"
        with tempfile.TemporaryDirectory() as other_dir:
            proc = subprocess.run(
                [sys.executable, str(script)],
                cwd=other_dir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("mindmap", proc.stdout)
            self.assertIn("OpenAI", proc.stdout)

            help_proc = subprocess.run(
                [sys.executable, str(script), "--help"],
                cwd=other_dir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
            self.assertIn("--catalogue", help_proc.stdout)

            missing = Path(other_dir) / "missing.json"
            err_proc = subprocess.run(
                [sys.executable, str(script), "--catalogue", str(missing)],
                cwd=other_dir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(err_proc.returncode, 2)
            self.assertIn("render-company-mindmap:", err_proc.stderr)


if __name__ == "__main__":
    unittest.main()
