"""Command-line interface.

readmit run              download (if changed), validate, load, model and report
readmit run --refresh    force a fresh download
readmit run --offline    reuse files already in data/raw
"""

from __future__ import annotations

import argparse
import logging
import sys

from readmissions import pipeline
from readmissions.quality import DataQualityError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="readmit", description="CMS readmissions pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Run the full pipeline")
    run.add_argument("--refresh", action="store_true", help="Re-download even if unchanged")
    run.add_argument("--offline", action="store_true", help="Skip download; use data/raw")
    run.add_argument("--no-strict", action="store_true", help="Load even if error checks fail")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        result = pipeline.run(
            download=not args.offline, refresh=args.refresh, strict=not args.no_strict
        )
    except DataQualityError as exc:
        print(exc, file=sys.stderr)
        return 1

    print("\nTables built:")
    for name, rows in result.tables.items():
        print(f"  {name:<24}{rows:>8,}")
    print(f"\nFindings written to {result.findings_path}")
    print("Launch the dashboard with:  streamlit run app/dashboard.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
