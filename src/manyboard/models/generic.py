"""Generic Game state models — a 1v1 scoreboard for whatever game comes up.

Score and team names are the only things always on. Everything else (main
clock, shot clock, periods, timeouts, a per-team counter, a possession
indicator, a per-team flag) is a toggle the operator can flip on or off at
any point during the game — not a one-time choice made at creation, the way
PIG/HORSE's `word` is. Each toggle has its own `*_enabled` field, and the
frontend shows/hides that feature's controls and display accordingly.
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    """Naive UTC timestamp for SQLite compatibility."""
    return datetime.now(UTC).replace(tzinfo=None)


class ClockDirection(StrEnum):
    DOWN = "down"
    UP = "up"


class PeriodsDisplay(StrEnum):
    TEXT = "text"
    DOTS = "dots"


class GenericGame(SQLModel, table=True):
    __tablename__ = "generic_games"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    home_team: str = Field(default="Home")
    away_team: str = Field(default="Away")
    home_score: int = Field(default=0, ge=0)
    away_score: int = Field(default=0, ge=0)

    # Main clock
    clock_enabled: bool = Field(default=False)
    clock_direction: ClockDirection = Field(default=ClockDirection.DOWN)
    clock_default: int = Field(default=600, ge=0)
    clock: int = Field(default=600, ge=0)
    clock_running: bool = Field(default=False)
    clock_started_at: datetime | None = Field(default=None)

    # Shot clock — same shape as the main clock, just a second instance.
    # show_on_display is separate from enabled: enabled means it's tracked
    # and usable at all (Control + its own fullscreen tab); show_on_display
    # controls whether it also appears embedded in the main Display view.
    shot_clock_enabled: bool = Field(default=False)
    shot_clock_show_on_display: bool = Field(default=True)
    shot_clock_direction: ClockDirection = Field(default=ClockDirection.DOWN)
    shot_clock_default: int = Field(default=30, ge=0)
    shot_clock: int = Field(default=30, ge=0)
    shot_clock_running: bool = Field(default=False)
    shot_clock_started_at: datetime | None = Field(default=None)

    # Periods — operator jumps to whichever period directly, no auto-advance
    periods_enabled: bool = Field(default=False)
    periods_display: PeriodsDisplay = Field(default=PeriodsDisplay.TEXT)
    num_periods: int = Field(default=4, ge=1, le=6)
    current_period: int = Field(default=1, ge=1)

    # Timeouts
    timeouts_enabled: bool = Field(default=False)
    timeouts_per_team: int = Field(default=2, ge=1, le=4)
    home_timeouts: int = Field(default=2, ge=0)
    away_timeouts: int = Field(default=2, ge=0)

    # Counter — one per team, operator-labeled (e.g. "Fouls")
    counter_enabled: bool = Field(default=False)
    counter_label: str = Field(default="Fouls")
    home_counter: int = Field(default=0, ge=0)
    away_counter: int = Field(default=0, ge=0)

    # Possession — points at whichever team has it, or neither
    possession_enabled: bool = Field(default=False)
    possession: str | None = Field(default=None)  # "home" | "away" | None

    # Flag — operator-labeled (e.g. "Bonus"), independent per team
    flag_enabled: bool = Field(default=False)
    flag_label: str = Field(default="Bonus")
    home_flag: bool = Field(default=False)
    away_flag: bool = Field(default=False)

    status: str = Field(default="active")
    # Naive UTC datetimes — SQLite does not preserve timezone info
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class GenericGameCreate(SQLModel):
    home_team: str = "Home"
    away_team: str = "Away"


class GenericGameRead(SQLModel):
    """Response schema — exposes computed clocks, hides started_at fields."""

    id: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int

    clock_enabled: bool
    clock_direction: ClockDirection
    clock_default: int
    clock: int  # current computed value
    clock_running: bool

    shot_clock_enabled: bool
    shot_clock_show_on_display: bool
    shot_clock_direction: ClockDirection
    shot_clock_default: int
    shot_clock: int  # current computed value
    shot_clock_running: bool

    periods_enabled: bool
    periods_display: PeriodsDisplay
    num_periods: int
    current_period: int

    timeouts_enabled: bool
    timeouts_per_team: int
    home_timeouts: int
    away_timeouts: int

    counter_enabled: bool
    counter_label: str
    home_counter: int
    away_counter: int

    possession_enabled: bool
    possession: str | None

    flag_enabled: bool
    flag_label: str
    home_flag: bool
    away_flag: bool

    status: str
    created_at: datetime
    updated_at: datetime
