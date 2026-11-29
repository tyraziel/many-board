"""PIG / HORSE game state models.

Unlike every other sport here, this one has no fixed home/away pairing —
the roster is an arbitrary, mutable list of standalone players. There's no
second DB table for players; the list is small and always read/written as a
whole, so (matching the "irregular/structured state as JSON" convention used
elsewhere for scores) it's stored as a JSON blob and parsed in the router.

Not limited to literal PIG or HORSE: `word` is any space-delimited string the
operator types at creation — "P I G" and "H O R S E" are just the two most
common choices, not the only ones. Each whitespace-separated token becomes
one toggleable slot, so a token doesn't have to be a single letter either
(e.g. "STRIKE1 STRIKE2 STRIKE3" works as well as "O U T").
"""

import json
import uuid
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    """Naive UTC timestamp for SQLite compatibility."""
    return datetime.now(UTC).replace(tzinfo=None)


def tokens_for(word: str) -> list[str]:
    """Split a word into its toggleable tokens."""
    return word.split()


def _default_players_json() -> str:
    return json.dumps([])


class Player(BaseModel):
    """One roster entry. `letters[i]` is whether `tokens_for(word)[i]` is active."""

    id: str
    name: str
    letters: list[bool]


class PigHorseGame(SQLModel, table=True):
    __tablename__ = "pighorse_games"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    # Immutable after creation — picking the word is a one-time decision.
    word: str = Field(default="P I G")
    players_json: str = Field(default_factory=_default_players_json)
    status: str = Field(default="active")
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class PigHorseGameCreate(SQLModel):
    word: str = "P I G"
    player_names: list[str] = Field(default_factory=list)


class PigHorseGameRead(SQLModel):
    id: str
    word: str
    players: list[Player]  # parsed from players_json
    status: str
    created_at: datetime
    updated_at: datetime
