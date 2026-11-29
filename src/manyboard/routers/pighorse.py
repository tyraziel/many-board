"""PIG / HORSE game API router."""

import json
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from manyboard.database import get_session
from manyboard.models.pighorse import (
    PigHorseGame,
    PigHorseGameCreate,
    PigHorseGameRead,
    Player,
    tokens_for,
)

router = APIRouter(prefix="/api/pighorse/games", tags=["pighorse"])

SessionDep = Annotated[Session, Depends(get_session)]


# --- Request schemas ---


class AddPlayer(BaseModel):
    name: str | None = None


class RenamePlayer(BaseModel):
    name: str


class LetterUpdate(BaseModel):
    index: int
    active: bool


class StatusUpdate(BaseModel):
    status: str


# --- Helpers ---


def _get_game(game_id: str, session: Session) -> PigHorseGame:
    game = session.get(PigHorseGame, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    return game


def _now() -> datetime:
    """Naive UTC timestamp — SQLite does not preserve timezone info."""
    return datetime.now(UTC).replace(tzinfo=None)


def _save(game: PigHorseGame, session: Session) -> PigHorseGame:
    game.updated_at = _now()
    session.add(game)
    session.commit()
    session.refresh(game)
    return game


def _get_players(game: PigHorseGame) -> list[Player]:
    return [Player.model_validate(p) for p in json.loads(game.players_json)]


def _set_players(game: PigHorseGame, players: list[Player]) -> None:
    game.players_json = json.dumps([p.model_dump() for p in players])


def _get_player(players: list[Player], player_id: str) -> Player:
    for p in players:
        if p.id == player_id:
            return p
    raise HTTPException(status_code=404, detail="Player not found")


def _new_player(name: str | None, word: str, index: int) -> Player:
    return Player(
        id=str(uuid.uuid4()),
        name=name.strip() if name and name.strip() else f"Player {index}",
        letters=[False] * len(tokens_for(word)),
    )


def _to_read(game: PigHorseGame) -> PigHorseGameRead:
    data = game.model_dump()
    data["players"] = _get_players(game)
    return PigHorseGameRead.model_validate(data)


# --- Endpoints ---


@router.post("", status_code=201)
def create_game(data: PigHorseGameCreate, session: SessionDep) -> PigHorseGameRead:
    if not tokens_for(data.word):
        raise HTTPException(
            status_code=422, detail="word must contain at least one token"
        )
    players = [
        _new_player(name, data.word, i + 1) for i, name in enumerate(data.player_names)
    ]
    game = PigHorseGame(word=data.word)
    _set_players(game, players)
    session.add(game)
    session.commit()
    session.refresh(game)
    return _to_read(game)


@router.get("")
def list_games(session: SessionDep) -> list[PigHorseGameRead]:
    return [_to_read(g) for g in session.exec(select(PigHorseGame)).all()]


@router.get("/{game_id}")
def get_game(game_id: str, session: SessionDep) -> PigHorseGameRead:
    return _to_read(_get_game(game_id, session))


@router.delete("/{game_id}", status_code=204)
def delete_game(game_id: str, session: SessionDep) -> None:
    game = _get_game(game_id, session)
    session.delete(game)
    session.commit()


@router.patch("/{game_id}/players/add")
def add_player(
    game_id: str, update: AddPlayer, session: SessionDep
) -> PigHorseGameRead:
    game = _get_game(game_id, session)
    players = _get_players(game)
    players.append(_new_player(update.name, game.word, len(players) + 1))
    _set_players(game, players)
    return _to_read(_save(game, session))


@router.patch("/{game_id}/players/{player_id}/remove")
def remove_player(
    game_id: str, player_id: str, session: SessionDep
) -> PigHorseGameRead:
    game = _get_game(game_id, session)
    players = _get_players(game)
    _get_player(players, player_id)  # 404 if missing
    players = [p for p in players if p.id != player_id]
    _set_players(game, players)
    return _to_read(_save(game, session))


@router.patch("/{game_id}/players/{player_id}/name")
def rename_player(
    game_id: str, player_id: str, update: RenamePlayer, session: SessionDep
) -> PigHorseGameRead:
    game = _get_game(game_id, session)
    players = _get_players(game)
    player = _get_player(players, player_id)
    player.name = update.name.strip() or player.name
    _set_players(game, players)
    return _to_read(_save(game, session))


@router.patch("/{game_id}/players/{player_id}/letter")
def set_letter(
    game_id: str, player_id: str, update: LetterUpdate, session: SessionDep
) -> PigHorseGameRead:
    """Toggle one letter on or off for a player. Letters are independent —
    there's no enforced order, so any letter can be enabled or disabled on
    its own (makes correcting a mis-tap trivial)."""
    game = _get_game(game_id, session)
    players = _get_players(game)
    player = _get_player(players, player_id)
    if not (0 <= update.index < len(player.letters)):
        raise HTTPException(
            status_code=422,
            detail=f"index must be between 0 and {len(player.letters) - 1}",
        )
    player.letters[update.index] = update.active
    _set_players(game, players)
    return _to_read(_save(game, session))


@router.patch("/{game_id}/status")
def set_status(
    game_id: str, update: StatusUpdate, session: SessionDep
) -> PigHorseGameRead:
    game = _get_game(game_id, session)
    game.status = update.status
    return _to_read(_save(game, session))
