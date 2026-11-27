"""Background cleanup worker for expired generated stego images."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask

logger = logging.getLogger(__name__)

_worker_lock = threading.Lock()
_worker_started = False


def cleanup_expired_files(
    output_dir: Path,
    ttl_hours: int,
    immune_files: frozenset[str],
) -> int:
    """Remove generated files older than ttl_hours, skipping protected files."""
    if not output_dir.exists():
        return 0

    cutoff = datetime.now() - timedelta(hours=ttl_hours)
    removed = 0

    for entry in output_dir.iterdir():
        if not entry.is_file():
            continue
        if entry.name.startswith(".") or entry.name in immune_files:
            continue
        try:
            mtime = datetime.fromtimestamp(entry.stat().st_mtime)
            if mtime < cutoff:
                entry.unlink(missing_ok=True)
                removed += 1
        except OSError as exc:
            logger.warning("Failed to remove expired file %s: %s", entry.name, exc)

    return removed


def start_cleanup_worker(app: Flask) -> None:
    """Start a single background daemon thread that periodically prunes outputs."""
    global _worker_started

    if app.config.get("TESTING"):
        return

    with _worker_lock:
        if _worker_started:
            return
        _worker_started = True

    output_dir = Path(app.config["OUTPUT_FOLDER"])
    ttl_hours = int(app.config["FILE_TTL_HOURS"])
    interval = int(app.config["CLEANUP_INTERVAL_SECONDS"])
    immune = frozenset(app.config["IMMUNE_FILES"])

    def _loop() -> None:
        while True:
            try:
                cleanup_expired_files(output_dir, ttl_hours, immune)
            except Exception as exc:  # pragma: no cover - defensive daemon guard
                logger.exception("Unexpected error during file cleanup: %s", exc)
            time.sleep(interval)

    thread = threading.Thread(target=_loop, name="lsb-cleanup", daemon=True)
    thread.start()
