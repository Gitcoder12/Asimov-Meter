"""Print a Mermaid mind map for the sourced AI/robotics company catalogue."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from visualizations import company_mindmap, load_company_catalogue

    parser = argparse.ArgumentParser(
        description="Render a Mermaid mind map from the sourced AI/robotics company catalogue.",
    )
    parser.add_argument(
        "--catalogue",
        type=Path,
        default=ROOT / "data" / "company_landscape.json",
        help="path to company catalogue JSON (default: data/company_landscape.json)",
    )
    args = parser.parse_args(argv)
    try:
        catalogue = load_company_catalogue(args.catalogue)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"render-company-mindmap: {exc}", file=sys.stderr)
        return 2
    print(company_mindmap(catalogue))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
