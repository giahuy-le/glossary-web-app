from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.runs import router as runs_router

app = FastAPI(title="Glossary Web API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(runs_router, prefix="/api/runs", tags=["runs"])


@app.get("/")
def root():
    return {"message": "Backend is running"}