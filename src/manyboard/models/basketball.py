"""Basketball (1-on-1 style) game state models."""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    """Naive UTC timestamp for SQLite compatibility."""
    return datetime.now(UTC).replace(tzinfo=None)


class BasketballGame(SQLModel, table=True):
    __tablename__ = "basketball_games"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    home_team: str = Field(default="Home")
    away_team: str = Field(default="Away")
    home_score: int = Field(default=0, ge=0)
    away_score: int = Field(default=0, ge=0)
    # game_clock: single countdown timer (seconds), no periods/quarters, no shot clock
    game_clock_default: int = Field(default=600, ge=1)
    game_clock: int = Field(default=600, ge=0)
    game_clock_running: bool = Field(default=False)
    game_clock_started_at: datetime | None = Field(default=None)
    status: str = Field(default="active")
    # Naive UTC datetimes — SQLite does not preserve timezone info
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class BasketballGameCreate(SQLModel):
    home_team: str = "Home"
    away_team: str = "Away"
    game_clock: int = Field(default=600, ge=1)


class BasketballGameRead(SQLModel):
    """Response schema — exposes the computed clock, hides started_at."""

    id: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    game_clock_default: int
    game_clock: int  # current computed value
    game_clock_running: bool
    status: str
    created_at: datetime
    updated_at: datetime
