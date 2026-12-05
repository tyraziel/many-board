"""Generic Game API router."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from manyboard.database import get_session
from manyboard.models.generic import (
    ClockDirection,
    GenericGame,
    GenericGameCreate,
    GenericGameRead,
    PeriodsDisplay,
)

router = APIRouter(prefix="/api/generic/games", tags=["generic"])

SessionDep = Annotated[Session, Depends(get_session)]


# --- Request schemas ---


class ScoreUpdate(BaseModel):
    team: str
    delta: int


class TeamNamesUpdate(BaseModel):
    home_team: str | None = None
    away_team: str | None = None


class ClockConfig(BaseModel):
    enabled: bool | None = None
    direction: ClockDirection | None = None


class ShotClockConfig(BaseModel):
    enabled: bool | None = None
    direction: ClockDirection | None = None
    show_on_display: bool | None = None


class ClockSet(BaseModel):
    seconds: Annotated[int, Field(ge=0)]


class PeriodsConfig(BaseModel):
    enabled: bool | None = None
    display: PeriodsDisplay | None = None
    num_periods: Annotated[int, Field(ge=1, le=6)] | None = None


class PeriodSet(BaseModel):
    period: Annotated[int, Field(ge=1)]


class TimeoutsConfig(BaseModel):
    enabled: bool | None = None
    per_team: Annotated[int, Field(ge=1, le=4)] | None = None


class TeamUpdate(BaseModel):
    team: str


class CounterConfig(BaseModel):
    enabled: bool | None = None
    label: str | None = None


class CounterUpdate(BaseModel):
    team: str
    delta: int


class PossessionConfig(BaseModel):
    enabled: bool | None = None


class PossessionUpdate(BaseModel):
    team: str | None  # "home" | "away" | None clears it


class FlagConfig(BaseModel):
    enabled: bool | None = None
    label: str | None = None


class FlagUpdate(BaseModel):
    team: str
    active: bool


class StatusUpdate(BaseModel):
    status: str


# --- Helpers ---


def _get_game(game_id: str, session: Session) -> GenericGame:
    game = session.get(GenericGame, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    return game


def _now() -> datetime:
    """Naive UTC timestamp — SQLite does not preserve timezone info."""
    return datetime.now(UTC).replace(tzinfo=None)


def _save(game: GenericGame, session: Session) -> GenericGame:
    game.updated_at = _now()
    session.add(game)
    session.commit()
    session.refresh(game)
    return game


def _computed_value(
    stored: int, started_at: datetime | None, running: bool, direction: ClockDirection
) -> int:
    """Current value of a clock, accounting for elapsed time if running."""
    if not running or started_at is None:
        return stored
    elapsed = int((_now() - started_at).total_seconds())
    if direction == ClockDirection.UP:
        return stored + elapsed
    return max(0, stored - elapsed)


def _computed_clock(game: GenericGame) -> int:
    return _computed_value(
        game.clock, game.clock_started_at, game.clock_running, game.clock_direction
    )


def _computed_shot_clock(game: GenericGame) -> int:
    return _computed_value(
        game.shot_clock,
        game.shot_clock_started_at,
        game.shot_clock_running,
        game.shot_clock_direction,
    )


def _to_read(game: GenericGame) -> GenericGameRead:
    data = game.model_dump()
    data["clock"] = _computed_clock(game)
    data["shot_clock"] = _computed_shot_clock(game)
    return GenericGameRead.model_validate(data)


def _team_or_422(team: str) -> None:
    if team not in ("home", "away"):
        raise HTTPException(status_code=422, detail="team must be 'home' or 'away'")


# --- Endpoints ---


@router.post("", status_code=201)
def create_game(data: GenericGameCreate, session: SessionDep) -> GenericGameRead:
    game = GenericGame(home_team=data.home_team, away_team=data.away_team)
    session.add(game)
    session.commit()
    session.refresh(game)
    return _to_read(game)


@router.get("")
def list_games(session: SessionDep) -> list[GenericGameRead]:
    return [_to_read(g) for g in session.exec(select(GenericGame)).all()]


@router.get("/{game_id}")
def get_game(game_id: str, session: SessionDep) -> GenericGameRead:
    game = _get_game(game_id, session)
    read = _to_read(game)
    dirty = False
    # Auto-stop a down-counting clock in DB if it expired while running.
    # Up-counting clocks have no "expired" state — they run until stopped.
    if (
        game.clock_running
        and game.clock_direction == ClockDirection.DOWN
        and read.clock == 0
    ):
        game.clock = 0
        game.clock_running = False
        game.clock_started_at = None
        dirty = True
    if (
        game.shot_clock_running
        and game.shot_clock_direction == ClockDirection.DOWN
        and read.shot_clock == 0
    ):
        game.shot_clock = 0
        game.shot_clock_running = False
        game.shot_clock_started_at = None
        dirty = True
    if dirty:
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
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.home_team is not None:
        game.home_team = update.home_team
    if update.away_team is not None:
        game.away_team = update.away_team
    return _to_read(_save(game, session))


@router.patch("/{game_id}/score")
def update_score(
    game_id: str, update: ScoreUpdate, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    _team_or_422(update.team)
    if update.team == "home":
        new_score = game.home_score + update.delta
        if new_score < 0:
            raise HTTPException(status_code=400, detail="Score cannot go below zero")
        game.home_score = new_score
    else:
        new_score = game.away_score + update.delta
        if new_score < 0:
            raise HTTPException(status_code=400, detail="Score cannot go below zero")
        game.away_score = new_score
    return _to_read(_save(game, session))


@router.patch("/{game_id}/status")
def set_status(
    game_id: str, update: StatusUpdate, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    game.status = update.status
    return _to_read(_save(game, session))


# --- Main clock ---


@router.patch("/{game_id}/clock/config")
def configure_clock(
    game_id: str, update: ClockConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.clock_enabled = update.enabled
    if update.direction is not None:
        game.clock_direction = update.direction
    return _to_read(_save(game, session))


@router.patch("/{game_id}/clock")
def set_clock(game_id: str, update: ClockSet, session: SessionDep) -> GenericGameRead:
    """Set the clock to a specific value and stop it."""
    game = _get_game(game_id, session)
    game.clock = update.seconds
    game.clock_running = False
    game.clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/clock/reset")
def reset_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Reset the clock to its configured default and stop it."""
    game = _get_game(game_id, session)
    game.clock = game.clock_default
    game.clock_running = False
    game.clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/clock/start")
