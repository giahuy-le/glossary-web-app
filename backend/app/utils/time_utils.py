from datetime import datetime


def generate_run_id() -> str:
    return f"run_{datetime.now().strftime('%Y%m%d%H%M%S')}"


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def calculate_duration_seconds(started_at: str | None, finished_at: str | None) -> int | None:
    if not started_at or not finished_at:
        return None

    try:
        started_dt = datetime.fromisoformat(started_at)
        finished_dt = datetime.fromisoformat(finished_at)
        return max(0, int((finished_dt - started_dt).total_seconds()))
    except Exception:
        return None