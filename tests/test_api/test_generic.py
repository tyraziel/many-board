"""API tests for the Generic Game endpoints."""

from fastapi.testclient import TestClient


def _new_game(client: TestClient, **kwargs: object) -> str:
    payload: dict[str, object] = {"home_team": "Hawks", "away_team": "Owls", **kwargs}
    resp = client.post("/api/generic/games", json=payload)
    id_: str = resp.json()["id"]
    return id_


def test_create_generic_game(client: TestClient) -> None:
    resp = client.post(
        "/api/generic/games", json={"home_team": "Hawks", "away_team": "Owls"}
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["home_team"] == "Hawks"
    assert data["away_team"] == "Owls"
    assert data["home_score"] == 0
    assert data["away_score"] == 0
    assert data["clock_enabled"] is False
    assert data["shot_clock_enabled"] is False
    assert data["periods_enabled"] is False
    assert data["timeouts_enabled"] is False
    assert data["counter_enabled"] is False
    assert data["possession_enabled"] is False
    assert data["flag_enabled"] is False
    assert data["status"] == "active"
    assert "id" in data
    assert "clock_started_at" not in data
    assert "shot_clock_started_at" not in data


def test_get_generic_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.get(f"/api/generic/games/{game_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == game_id


def test_get_generic_game_not_found(client: TestClient) -> None:
    resp = client.get("/api/generic/games/nonexistent-id")
    assert resp.status_code == 404


def test_list_generic_games(client: TestClient) -> None:
    _new_game(client)
    _new_game(client)
    resp = client.get("/api/generic/games")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


def test_delete_generic_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.delete(f"/api/generic/games/{game_id}")
    assert resp.status_code == 204
    assert client.get(f"/api/generic/games/{game_id}").status_code == 404


def test_delete_generic_game_not_found(client: TestClient) -> None:
    resp = client.delete("/api/generic/games/nonexistent-id")
    assert resp.status_code == 404


def test_update_teams(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/teams",
        json={"home_team": "Bobcats", "away_team": "Lions"},
    )
    data = resp.json()
    assert data["home_team"] == "Bobcats"
    assert data["away_team"] == "Lions"


def test_score_add_and_correct(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/score", json={"team": "home", "delta": 3}
    )
    resp = client.patch(
        f"/api/generic/games/{game_id}/score", json={"team": "home", "delta": -1}
    )
    assert resp.json()["home_score"] == 2


def test_score_cannot_go_below_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/score", json={"team": "away", "delta": -1}
    )
    assert resp.status_code == 400


def test_score_invalid_team(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/score", json={"team": "guest", "delta": 1}
    )
    assert resp.status_code == 422


def test_set_status(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/status", json={"status": "final"}
    )
    assert resp.json()["status"] == "final"


# --- Main clock ---


def test_clock_config_enable_and_direction(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/clock/config",
        json={"enabled": True, "direction": "up"},
    )
    data = resp.json()
    assert data["clock_enabled"] is True
    assert data["clock_direction"] == "up"


def test_clock_set_start_stop(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/clock/config", json={"enabled": True})
    client.patch(f"/api/generic/games/{game_id}/clock", json={"seconds": 120})
    resp = client.patch(f"/api/generic/games/{game_id}/clock/start")
    assert resp.json()["clock_running"] is True
    resp = client.patch(f"/api/generic/games/{game_id}/clock/stop")
    assert resp.json()["clock_running"] is False


def test_clock_down_cannot_start_at_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/clock/config", json={"direction": "down"}
    )
    client.patch(f"/api/generic/games/{game_id}/clock", json={"seconds": 0})
    resp = client.patch(f"/api/generic/games/{game_id}/clock/start")
    assert resp.status_code == 400


def test_clock_up_can_start_at_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/clock/config", json={"direction": "up"})
    client.patch(f"/api/generic/games/{game_id}/clock", json={"seconds": 0})
    resp = client.patch(f"/api/generic/games/{game_id}/clock/start")
    assert resp.status_code == 200
    assert resp.json()["clock_running"] is True


def test_clock_reset(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/clock/default", json={"seconds": 300})
    client.patch(f"/api/generic/games/{game_id}/clock", json={"seconds": 10})
    resp = client.patch(f"/api/generic/games/{game_id}/clock/reset")
    assert resp.json()["clock"] == 300


def test_clock_default_updates_current_when_stopped(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/clock/default", json={"seconds": 180}
    )
    data = resp.json()
    assert data["clock_default"] == 180
    assert data["clock"] == 180


# --- Shot clock ---


def test_shot_clock_config(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/shot-clock/config",
        json={"enabled": True, "direction": "down"},
    )
    data = resp.json()
    assert data["shot_clock_enabled"] is True
    assert data["shot_clock_direction"] == "down"
    assert data["shot_clock_show_on_display"] is True


def test_shot_clock_show_on_display_defaults_true(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.get(f"/api/generic/games/{game_id}")
    assert resp.json()["shot_clock_show_on_display"] is True


def test_shot_clock_show_on_display_toggle(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/shot-clock/config",
        json={"show_on_display": False},
    )
    data = resp.json()
    assert data["shot_clock_show_on_display"] is False
    # Unrelated fields are untouched by a partial update
    assert data["shot_clock_enabled"] is False
    assert data["shot_clock_direction"] == "down"


def test_shot_clock_arbitrary_seconds(client: TestClient) -> None:
    """Not limited to the quick-set presets — any value is accepted."""
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 17}
    )
    assert resp.json()["shot_clock"] == 17


def test_shot_clock_quick_set_preset(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 25}
    )
    assert resp.json()["shot_clock"] == 25


