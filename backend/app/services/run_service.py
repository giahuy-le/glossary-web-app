from datetime import datetime
from pathlib import Path

from app.config import LOGS_DIR, OUTPUTS_DIR, STATUS_DIR, UPLOADS_DIR
from app.schemas import RunStatusResponse, UploadResponse
from app.services.file_service import count_strings_in_csv, save_uploaded_file
from app.services.glossary_runner import (
    count_output_rows,
    estimate_finish_time,
    read_status_file,
    start_glossary_process,
)
from app.utils.time_utils import calculate_duration_seconds, generate_run_id, now_iso

RUN_STORE: dict[str, dict] = {}


def handle_upload(file) -> UploadResponse:
    run_id = generate_run_id()
    saved_filename = f"{run_id}_{file.filename}"
    saved_path: Path = UPLOADS_DIR / saved_filename

    save_uploaded_file(file, saved_path)
    input_count = count_strings_in_csv(saved_path)

    RUN_STORE[run_id] = {
        "run_id": run_id,
        "filename": file.filename,
        "saved_path": saved_path,
        "status": "uploaded",
        "progress": 0,
        "input_count": input_count,
        "output_count": None,
        "started_at": None,
        "estimated_finish_at": None,
        "finished_at": None,
        "duration_seconds": None,
        "output_file": None,
        "output_path": None,
        "status_path": None,
        "log_path": None,
        "error_message": None,
    }

    return UploadResponse(
        run_id=run_id,
        filename=file.filename,
        input_count=input_count,
        status="uploaded",
    )


def start_run(run_id: str) -> RunStatusResponse:
    run_data = RUN_STORE.get(run_id)

    if not run_data:
        raise ValueError("Run not found.")

    if run_data["status"] == "running":
        sync_run_from_status_file(run_data)
        return RunStatusResponse(**to_public_run(run_data))

    if run_data["status"] == "completed":
        return RunStatusResponse(**to_public_run(run_data))

    if run_data["status"] == "failed":
        raise ValueError("This run failed before. Please upload again and create a new run.")

    timestamp = datetime.now().strftime("%d%m%Y%H%M%S")
    output_name = f"glossary_output_{timestamp}.csv"
    output_path = OUTPUTS_DIR / output_name
    status_path = STATUS_DIR / f"{run_id}.json"
    log_path = LOGS_DIR / f"{run_id}.log"

    run_data["status"] = "running"
    run_data["progress"] = 0
    run_data["started_at"] = now_iso()
    run_data["estimated_finish_at"] = None
    run_data["finished_at"] = None
    run_data["duration_seconds"] = None
    run_data["output_count"] = None
    run_data["output_file"] = output_name
    run_data["output_path"] = output_path
    run_data["status_path"] = status_path
    run_data["log_path"] = log_path
    run_data["error_message"] = None

    start_glossary_process(run_data, on_glossary_finish)

    return RunStatusResponse(**to_public_run(run_data))


def get_run_status(run_id: str) -> RunStatusResponse:
    run_data = RUN_STORE.get(run_id)

    if not run_data:
        raise ValueError("Run not found.")

    sync_run_from_status_file(run_data)

    return RunStatusResponse(**to_public_run(run_data))


def get_download_path(run_id: str) -> Path:
    run_data = RUN_STORE.get(run_id)

    if not run_data:
        raise ValueError("Run not found.")

    output_path = run_data.get("output_path")

    if not output_path or not Path(output_path).exists():
        raise ValueError("Output file not found.")

    return Path(output_path)


def sync_run_from_status_file(run_data: dict) -> None:
    status_path = run_data.get("status_path")

    if not status_path:
        return

    status_json = read_status_file(Path(status_path))
    if not status_json:
        return

    run_data["status"] = status_json.get("status", run_data["status"])
    run_data["progress"] = status_json.get("progress", run_data["progress"])
    run_data["started_at"] = status_json.get("started_at", run_data["started_at"])
    run_data["finished_at"] = status_json.get("finished_at", run_data["finished_at"])
    run_data["output_count"] = status_json.get("output_count", run_data["output_count"])
    run_data["error_message"] = status_json.get("error_message", run_data["error_message"])

    if status_json.get("output_file"):
        run_data["output_file"] = status_json["output_file"]

    run_data["estimated_finish_at"] = estimate_finish_time(
        run_data["started_at"],
        run_data["progress"],
    )

    run_data["duration_seconds"] = calculate_duration_seconds(
        run_data["started_at"],
        run_data["finished_at"],
    )

    if run_data["status"] == "completed" and run_data["output_count"] is None and run_data.get("output_path"):
        run_data["output_count"] = count_output_rows(Path(run_data["output_path"]))


def on_glossary_finish(run_id: str, return_code: int, stdout: str, stderr: str) -> None:
    run_data = RUN_STORE.get(run_id)
    if not run_data:
        return

    sync_run_from_status_file(run_data)

    if return_code == 0:
        if run_data.get("output_path"):
            run_data["output_count"] = count_output_rows(Path(run_data["output_path"]))
        run_data["status"] = "completed"
        run_data["progress"] = 100
        if not run_data["finished_at"]:
            run_data["finished_at"] = now_iso()
    else:
        run_data["status"] = "failed"
        run_data["progress"] = 0
        run_data["finished_at"] = now_iso()
        run_data["error_message"] = stderr.strip() or stdout.strip() or "Glossary process failed."

    run_data["duration_seconds"] = calculate_duration_seconds(
        run_data["started_at"],
        run_data["finished_at"],
    )


def to_public_run(run_data: dict) -> dict:
    return {
        "run_id": run_data["run_id"],
        "filename": run_data["filename"],
        "status": run_data["status"],
        "progress": run_data["progress"],
        "input_count": run_data["input_count"],
        "output_count": run_data["output_count"],
        "started_at": run_data["started_at"],
        "estimated_finish_at": run_data["estimated_finish_at"],
        "finished_at": run_data["finished_at"],
        "duration_seconds": run_data["duration_seconds"],
        "output_file": run_data["output_file"],
        "error_message": run_data["error_message"],
    }