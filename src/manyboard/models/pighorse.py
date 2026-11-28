"""PIG / HORSE game state models.

Unlike every other sport here, this one has no fixed home/away pairing —
the roster is an arbitrary, mutable list of standalone players. There's no
second DB table for players; the list is small and always read/written as a
whole, so (matching the "irregular/structured state as JSON" convention used
elsewhere for scores) it's stored as a JSON blob and parsed in the router.
"""

import json
import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    """Naive UTC timestamp for SQLite compatibility."""
    return datetime.now(UTC).replace(tzinfo=None)


class GameStyle(StrEnum):
    PIG = "pig"
    HORSE = "horse"


# The word a player spells out one missed shot at a time. Fixed per style —
# there is no endpoint to change game_style after creation.
STYLE_WORD: dict[GameStyle, str] = {
    GameStyle.PIG: "PIG",
    GameStyle.HORSE: "HORSE",
}


def _default_players_json() -> str:
    return json.dumps([])


class Player(BaseModel):
    """One roster entry. `letters[i]` is whether STYLE_WORD[i] is active."""

    id: str
    name: str
    letters: list[bool]


class PigHorseGame(SQLModel, table=True):
    __tablename__ = "pighorse_games"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    # Immutable after creation — picking a style is a one-time decision.
    game_style: GameStyle = Field(default=GameStyle.PIG)
    players_json: str = Field(default_factory=_default_players_json)
    status: str = Field(default="active")
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class PigHorseGameCreate(SQLModel):
    game_style: GameStyle = GameStyle.PIG
    player_names: list[str] = Field(default_factory=list)


class PigHorseGameRead(SQLModel):
    id: str
    game_style: GameStyle
    players: list[Player]  # parsed from players_json
    status: str
    created_at: datetime
    updated_at: datetime
