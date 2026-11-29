"""API tests for the PIG/HORSE game endpoints."""

from fastapi.testclient import TestClient


def _new_game(client: TestClient, **kwargs: object) -> str:
    payload: dict[str, object] = {
        "word": "P I G",
        "player_names": ["Sam", "Lee"],
        **kwargs,
    }
    resp = client.post("/api/pighorse/games", json=payload)
    id_: str = resp.json()["id"]
    return id_


def test_create_pighorse_game(client: TestClient) -> None:
    resp = client.post(
        "/api/pighorse/games",
        json={"word": "P I G", "player_names": ["Sam", "Lee"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "P I G"
    assert data["status"] == "active"
    assert len(data["players"]) == 2
    names = [p["name"] for p in data["players"]]
    assert names == ["Sam", "Lee"]
    for p in data["players"]:
        assert p["letters"] == [False, False, False]
        assert "id" in p


def test_create_horse_game_has_five_letters(client: TestClient) -> None:
    resp = client.post(
        "/api/pighorse/games",
        json={"word": "H O R S E", "player_names": ["Al"]},
    )
    data = resp.json()
    assert data["word"] == "H O R S E"
    assert data["players"][0]["letters"] == [False] * 5


def test_create_game_with_custom_word(client: TestClient) -> None:
    """Not limited to PIG/HORSE — any space-delimited word works."""
    resp = client.post(
        "/api/pighorse/games",
        json={"word": "O U T", "player_names": ["Al"]},
    )
    data = resp.json()
    assert data["word"] == "O U T"
    assert data["players"][0]["letters"] == [False, False, False]


def test_create_game_with_multi_character_tokens(client: TestClient) -> None:
    """Tokens don't have to be single letters."""
    resp = client.post(
        "/api/pighorse/games",
        json={"word": "STRIKE1 STRIKE2 STRIKE3", "player_names": ["Al"]},
    )
    data = resp.json()
    assert data["players"][0]["letters"] == [False, False, False]


def test_create_game_rejects_empty_word(client: TestClient) -> None:
    resp = client.post("/api/pighorse/games", json={"word": "   "})
    assert resp.status_code == 422


def test_create_game_with_no_players(client: TestClient) -> None:
    resp = client.post("/api/pighorse/games", json={"word": "P I G"})
    assert resp.status_code == 201
    assert resp.json()["players"] == []


def test_create_game_blank_name_gets_default(client: TestClient) -> None:
    resp = client.post(
        "/api/pighorse/games", json={"word": "P I G", "player_names": [""]}
    )
    assert resp.json()["players"][0]["name"] == "Player 1"


def test_get_pighorse_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.get(f"/api/pighorse/games/{game_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == game_id


def test_get_pighorse_game_not_found(client: TestClient) -> None:
    resp = client.get("/api/pighorse/games/nonexistent-id")
    assert resp.status_code == 404


def test_list_pighorse_games(client: TestClient) -> None:
    _new_game(client)
    _new_game(client)
    resp = client.get("/api/pighorse/games")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


def test_delete_pighorse_game(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.delete(f"/api/pighorse/games/{game_id}")
    assert resp.status_code == 204
    assert client.get(f"/api/pighorse/games/{game_id}").status_code == 404


def test_delete_pighorse_game_not_found(client: TestClient) -> None:
    resp = client.delete("/api/pighorse/games/nonexistent-id")
    assert resp.status_code == 404


def test_add_player(client: TestClient) -> None:
    game_id = _new_game(client, player_names=[])
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/add", json={"name": "Jordan"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["players"]) == 1
    assert data["players"][0]["name"] == "Jordan"
    assert data["players"][0]["letters"] == [False, False, False]


def test_add_player_default_name(client: TestClient) -> None:
    game_id = _new_game(client, player_names=[])
    resp = client.patch(f"/api/pighorse/games/{game_id}/players/add", json={})
    assert resp.json()["players"][0]["name"] == "Player 1"


def test_add_player_anytime_mid_game(client: TestClient) -> None:
    game_id = _new_game(client)  # starts with 2 players
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/add", json={"name": "Taylor"}
    )
    assert len(resp.json()["players"]) == 3


def test_add_player_matches_existing_word_length(client: TestClient) -> None:
    game_id = _new_game(client, word="H O R S E", player_names=[])
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/add", json={"name": "Jordan"}
    )
    assert resp.json()["players"][0]["letters"] == [False] * 5


def test_remove_player(client: TestClient) -> None:
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    resp = client.patch(f"/api/pighorse/games/{game_id}/players/{player_id}/remove")
    assert resp.status_code == 200
    remaining = resp.json()["players"]
    assert len(remaining) == 1
    assert all(p["id"] != player_id for p in remaining)


def test_remove_player_not_found(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(f"/api/pighorse/games/{game_id}/players/nonexistent/remove")
    assert resp.status_code == 404


def test_rename_player(client: TestClient) -> None:
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/name",
        json={"name": "Morgan"},
    )
    assert resp.status_code == 200
    renamed = next(p for p in resp.json()["players"] if p["id"] == player_id)
    assert renamed["name"] == "Morgan"


def test_toggle_letter_on(client: TestClient) -> None:
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/letter",
        json={"index": 1, "active": True},
    )
    assert resp.status_code == 200
    updated = next(p for p in resp.json()["players"] if p["id"] == player_id)
    assert updated["letters"] == [False, True, False]


def test_toggle_letter_free_order_not_sequential(client: TestClient) -> None:
    """Letters are independent — enabling letter index 2 without 0/1 is allowed."""
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/letter",
        json={"index": 2, "active": True},
    )
    updated = next(p for p in resp.json()["players"] if p["id"] == player_id)
    assert updated["letters"] == [False, False, True]


def test_toggle_letter_off(client: TestClient) -> None:
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/letter",
        json={"index": 0, "active": True},
    )
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/letter",
        json={"index": 0, "active": False},
    )
    updated = next(p for p in resp.json()["players"] if p["id"] == player_id)
    assert updated["letters"] == [False, False, False]


def test_toggle_letter_out_of_range(client: TestClient) -> None:
    game_id = _new_game(client)
    players = client.get(f"/api/pighorse/games/{game_id}").json()["players"]
    player_id = players[0]["id"]
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/{player_id}/letter",
        json={"index": 3, "active": True},
    )
    assert resp.status_code == 422


def test_toggle_letter_player_not_found(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/players/nonexistent/letter",
        json={"index": 0, "active": True},
    )
    assert resp.status_code == 404


def test_set_status(client: TestClient) -> None:
    game_id = _new_game(client)
    resp = client.patch(
        f"/api/pighorse/games/{game_id}/status", json={"status": "final"}
    )
    assert resp.json()["status"] == "final"
