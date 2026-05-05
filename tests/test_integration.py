"""Integration tests via the Flask test client."""
import json

import data_access


def _add_cow_via_route(client, tag_id="IE001", name="Daisy"):
    return client.post("/cows/add", data={
        "tag_id": tag_id,
        "name": name,
        "breed": "Jersey",
        "age": "4",
        "date_joined": "2022-03-12",
    })


def test_create_cow_session_event_persists_with_fk_intact(client, tmp_data_file):
    r = _add_cow_via_route(client)
    assert r.status_code == 302

    r = client.post("/cows/IE001/milk/add", data={
        "date": "2026-05-01",
        "time": "06:30",
        "yield_litres": "22.5",
    })
    assert r.status_code == 302

    r = client.post("/cows/IE001/health/add", data={
        "date": "2026-04-01",
        "event_type": "Vet Visit",
        "notes": "Annual",
    })
    assert r.status_code == 302

    cows = data_access.get_all_cows()
    sessions = data_access.get_all_sessions()
    events = data_access.get_all_events()

    assert len(cows) == 1 and cows[0]["tag_id"] == "IE001"
    assert len(sessions) == 1
    assert sessions[0]["cow_id"] == "IE001"
    assert "id" in sessions[0]
    assert len(events) == 1
    assert events[0]["cow_id"] == "IE001"
    assert "id" in events[0]


def test_cascade_delete_via_routes_removes_everything(client, tmp_data_file):
    _add_cow_via_route(client)
    client.post("/cows/IE001/milk/add", data={
        "date": "2026-05-01", "time": "06:30", "yield_litres": "22.5",
    })
    client.post("/cows/IE001/health/add", data={
        "date": "2026-04-01", "event_type": "Vet Visit", "notes": "",
    })

    r = client.post("/cows/IE001/delete")
    assert r.status_code == 302

    assert data_access.get_all_cows() == []
    assert data_access.get_all_sessions() == []
    assert data_access.get_all_events() == []

    raw = json.loads(tmp_data_file.read_text(encoding="utf-8"))
    assert raw == {"cows": [], "milking_sessions": [], "health_events": []}


def test_session_cow_id_comes_from_url_not_form(client, tmp_data_file):
    """The URL tag_id always wins for the persisted cow_id, even if the
    form body tries to inject a different cow_id."""
    _add_cow_via_route(client, tag_id="IE001")
    _add_cow_via_route(client, tag_id="IE_HACKER", name="Bad")

    r = client.post("/cows/IE001/milk/add", data={
        "cow_id": "IE_HACKER",
        "date": "2026-05-01",
        "time": "06:30",
        "yield_litres": "22.5",
    })
    assert r.status_code == 302

    sessions = data_access.get_all_sessions()
    assert len(sessions) == 1
    assert sessions[0]["cow_id"] == "IE001"
