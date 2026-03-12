from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RUNS_DIR = BASE_DIR / "runs"
UPLOADS_DIR = RUNS_DIR / "uploads"
OUTPUTS_DIR = RUNS_DIR / "outputs"
STATUS_DIR = RUNS_DIR / "status"
LOGS_DIR = RUNS_DIR / "logs"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
STATUS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)