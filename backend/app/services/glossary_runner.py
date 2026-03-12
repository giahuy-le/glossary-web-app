import json
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from app.config import BASE_DIR


def start_glossary_process(run_data: dict, on_finish):
    thread = threading.Thread(
        target=_run_glossary_process,
        args=(run_data, on_finish),
        daemon=True,
    )
    thread.start()


def _run_glossary_process(run_data: dict, on_finish):
    glossary_path = BASE_DIR / "glossary.py"

    cmd = [
        sys.executable,
        str(glossary_path),
        str(run_data["saved_path"]),
        "--output",
        str(run_data["output_path"]),
        "--status-file",
        str(run_data["status_path"]),
    ]

    result = subprocess.run(
        cmd,
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
    )

    log_text = []
    log_text.append("=== STDOUT ===")
    log_text.append(result.stdout or "")
    log_text.append("")
    log_text.append("=== STDERR ===")
    log_text.append(result.stderr or "")

    Path(run_data["log_path"]).write_text(
        "\n".join(log_text),
        encoding="utf-8",
    )

    on_finish(run_data["run_id"], result.returncode, result.stdout, result.stderr)


def read_status_file(status_path: Path) -> dict | None:
    if not status_path.exists():
        return None

    try:
        return json.loads(status_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def estimate_finish_time(started_at: str | None, progress: int) -> str | None:
    if not started_at or progress <= 0 or progress >= 100:
        return None

    try:
        started_dt = datetime.fromisoformat(started_at)
        now_dt = datetime.now()
        elapsed = (now_dt - started_dt).total_seconds()

        if elapsed <= 0:
            return None

        total_estimated = elapsed * (100 / progress)
        finish_dt = started_dt + timedelta(seconds=total_estimated)
        return finish_dt.isoformat(timespec="seconds")
    except Exception:
        return None


def count_output_rows(output_path: Path) -> int | None:
    if not output_path.exists():
        return None

    try:
        df = pd.read_csv(output_path)
        return len(df)
    except Exception:
        return None