def start_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Start the clock from its current value."""
    game = _get_game(game_id, session)
    if game.clock_direction == ClockDirection.DOWN and game.clock <= 0:
        raise HTTPException(status_code=400, detail="Clock is already at zero")
    if not game.clock_running:
        game.clock_running = True
        game.clock_started_at = _now()
    return _to_read(_save(game, session))


@router.patch("/{game_id}/clock/stop")
def stop_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Stop the clock and persist its current value."""
    game = _get_game(game_id, session)
    if game.clock_running:
        game.clock = _computed_clock(game)
        game.clock_running = False
        game.clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/clock/default")
def set_clock_default(
    game_id: str, update: ClockSet, session: SessionDep
) -> GenericGameRead:
    """Change the reset value. Also resets the current clock if it is stopped."""
    game = _get_game(game_id, session)
    game.clock_default = update.seconds
    if not game.clock_running:
        game.clock = update.seconds
        game.clock_started_at = None
    return _to_read(_save(game, session))


# --- Shot clock — same shape as the main clock ---


@router.patch("/{game_id}/shot-clock/config")
def configure_shot_clock(
    game_id: str, update: ShotClockConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.shot_clock_enabled = update.enabled
    if update.direction is not None:
        game.shot_clock_direction = update.direction
    if update.show_on_display is not None:
        game.shot_clock_show_on_display = update.show_on_display
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock")
def set_shot_clock(
    game_id: str, update: ClockSet, session: SessionDep
) -> GenericGameRead:
    """Set the shot clock to any value (not just the quick-reset presets)
    and stop it."""
    game = _get_game(game_id, session)
    game.shot_clock = update.seconds
    game.shot_clock_running = False
    game.shot_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock/reset")
def reset_shot_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Reset the shot clock to its configured default and stop it."""
    game = _get_game(game_id, session)
    game.shot_clock = game.shot_clock_default
    game.shot_clock_running = False
    game.shot_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock/reset-start")
def reset_start_shot_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Reset the shot clock to its configured default and start it running in
    one step — e.g. after a rebound, instead of tapping Reset then Start."""
    game = _get_game(game_id, session)
    if (
        game.shot_clock_direction == ClockDirection.DOWN
        and game.shot_clock_default <= 0
    ):
        raise HTTPException(status_code=400, detail="Shot clock default is zero")
    game.shot_clock = game.shot_clock_default
    game.shot_clock_running = True
    game.shot_clock_started_at = _now()
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock/start")
def start_shot_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Start the shot clock from its current value."""
    game = _get_game(game_id, session)
    if game.shot_clock_direction == ClockDirection.DOWN and game.shot_clock <= 0:
        raise HTTPException(status_code=400, detail="Shot clock is already at zero")
    if not game.shot_clock_running:
        game.shot_clock_running = True
        game.shot_clock_started_at = _now()
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock/stop")
def stop_shot_clock(game_id: str, session: SessionDep) -> GenericGameRead:
    """Stop the shot clock and persist its current value."""
    game = _get_game(game_id, session)
    if game.shot_clock_running:
        game.shot_clock = _computed_shot_clock(game)
        game.shot_clock_running = False
        game.shot_clock_started_at = None
    return _to_read(_save(game, session))


@router.patch("/{game_id}/shot-clock/default")
def set_shot_clock_default(
    game_id: str, update: ClockSet, session: SessionDep
) -> GenericGameRead:
    """Change the reset value. Also resets the current shot clock if stopped."""
    game = _get_game(game_id, session)
    game.shot_clock_default = update.seconds
    if not game.shot_clock_running:
        game.shot_clock = update.seconds
        game.shot_clock_started_at = None
    return _to_read(_save(game, session))


# --- Periods ---


@router.patch("/{game_id}/periods/config")
def configure_periods(
    game_id: str, update: PeriodsConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.periods_enabled = update.enabled
    if update.display is not None:
        game.periods_display = update.display
    if update.num_periods is not None:
        game.num_periods = update.num_periods
        game.current_period = min(game.current_period, game.num_periods)
    return _to_read(_save(game, session))


@router.patch("/{game_id}/period")
def set_period(game_id: str, update: PeriodSet, session: SessionDep) -> GenericGameRead:
    """Jump directly to any period — the operator clicks whichever one it is,
    there's no auto-advance."""
    game = _get_game(game_id, session)
    if update.period > game.num_periods:
        raise HTTPException(
            status_code=422, detail=f"period must be between 1 and {game.num_periods}"
        )
    game.current_period = update.period
    return _to_read(_save(game, session))


# --- Timeouts ---


@router.patch("/{game_id}/timeouts/config")
def configure_timeouts(
    game_id: str, update: TimeoutsConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.timeouts_enabled = update.enabled
    if update.per_team is not None:
        game.timeouts_per_team = update.per_team
        game.home_timeouts = update.per_team
        game.away_timeouts = update.per_team
    return _to_read(_save(game, session))


@router.patch("/{game_id}/timeout")
def use_timeout(
    game_id: str, update: TeamUpdate, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    _team_or_422(update.team)
    if update.team == "home":
        if game.home_timeouts <= 0:
            raise HTTPException(status_code=400, detail="No timeouts remaining")
        game.home_timeouts -= 1
    else:
        if game.away_timeouts <= 0:
            raise HTTPException(status_code=400, detail="No timeouts remaining")
        game.away_timeouts -= 1
    return _to_read(_save(game, session))


@router.patch("/{game_id}/timeout/restore")
def restore_timeout(
    game_id: str, update: TeamUpdate, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    _team_or_422(update.team)
    if update.team == "home":
        game.home_timeouts = min(game.timeouts_per_team, game.home_timeouts + 1)
    else:
        game.away_timeouts = min(game.timeouts_per_team, game.away_timeouts + 1)
    return _to_read(_save(game, session))


# --- Counter ---


@router.patch("/{game_id}/counter/config")
def configure_counter(
    game_id: str, update: CounterConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.counter_enabled = update.enabled
    if update.label is not None:
        game.counter_label = update.label
    return _to_read(_save(game, session))


@router.patch("/{game_id}/counter")
def update_counter(
    game_id: str, update: CounterUpdate, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    _team_or_422(update.team)
    if update.team == "home":
        new_val = game.home_counter + update.delta
        if new_val < 0:
            raise HTTPException(status_code=400, detail="Counter cannot go below zero")
        game.home_counter = new_val
    else:
        new_val = game.away_counter + update.delta
        if new_val < 0:
            raise HTTPException(status_code=400, detail="Counter cannot go below zero")
        game.away_counter = new_val
    return _to_read(_save(game, session))


# --- Possession ---


@router.patch("/{game_id}/possession/config")
def configure_possession(
    game_id: str, update: PossessionConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.possession_enabled = update.enabled
    return _to_read(_save(game, session))


@router.patch("/{game_id}/possession")
def set_possession(
    game_id: str, update: PossessionUpdate, session: SessionDep
) -> GenericGameRead:
    if update.team is not None:
        _team_or_422(update.team)
    game = _get_game(game_id, session)
    game.possession = update.team
    return _to_read(_save(game, session))


# --- Flag ---


@router.patch("/{game_id}/flag/config")
def configure_flag(
    game_id: str, update: FlagConfig, session: SessionDep
) -> GenericGameRead:
    game = _get_game(game_id, session)
    if update.enabled is not None:
        game.flag_enabled = update.enabled
    if update.label is not None:
        game.flag_label = update.label
    return _to_read(_save(game, session))


@router.patch("/{game_id}/flag")
def set_flag(game_id: str, update: FlagUpdate, session: SessionDep) -> GenericGameRead:
    game = _get_game(game_id, session)
    _team_or_422(update.team)
    if update.team == "home":
        game.home_flag = update.active
    else:
        game.away_flag = update.active
    return _to_read(_save(game, session))