def test_shot_clock_set_to_zero_stops_a_running_clock(client: TestClient) -> None:
    """The "Clear" button is just this: set to 0, which already stops it."""
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 10})
    client.patch(f"/api/generic/games/{game_id}/shot-clock/start")
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 0})
    data = resp.json()
    assert data["shot_clock"] == 0
    assert data["shot_clock_running"] is False


def test_shot_clock_start_stop(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 30})
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/start")
    assert resp.json()["shot_clock_running"] is True
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/stop")
    assert resp.json()["shot_clock_running"] is False


def test_shot_clock_down_cannot_start_at_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 0})
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/start")
    assert resp.status_code == 400


def test_shot_clock_reset(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/shot-clock/default", json={"seconds": 35}
    )
    client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 5})
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/reset")
    assert resp.json()["shot_clock"] == 35


def test_shot_clock_reset_start(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/shot-clock/default", json={"seconds": 24}
    )
    client.patch(f"/api/generic/games/{game_id}/shot-clock", json={"seconds": 5})
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/reset-start")
    data = resp.json()
    assert data["shot_clock"] == 24
    assert data["shot_clock_running"] is True


def test_shot_clock_reset_start_rejects_zero_default_down(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/shot-clock/default", json={"seconds": 0}
    )
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/reset-start")
    assert resp.status_code == 400


def test_shot_clock_reset_start_allows_zero_default_up(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/shot-clock/config", json={"direction": "up"}
    )
    client.patch(
        f"/api/generic/games/{game_id}/shot-clock/default", json={"seconds": 0}
    )
    resp = client.patch(f"/api/generic/games/{game_id}/shot-clock/reset-start")
    data = resp.json()
    assert data["shot_clock"] == 0
    assert data["shot_clock_running"] is True


# --- Periods ---


def test_periods_config(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/periods/config",
        json={"enabled": True, "num_periods": 2},
    )
    data = resp.json()
    assert data["periods_enabled"] is True
    assert data["num_periods"] == 2
    assert data["periods_display"] == "text"


