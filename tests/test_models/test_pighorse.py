"""Unit tests for PIG/HORSE game models."""

from manyboard.models.pighorse import GameStyle, PigHorseGame, PigHorseGameCreate


def test_pighorse_game_defaults() -> None:
    game = PigHorseGame()
    assert game.game_style == GameStyle.PIG
    assert game.players_json == "[]"
    assert game.status == "active"


def test_pighorse_game_create_schema_defaults() -> None:
    create = PigHorseGameCreate()
    assert create.game_style == GameStyle.PIG
    assert create.player_names == []


def test_pighorse_game_create_schema_custom() -> None:
    create = PigHorseGameCreate(game_style=GameStyle.HORSE, player_names=["Sam", "Lee"])
    assert create.game_style == GameStyle.HORSE
    assert create.player_names == ["Sam", "Lee"]


def test_game_style_enum_values() -> None:
    assert GameStyle.PIG == "pig"
    assert GameStyle.HORSE == "horse"


def test_pighorse_game_has_id() -> None:
    game = PigHorseGame()
    assert game.id is not None
    assert len(game.id) > 0


def test_two_pighorse_games_have_different_ids() -> None:
    g1 = PigHorseGame()
    g2 = PigHorseGame()
    assert g1.id != g2.id
