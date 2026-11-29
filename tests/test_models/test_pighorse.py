"""Unit tests for PIG/HORSE game models."""

from manyboard.models.pighorse import PigHorseGame, PigHorseGameCreate, tokens_for


def test_pighorse_game_defaults() -> None:
    game = PigHorseGame()
    assert game.word == "P I G"
    assert game.players_json == "[]"
    assert game.status == "active"


def test_pighorse_game_create_schema_defaults() -> None:
    create = PigHorseGameCreate()
    assert create.word == "P I G"
    assert create.player_names == []


def test_pighorse_game_create_schema_custom() -> None:
    create = PigHorseGameCreate(word="H O R S E", player_names=["Sam", "Lee"])
    assert create.word == "H O R S E"
    assert create.player_names == ["Sam", "Lee"]


def test_tokens_for_splits_on_whitespace() -> None:
    assert tokens_for("P I G") == ["P", "I", "G"]
    assert tokens_for("H O R S E") == ["H", "O", "R", "S", "E"]


def test_tokens_for_collapses_extra_whitespace() -> None:
    assert tokens_for("  P   I  G ") == ["P", "I", "G"]


def test_tokens_for_allows_multi_character_tokens() -> None:
    assert tokens_for("STRIKE1 STRIKE2 STRIKE3") == ["STRIKE1", "STRIKE2", "STRIKE3"]


def test_tokens_for_empty_word() -> None:
    assert tokens_for("") == []
    assert tokens_for("   ") == []


def test_pighorse_game_has_id() -> None:
    game = PigHorseGame()
    assert game.id is not None
    assert len(game.id) > 0


def test_two_pighorse_games_have_different_ids() -> None:
    g1 = PigHorseGame()
    g2 = PigHorseGame()
    assert g1.id != g2.id
