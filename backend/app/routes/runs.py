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