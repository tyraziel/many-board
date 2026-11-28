"""API tests for the basketball game endpoints."""

from fastapi.testclient import TestClient


def _new_game(client: TestClient, **kwargs: object) -> str:
    payload: dict[str, object] = {"home_team": "Hawks", "away_team": "Owls", **kwargs}
    resp = client.post("/api/basketball/games", json=payload)
    id_: str = resp.json()["id"]
    return id_


def test_create_basketball_game(client: TestClient) -> None:
    resp = client.post(
        "/api/basketball/games",
        json={"home_team": "Hawks", "away_team": "Owls"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["home_team"] == "Hawks"
    assert data["away_team"] == "Owls"
    assert data["home_score"] == 0
    assert data["away_score"] == 0
    assert data["game_clock"] == 600
    assert data["game_clock_default"] == 600
    assert data["game_clock_running"] is False
    assert data["status"] == "active"
    assert "id" in data
    assert "game_clock_started_at" not in data


def test_create_basketball_game_custom_clock(client: TestClient) -> None:
    resp = client.post(
        "/api/basketball/games",
        json={"home_team": "Hawks", "away_team": "Owls", "game_clock": 300},
    )
    data = resp.json()
    assert data["game_clock"] == 300
    assert data["game_clock_default"] == 300


def test_get_basketball_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.get(f"/api/basketball/games/{game_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == game_id


def test_get_basketball_game_not_found(client: TestClient) -> None:
    resp = client.get("/api/basketball/games/nonexistent-id")
    assert resp.status_code == 404


def test_list_basketball_games(client: TestClient) -> None:
    _new_game(client)
    _new_game(client)
    resp = client.get("/api/basketball/games")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


def test_delete_basketball_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.delete(f"/api/basketball/games/{game_id}")
    assert resp.status_code == 204
    assert client.get(f"/api/basketball/games/{game_id}").status_code == 404


def test_delete_basketball_game_not_found(client: TestClient) -> None:
    resp = client.delete("/api/basketball/games/nonexistent-id")
    assert resp.status_code == 404


def test_add_score_plus_one(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "home", "delta": 1}
    )
    assert resp.status_code == 200
    assert resp.json()["home_score"] == 1


def test_add_score_plus_two_and_three(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "away", "delta": 2}
    )
    resp = client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "away", "delta": 3}
    )
    assert resp.json()["away_score"] == 5


def test_score_correction_negative(client: TestClient) -> None:
    game_id = _new_game(client)
    client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "home", "delta": 3}
    )
    resp = client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "home", "delta": -2}
    )
    assert resp.json()["home_score"] == 1


def test_score_cannot_go_below_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "home", "delta": -1}
    )
    assert resp.status_code == 400


def test_score_invalid_team(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/score", json={"team": "guest", "delta": 1}
    )
    assert resp.status_code == 422


def test_update_teams(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/teams",
        json={"home_team": "Bobcats", "away_team": "Lions"},
    )
    data = resp.json()
    assert data["home_team"] == "Bobcats"
    assert data["away_team"] == "Lions"


def test_game_clock_start_and_stop(client: TestClient) -> None:
    game_id = _new_game(client, game_clock=120)
    resp = client.patch(f"/api/basketball/games/{game_id}/game-clock/start")
    assert resp.status_code == 200
    assert resp.json()["game_clock_running"] is True

    resp = client.patch(f"/api/basketball/games/{game_id}/game-clock/stop")
    assert resp.status_code == 200
    assert resp.json()["game_clock_running"] is False


def test_game_clock_start_at_zero_fails(client: TestClient) -> None:
    game_id = _new_game(client, game_clock=1)
    client.patch(f"/api/basketball/games/{game_id}/game-clock", json={"seconds": 0})
    resp = client.patch(f"/api/basketball/games/{game_id}/game-clock/start")
    assert resp.status_code == 400


def test_game_clock_set(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/game-clock", json={"seconds": 42}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["game_clock"] == 42
    assert data["game_clock_running"] is False


def test_game_clock_reset(client: TestClient) -> None:
    game_id = _new_game(client, game_clock=300)
    client.patch(f"/api/basketball/games/{game_id}/game-clock", json={"seconds": 10})
    resp = client.patch(f"/api/basketball/games/{game_id}/game-clock/reset")
    assert resp.json()["game_clock"] == 300


def test_game_clock_default_change(client: TestClient) -> None:
    game_id = _new_game(client, game_clock=300)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/game-clock/default", json={"seconds": 180}
    )
    data = resp.json()
    assert data["game_clock_default"] == 180
    assert data["game_clock"] == 180


def test_game_clock_default_rejects_zero(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/game-clock/default", json={"seconds": 0}
    )
    assert resp.status_code == 422


def test_set_status(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/basketball/games/{game_id}/status", json={"status": "final"}
    )
    assert resp.json()["status"] == "final"
