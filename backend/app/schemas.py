from typing import Optional

from pydantic import BaseModel


class UploadResponse(BaseModel):
    run_id: str
    filename: str
    input_count: int
    status: str


class RunStatusResponse(BaseModel):
    run_id: str
    filename: str
    status: str
    progress: int
    input_count: int
    output_count: Optional[int] = None
    started_at: Optional[str] = None
    estimated_finish_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_seconds: Optional[int] = None
    output_file: Optional[str] = None
    error_message: Optional[str] = None