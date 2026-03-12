import shutil
from pathlib import Path

import pandas as pd
from fastapi import UploadFile


def save_uploaded_file(upload_file: UploadFile, destination: Path) -> None:
    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)


def count_strings_in_csv(file_path: Path) -> int:
    df = pd.read_csv(file_path)

    # Cách đơn giản nhất cho bản đầu:
    # đếm số dòng trong file CSV
    return len(df)