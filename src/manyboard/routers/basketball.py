"""Basketball game API router."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from manyboard.database import get_session
from manyboard.models.basketball import (
    BasketballGame,
    BasketballGameCreate,
    BasketballGameRead,
)

router = APIRouter(prefix="/api/basketball/games", tags=["basketball"])

SessionDep = Annotated[Session, Depends(get_session)]


# --- Request schemas ---


class ScoreUpdate(BaseModel):
    team: str
    delta: int


class TeamNamesUpdate(BaseModel):
    home_team: str | None = None
    away_team: str | None = None


class StatusUpdate(BaseModel):
    status: str


class ClockSet(BaseModel):
    """Set the clock to a specific value (stops it)."""

    seconds: Annotated[int, Field(ge=0)]


# --- Helpers ---


def _get_game(game_id: str, session: Session) -> BasketballGame:
    game = session.get(BasketballGame, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    return game


def _now() -> datetime:
    """Naive UTC timestamp — SQLite does not preserve timezone info."""
    return datetime.now(UTC).replace(tzinfo=None)


def _save(game: BasketballGame, session: Session) -> BasketballGame:
    game.updated_at = _now()
    session.add(game)
    session.commit()
    session.refresh(game)
    return game


def _computed_game_clock(game: BasketballGame) -> int:
    """Current remaining clock seconds, accounting for elapsed time if running."""
    if not game.game_clock_running or game.game_clock_started_at is None:
        return game.game_clock
    elapsed = (_now() - game.game_clock_started_at).total_seconds()
    return max(0, game.game_clock - int(elapsed))


def _to_read(game: BasketballGame) -> BasketballGameRead:
    data = game.model_dump()
    data["game_clock"] = _computed_game_clock(game)
    return BasketballGameRead.model_validate(data)


# --- Endpoints ---


@router.post("", status_code=201)
def create_game(data: BasketballGameCreate, session: SessionDep) -> BasketballGameRead:
    game = BasketballGame(
        home_team=data.home_team,
        away_team=data.away_team,
        game_clock_default=data.game_clock,
        game_clock=data.game_clock,
    )
    session.add(game)
    session.commit()
    session.refresh(game)
    return _to_read(game)


@router.get("")
def list_games(session: SessionDep) -> list[BasketballGameRead]:
    return [_to_read(g) for g in session.exec(select(BasketballGame)).all()]


@router.get("/{game_id}")
def get_game(game_id: str, session: SessionDep) -> BasketballGameRead:
    game = _get_game(game_id, session)
    read = _to_read(game)
    # Auto-stop the clock in DB if it expired while running
    if game.game_clock_running and read.game_clock == 0:
        game.game_clock = 0
        game.game_clock_running = False
        game.game_clock_started_at = None
        return _to_read(_save(game, session))
    return read


@router.delete("/{game_id}", status_code=204)
def delete_game(game_id: str, session: SessionDep) -> None:
    game = _get_game(game_id, session)
    session.delete(game)
    session.commit()


@router.patch("/{game_id}/teams")
def update_teams(
    game_id: str, update: TeamNamesUpdate, session: SessionDep
) -> BasketballGameRead:
    game = _get_game(game_id, session)
    if update.home_team is not None:
        game.home_team = update.home_team
    if update.away_team is not None:
        game.away_team = update.away_team
    return _to_read(_save(game, session))


@router.patch("/{game_id}/score")
def update_score(
    game_id: str, update: ScoreUpdate, session: SessionDep
) -> BasketballGameRead:
    game = _get_game(game_id, session)
    if update.team == "home":
        new_score = game.home_score + update.delta
        if new_score < 0:
            raise HTTPException(status_code=400, detail="Score cannot go below zero")
        game.home_score = new_score
    elif update.team == "away":
        new_score = game.away_score + update.delta
        if new_score < 0:
            raise HTTPException(status_code=400, detail="Score cannot go below zero")
        game.away_score = new_score
    else:
        raise HTTPException(status_code=422, detail="team must be 'home' or 'away'")
    return _to_read(_save(game, session))


@router.patch("/{game_id}/game-clock")
def set_game_clock(
    game_id: str, update: ClockSet, session: SessionDep
) -> BasketballGameRead:
    """Set the clock to a specific value and stop it."""
    game = _get_game(game_id, session)
    game.game_clock = update.seconds
    game.game_clock_running = False
    game.game_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/game-clock/reset")
def reset_game_clock(game_id: str, session: SessionDep) -> BasketballGameRead:
    """Reset the clock to its configured default and stop it."""
    game = _get_game(game_id, session)
    game.game_clock = game.game_clock_default
    game.game_clock_running = False
    game.game_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/game-clock/start")
def start_game_clock(game_id: str, session: SessionDep) -> BasketballGameRead:
    """Start the clock counting down from the current remaining seconds."""
    game = _get_game(game_id, session)
    if game.game_clock <= 0:
        raise HTTPException(status_code=400, detail="Clock is already at zero")
    if not game.game_clock_running:
        game.game_clock_running = True
        game.game_clock_started_at = _now()
    return _to_read(_save(game, session))


@router.patch("/{game_id}/game-clock/stop")
def stop_game_clock(game_id: str, session: SessionDep) -> BasketballGameRead:
    """Stop the clock and persist the current remaining seconds."""
    game = _get_game(game_id, session)
    if game.game_clock_running:
        game.game_clock = _computed_game_clock(game)
        game.game_clock_running = False
        game.game_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/game-clock/default")
def set_game_clock_default(
    game_id: str, update: ClockSet, session: SessionDep
) -> BasketballGameRead:
    """Change the reset duration. Also resets the current clock if it is stopped."""
    game = _get_game(game_id, session)
    if update.seconds < 1:
        raise HTTPException(status_code=422, detail="Default must be >= 1 second")
    game.game_clock_default = update.seconds
    if not game.game_clock_running:
        game.game_clock = update.seconds
        game.game_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/status")
def set_status(
    game_id: str, update: StatusUpdate, session: SessionDep
) -> BasketballGameRead:
    game = _get_game(game_id, session)
    game.status = update.status
    return _to_read(_save(game, session))
