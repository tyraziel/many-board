"""Many Board — FastAPI application entry point."""

import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from manyboard.database import create_db_and_tables
from manyboard.routers import baseball, football, generic, pighorse

_repo_root = Path(__file__).parent.parent.parent


def _get_build_sha() -> str:
    """Short commit SHA of the running checkout, for display in the header.

    Computed once at startup, not per-request — this doesn't need to track a
    `git pull` made while the server is already running.
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short=8", "HEAD"],
            cwd=_repo_root,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except OSError:
        pass
    return "unknown"


BUILD_SHA = _get_build_sha()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    yield


app = FastAPI(title="Many Board", lifespan=lifespan)


@app.get("/api/version")
def get_version() -> dict[str, str]:
    return {"sha": BUILD_SHA}


app.include_router(football.router)
app.include_router(baseball.router)
app.include_router(generic.router)
app.include_router(pighorse.router)

_static_dir = Path(__file__).parent / "static"
app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="static")
