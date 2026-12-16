"""Evidence-preserving visual helpers for Asimov-Meter."""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

MAX_CATALOGUE_BYTES = 5 * 1024 * 1024
MAX_COMPANIES = 500
MAX_PRODUCTS_PER_COMPANY = 200
MAX_LABEL_LENGTH = 160


def _safe_text(value: Any, label: str, limit: int = MAX_LABEL_LENGTH) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    cleaned = value.strip()
    if len(cleaned) > limit:
        raise ValueError(f"{label} exceeds the {limit}-character limit")
    if any(ord(character) < 0x20 or 0x7F <= ord(character) <= 0x9F for character in cleaned):
        raise ValueError(f"{label} contains control characters")
    return cleaned


def _safe_http_url(value: Any, label: str) -> str:
    candidate = _safe_text(value, label, 2_048)
    if any(ord(character) <= 0x20 or ord(character) == 0x7F for character in candidate):
        raise ValueError(f"{label} contains whitespace or control characters")
    try:
        parsed = urlsplit(candidate)
        hostname = parsed.hostname
        parsed.port
    except ValueError as exc:
        raise ValueError(f"{label} is malformed") from exc

    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or any(character.isspace() for character in hostname)
    ):
        raise ValueError(f"{label} must be an absolute HTTP(S) URL without credentials")
    return candidate


def load_company_catalogue(path: Path) -> dict[str, Any]:
    """Load a bounded product catalogue and verify required source links."""
    path = Path(path)
    if path.is_symlink():
        raise ValueError("company catalogue must not be a symbolic link")
    if not path.is_file():
        raise ValueError(f"company catalogue does not exist: {path}")
    if path.stat().st_size > MAX_CATALOGUE_BYTES:
        raise ValueError("company catalogue exceeds the 5 MB size limit")

    catalogue = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(catalogue, dict) or catalogue.get("schema_version") != "1.0":
        raise ValueError("unsupported company catalogue schema_version")

    companies = catalogue.get("companies")
    if not isinstance(companies, list) or not companies:
        raise ValueError("catalogue companies must be a non-empty array")
    if len(companies) > MAX_COMPANIES:
        raise ValueError(f"catalogue exceeds the {MAX_COMPANIES}-company limit")

    names: set[str] = set()
    for index, company in enumerate(companies):
        if not isinstance(company, dict):
            raise ValueError(f"company {index} must be an object")

        name = _safe_text(company.get("company"), f"company {index} name")
        _safe_text(company.get("sector"), f"{name} sector")
        if name in names:
            raise ValueError(f"duplicate company name: {name}")
        names.add(name)

        products = company.get("products")
        if not isinstance(products, list):
            raise ValueError(f"{name}: products must be an array")
        if len(products) > MAX_PRODUCTS_PER_COMPANY:
            raise ValueError(f"{name}: product count exceeds {MAX_PRODUCTS_PER_COMPANY}")

        for product_index, product in enumerate(products):
            if not isinstance(product, dict):
                raise ValueError(f"{name}: product {product_index} must be an object")
            _safe_text(product.get("name"), f"{name} product {product_index} name")
            _safe_http_url(product.get("source_url"), f"{name} product {product_index} source_url")

    return catalogue


def _mermaid_safe(label: Any) -> str:
    """Collapse controls and Mermaid syntax delimiters before emitting a label."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("Mermaid label must be a non-empty string")
    if len(label) > MAX_LABEL_LENGTH:
        raise ValueError(f"Mermaid label exceeds the {MAX_LABEL_LENGTH}-character limit")
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\[\]{}()#|]", " ", label)
    text = text.replace('"', "'")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        raise ValueError("Mermaid label is empty after sanitization")
    return text


def company_mindmap(catalogue: dict[str, Any]) -> str:
    """Render a Mermaid mind map from sourced company/product catalogue data."""
    if not isinstance(catalogue, dict) or not isinstance(catalogue.get("companies"), list):
        raise ValueError("catalogue must contain a companies array")

    lines = ["mindmap", "  root((AI + Robotics Landscape))"]
    for company in catalogue["companies"]:
        if not isinstance(company, dict):
            raise ValueError("every company entry must be an object")
        name = _mermaid_safe(company.get("company"))
        sector = _mermaid_safe(company.get("sector", "Unclassified"))
        products = company.get("products")
        if not isinstance(products, list):
            raise ValueError(f"{name}: products must be an array")

        lines.append(f"    {name}")
        lines.append(f"      {sector}")
        for product in products:
            if not isinstance(product, dict):
                raise ValueError(f"{name}: each product must be an object")
            lines.append(f"        {_mermaid_safe(product.get('name'))}")
    return "\n".join(lines)


def compatible_trend_chart(observations: list[dict[str, Any]]) -> str:
    """Render a Mermaid xychart only for one comparable finite numeric series.

    Compatibility requires identical system, sector, indicator, unit, population
    and method. Measurements are never normalized or combined across unlike series.
    """
    if not isinstance(observations, list) or not observations:
        raise ValueError("at least one observation is required")
    if any(not isinstance(item, dict) for item in observations):
        raise ValueError("every chart observation must be an object")

    keys = ("system", "sector", "indicator", "unit", "population", "method")
    baseline = tuple(observations[0].get(key) for key in keys)
    if any(not isinstance(value, str) or not value.strip() for value in baseline):
        raise ValueError("observations are missing comparability metadata")

    rows: list[tuple[date, dict[str, Any]]] = []
    for observation in observations:
        if tuple(observation.get(key) for key in keys) != baseline:
            raise ValueError("cannot chart observations with different comparability fields")

        raw_date = observation.get("period_start")
        if (
            not isinstance(raw_date, str)
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date)
        ):
            raise ValueError("chart period_start values must be ISO dates (YYYY-MM-DD)")
        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise ValueError("chart period_start contains an invalid calendar date") from exc

        value = observation.get("value")
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("chart values must be finite numbers")
        rows.append((parsed_date, observation))

    rows.sort(key=lambda item: item[0])
    labels = [parsed.isoformat() for parsed, _ in rows]
    values = [float(item["value"]) for _, item in rows]
    x_labels = ", ".join(json.dumps(label) for label in labels)
    y_values = ", ".join(f"{value:g}" for value in values)
    title = _mermaid_safe(f"{baseline[0]} - {baseline[2]} ({baseline[3]})")
    unit = _mermaid_safe(baseline[3])
    return (
        "xychart-beta\n"
        f'  title "{title}"\n'
        f"  x-axis [{x_labels}]\n"
        f'  y-axis "{unit}"\n'
        f"  line [{y_values}]"
    )
