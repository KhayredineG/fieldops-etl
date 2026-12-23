"""Scheduled batch runner using APScheduler."""

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from .config import Settings
from .run import run_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("fieldops.scheduler")


def job() -> None:
    try:
        report = run_pipeline()
        log.info(
            "Batch complete: extracted=%s inserted=%s updated=%s quality=%s duration=%ss",
            report["rows_extracted"],
            report["rows_inserted"],
            report["rows_updated"],
            report["quality_passed"],
            report["duration_s"],
        )
    except Exception as exc:
        log.error("Batch failed: %s", exc)


def main() -> None:
    settings = Settings()
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(job, "interval", seconds=settings.schedule_seconds, id="fieldops_batch", max_instances=1)
    log.info("Scheduler started (every %ss); running initial batch...", settings.schedule_seconds)
    job()
    scheduler.start()


if __name__ == "__main__":
    main()
