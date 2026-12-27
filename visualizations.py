"""Evidence-preserving visual helpers for Asimov-Meter."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, is_dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_valid_http_url(url: Any) -> bool:
    if not isinstance(url, str) or not url.strip() or any(ch.isspace() for ch in url):
        return False
    parsed = urlparse(url)
    try:
        port = parsed.port
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and (port is None or 1 <= port <= 65535)


def _validate_iso_date(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD)")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD)") from exc
    return value


def _to_observation_mapping(item: Any) -> Mapping[str, Any]:
    if isinstance(item, Mapping):
        return item
    if is_dataclass(item) and not isinstance(item, type):
        return asdict(item)
    raise ValueError("each observation must be a mapping or Observation")


def load_company_catalogue(path: Path) -> dict[str, Any]:
    """Load a versioned product catalogue and verify required source links."""
    catalogue = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(catalogue, dict):
        raise ValueError("company catalogue root must be a JSON object")
    if catalogue.get("schema_version") != "1.0":
        raise ValueError("unsupported company catalogue schema_version")
    companies = catalogue.get("companies")
    if not isinstance(companies, list) or not companies:
        raise ValueError("catalogue companies must be a non-empty array")
    names: set[str] = set()
    for company in companies:
        if not isinstance(company, dict):
            raise ValueError("each company entry must be a JSON object")
        name = company.get("company")
        products = company.get("products")
        if not isinstance(name, str) or not name.strip() or name.strip() in names:
            raise ValueError("company names must be non-empty and unique")
        names.add(name.strip())
        if "sector" in company and (not isinstance(company["sector"], str) or not company["sector"].strip()):
            raise ValueError(f"{name}: sector must be a non-empty string when provided")
        if not isinstance(products, list):
            raise ValueError(f"{name}: products must be an array")
        for product in products:
            if (
                not isinstance(product, dict)
                or not isinstance(product.get("name"), str)
                or not product["name"].strip()
                or not _is_valid_http_url(product.get("source_url"))
            ):
                raise ValueError(f"{name}: each product needs a name and HTTP(S) source_url")
    return catalogue


def _mermaid_safe(label: str) -> str:
    collapsed = re.sub(r"\s+", " ", label)
    cleaned = re.sub(r"[\[\]{}()#\\]", "", collapsed).replace('"', "'").replace("`", "'").strip()
    return cleaned or "Unknown"


def company_mindmap(catalogue: dict[str, Any]) -> str:
    """Render a Mermaid mind map from sourced company/product catalogue data."""
    lines = ["mindmap", "  root((AI + Robotics Landscape))"]
    for company in catalogue["companies"]:
        sector = company.get("sector")
        sector_label = sector if isinstance(sector, str) and sector.strip() else "Unclassified"
        lines.append(f"    {_mermaid_safe(company['company'])}")
        lines.append(f"      {_mermaid_safe(sector_label)}")
        for product in company["products"]:
            lines.append(f"        {_mermaid_safe(product['name'])}")
    return "\n".join(lines)


def compatible_trend_chart(observations: Sequence[Any]) -> str:
    """Render a Mermaid xychart only for one comparable series.

    Compatibility requires identical system, sector, indicator, unit, population
    and method. The function never normalizes or combines unlike measurements.
    """
    if not observations:
        raise ValueError("at least one observation is required")
    records = [_to_observation_mapping(item) for item in observations]
    keys = ("system", "sector", "indicator", "unit", "population", "method")
    raw_baseline = [records[0].get(key) for key in keys]
    if any(not isinstance(value, str) or not value.strip() for value in raw_baseline):
        raise ValueError("observations are missing comparability metadata")
    baseline: tuple[str, ...] = tuple(str(value) for value in raw_baseline)
    for observation in records[1:]:
        current = tuple(observation.get(key) for key in keys)
        if current != baseline:
            raise ValueError("cannot chart observations with different comparability fields")
    validated_rows: list[tuple[str, str, str, float]] = []
    for item in records:
        period_start = _validate_iso_date(item.get("period_start"), "period_start")
        period_end = str(item.get("period_end", ""))
        record_id = str(item.get("id", ""))
        value = item.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("chart values must be finite numbers")
        numeric = 0.0 if value == 0 else float(value)
        validated_rows.append((period_start, period_end, record_id, numeric))
    validated_rows.sort(key=lambda row: (row[0], row[1], row[2]))
    labels = [row[0] for row in validated_rows]
    values = [row[3] for row in validated_rows]
    x_labels = ", ".join(json.dumps(label) for label in labels)
    y_values = ", ".join(f"{value:g}" for value in values)
    title = _mermaid_safe(f"{baseline[0]} - {baseline[2]} ({baseline[3]})")
    return (
        "xychart-beta\n"
        f'  title "{title}"\n'
        f"  x-axis [{x_labels}]\n"
        f'  y-axis "{_mermaid_safe(baseline[3])}"\n'
        f"  line [{y_values}]"
    )
