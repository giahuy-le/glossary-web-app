from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.schemas import RunStatusResponse, UploadResponse
from app.services.run_service import (
    get_download_path,
    get_run_status,
    handle_upload,
    start_run,
)

router = APIRouter()


@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.post("/upload", response_model=UploadResponse)
def upload_csv(file: UploadFile = File(...)):
    return handle_upload(file)


@router.post("/{run_id}/start", response_model=RunStatusResponse)
def start_run_api(run_id: str):
    try:
        return start_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{run_id}/status", response_model=RunStatusResponse)
def get_status_api(run_id: str):
    try:
        return get_run_status(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{run_id}/download")
def download_output(run_id: str):
    try:
        output_path = get_download_path(run_id)
        return FileResponse(
            path=output_path,
            filename=output_path.name,
            media_type="text/csv",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@router.get("/{run_id}/debug-log")
def debug_log(run_id: str):
    from app.services.run_service import RUN_STORE
    from pathlib import Path

    run_data = RUN_STORE.get(run_id)
    if not run_data:
        raise HTTPException(status_code=404, detail="Run not found.")

    log_path = run_data.get("log_path")
    if not log_path or not Path(log_path).exists():
        raise HTTPException(status_code=404, detail="Log not found.")

    return {"log": Path(log_path).read_text(encoding="utf-8")}

@router.get("/test-ai")
def test_ai():
    from app.services.run_service import RUN_STORE
    import requests
    import os

    base_url = os.getenv("BASE_URL")
    api_key = os.getenv("API_KEY")

    url = f"{base_url}/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": os.getenv("MODEL", "gpt-5.1"),
        "messages": [
            {"role": "user", "content": "Say hello in JSON format."}
        ],
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=30)
        return {
            "status_code": r.status_code,
            "response": r.text[:500]
        }
    except Exception as e:
        return {"error": str(e)}