def test_periods_display_defaults_text(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.get(f"/api/generic/games/{game_id}")
    assert resp.json()["periods_display"] == "text"


def test_periods_display_set_dots(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/periods/config", json={"display": "dots"}
    )
    data = resp.json()
    assert data["periods_display"] == "dots"
    # Unrelated fields are untouched by a partial update
    assert data["periods_enabled"] is False
    assert data["num_periods"] == 4


def test_periods_config_rejects_out_of_range(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/periods/config", json={"num_periods": 7}
    )
    assert resp.status_code == 422


def test_set_period_direct_jump(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/periods/config", json={"num_periods": 6}
    )
    resp = client.patch(f"/api/generic/games/{game_id}/period", json={"period": 5})
    assert resp.json()["current_period"] == 5


def test_set_period_out_of_range(client: TestClient) -> None:
    game_id = _new_game(client)  # default num_periods = 4
    resp = client.patch(f"/api/generic/games/{game_id}/period", json={"period": 5})
    assert resp.status_code == 422


def test_num_periods_change_clamps_current_period(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/periods/config", json={"num_periods": 6}
    )
    client.patch(f"/api/generic/games/{game_id}/period", json={"period": 6})
    resp = client.patch(
        f"/api/generic/games/{game_id}/periods/config", json={"num_periods": 3}
    )
    assert resp.json()["current_period"] == 3


# --- Timeouts ---


def test_timeouts_config_resets_counts(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/timeouts/config",
        json={"enabled": True, "per_team": 4},
    )
    data = resp.json()
    assert data["timeouts_enabled"] is True
    assert data["timeouts_per_team"] == 4
    assert data["home_timeouts"] == 4
    assert data["away_timeouts"] == 4


def test_use_and_restore_timeout(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(f"/api/generic/games/{game_id}/timeout", json={"team": "home"})
    assert resp.json()["home_timeouts"] == 1
    resp = client.patch(
        f"/api/generic/games/{game_id}/timeout/restore", json={"team": "home"}
    )
    assert resp.json()["home_timeouts"] == 2


def test_use_timeout_floor_at_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/timeout", json={"team": "away"})
    client.patch(f"/api/generic/games/{game_id}/timeout", json={"team": "away"})
    resp = client.patch(f"/api/generic/games/{game_id}/timeout", json={"team": "away"})
    assert resp.status_code == 400


def test_restore_timeout_ceiling_at_per_team(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/timeout/restore", json={"team": "home"}
    )
    assert resp.json()["home_timeouts"] == 2  # default per_team


# --- Counter ---


def test_counter_config_label(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/counter/config",
        json={"enabled": True, "label": "Strikes"},
    )
    data = resp.json()
    assert data["counter_enabled"] is True
    assert data["counter_label"] == "Strikes"


def test_counter_update_and_floor(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/counter", json={"team": "home", "delta": 1}
    )
    resp = client.patch(
        f"/api/generic/games/{game_id}/counter", json={"team": "home", "delta": -2}
    )
    assert resp.status_code == 400


# --- Possession ---


def test_possession_config_and_set(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/possession/config", json={"enabled": True}
    )
    resp = client.patch(
        f"/api/generic/games/{game_id}/possession", json={"team": "away"}
    )
    assert resp.json()["possession"] == "away"


def test_possession_clear(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(f"/api/generic/games/{game_id}/possession", json={"team": "home"})
    resp = client.patch(f"/api/generic/games/{game_id}/possession", json={"team": None})
    assert resp.json()["possession"] is None


# --- Flag ---


def test_flag_config_label(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/generic/games/{game_id}/flag/config",
        json={"enabled": True, "label": "Power Play"},
    )
    data = resp.json()
    assert data["flag_enabled"] is True
    assert data["flag_label"] == "Power Play"


def test_flag_independent_per_team(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/flag", json={"team": "home", "active": True}
    )
    resp = client.get(f"/api/generic/games/{game_id}")
    data = resp.json()
    assert data["home_flag"] is True
    assert data["away_flag"] is False


def test_flag_both_on(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/generic/games/{game_id}/flag", json={"team": "home", "active": True}
    )
    resp = client.patch(
        f"/api/generic/games/{game_id}/flag", json={"team": "away", "active": True}
    )
    data = resp.json()
    assert data["home_flag"] is True
    assert data["away_flag"] is True
