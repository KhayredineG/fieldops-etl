"""Orchestrate extract → load → transform → quality → report."""

from __future__ import annotations

import argparse
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .db import init_schema, make_engine
from .extract import extract_all
from .load import load_raw
from .quality import QualityCheckError, run_quality_checks
from .transform import apply_models


def run_pipeline(
    settings: Settings | None = None,
    source: str = "api",
    start: date | None = None,
    end: date | None = None,
    output: Path | None = None,
) -> dict[str, Any]:
    settings = settings or Settings()
    started = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat()
    start_date, end_date = settings.date_window(start, end)
    report_path = Path(output or settings.report_path)

    engine = make_engine(settings.database_url)
    init_schema(engine)

    extraction = extract_all(settings, start_date, end_date, source=source)
    load_stats = load_raw(extraction["records"], engine)
    model_stats = apply_models(engine)
    checks = run_quality_checks(engine)

    report = {
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_s": round(time.perf_counter() - started, 3),
        "source": source,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "sites": extraction["site_ids"],
        "windows": extraction["windows"],
        "rows_extracted": len(extraction["records"]),
        "rows_rejected": extraction["rejected"],
        "rows_inserted": load_stats["inserted"],
        "rows_updated": load_stats["updated"],
        "stg_hourly_rows": model_stats["stg_hourly_rows"],
        "mart_daily_rows": model_stats["mart_daily_rows"],
        "quality_checks": checks,
        "quality_passed": all(c["passed"] for c in checks),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["api", "synthetic"], default="api")
    parser.add_argument("--start-date", type=date.fromisoformat)
    parser.add_argument("--end-date", type=date.fromisoformat)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        report = run_pipeline(source=args.source, start=args.start_date, end=args.end_date, output=args.output)
    except QualityCheckError as exc:
        print(f"QUALITY FAILURE: {exc}")
        raise SystemExit(1) from exc
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
