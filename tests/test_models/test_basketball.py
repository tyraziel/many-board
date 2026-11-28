"""Unit tests for basketball game models."""

from manyboard.models.basketball import BasketballGame, BasketballGameCreate


def test_basketball_game_defaults() -> None:
    game = BasketballGame(home_team="Hawks", away_team="Owls")
    assert game.home_score == 0
    assert game.away_score == 0
    assert game.game_clock == 600
    assert game.game_clock_default == 600
    assert game.game_clock_running is False
    assert game.status == "active"


def test_basketball_game_create_schema() -> None:
    create = BasketballGameCreate(home_team="Hawks", away_team="Owls")
    assert create.home_team == "Hawks"
    assert create.away_team == "Owls"
    assert create.game_clock == 600


def test_basketball_game_create_custom_clock() -> None:
    create = BasketballGameCreate(home_team="Hawks", away_team="Owls", game_clock=300)
    assert create.game_clock == 300


def test_basketball_game_has_id() -> None:
    game = BasketballGame(home_team="Hawks", away_team="Owls")
    assert game.id is not None
    assert len(game.id) > 0


def test_two_basketball_games_have_different_ids() -> None:
    g1 = BasketballGame(home_team="Hawks", away_team="Owls")
    g2 = BasketballGame(home_team="Rockets", away_team="Comets")
    assert g1.id != g2.id
