"""Unit tests for Generic Game models."""

from manyboard.models.generic import (
    ClockDirection,
    GenericGame,
    GenericGameCreate,
    PeriodsDisplay,
)


def test_generic_game_defaults() -> None:
    game = GenericGame(home_team="Hawks", away_team="Owls")
    assert game.home_score == 0
    assert game.away_score == 0
    assert game.clock_enabled is False
    assert game.clock_direction == ClockDirection.DOWN
    assert game.shot_clock_enabled is False
    assert game.shot_clock_show_on_display is True
    assert game.periods_enabled is False
    assert game.periods_display == PeriodsDisplay.TEXT
    assert game.num_periods == 4
    assert game.current_period == 1
    assert game.timeouts_enabled is False
    assert game.timeouts_per_team == 2
    assert game.counter_enabled is False
    assert game.counter_label == "Fouls"
    assert game.possession_enabled is False
    assert game.possession is None
    assert game.flag_enabled is False
    assert game.flag_label == "Bonus"
    assert game.status == "active"


def test_generic_game_create_schema() -> None:
    create = GenericGameCreate(home_team="Hawks", away_team="Owls")
    assert create.home_team == "Hawks"
    assert create.away_team == "Owls"


def test_clock_direction_enum_values() -> None:
    assert ClockDirection.DOWN == "down"
    assert ClockDirection.UP == "up"


def test_periods_display_enum_values() -> None:
    assert PeriodsDisplay.TEXT == "text"
    assert PeriodsDisplay.DOTS == "dots"


def test_generic_game_has_id() -> None:
    game = GenericGame(home_team="Hawks", away_team="Owls")
    assert game.id is not None
    assert len(game.id) > 0


def test_two_generic_games_have_different_ids() -> None:
    g1 = GenericGame(home_team="Hawks", away_team="Owls")
    g2 = GenericGame(home_team="Rockets", away_team="Comets")
    assert g1.id != g2.id
