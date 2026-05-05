"""Unit tests for the data access layer."""
import json

import pytest

import data_access


def _cow(tag_id="IE001", name="Daisy"):
    return {"tag_id": tag_id, "name": name, "breed": "Jersey",
            "age": 4, "date_joined": "2022-03-12"}


def test_empty_returns_empty_structure(tmp_data_file):
    assert data_access.get_all_cows() == []
    assert data_access.get_all_sessions() == []
    assert data_access.get_all_events() == []


def test_add_and_get_cow(tmp_data_file):
    cow = _cow()
    data_access.add_cow(cow)
    assert data_access.get_cow("IE001") == cow
    assert data_access.get_cow("missing") is None


def test_add_duplicate_tag_id_raises(tmp_data_file):
    data_access.add_cow(_cow())
    with pytest.raises(ValueError):
        data_access.add_cow(_cow())


def test_update_cow_modifies_fields_not_tag_id(tmp_data_file):
    data_access.add_cow(_cow())
    result = data_access.update_cow("IE001", {"name": "Bessie", "tag_id": "HIJACK"})
    assert result is True
    cow = data_access.get_cow("IE001")
    assert cow["name"] == "Bessie"
    assert cow["tag_id"] == "IE001"
    assert data_access.get_cow("HIJACK") is None


def test_update_cow_preserves_other_fields_and_returns_false_for_missing(tmp_data_file):
    """Unlisted fields preserved; missing tag returns False."""
    data_access.add_cow(_cow())
    data_access.update_cow("IE001", {"name": "Bessie"})
    cow = data_access.get_cow("IE001")
    assert cow["name"] == "Bessie"
    assert cow["breed"] == "Jersey"
    assert cow["age"] == 4
    assert cow["date_joined"] == "2022-03-12"

    assert data_access.update_cow("NOPE", {"name": "X"}) is False


def test_delete_cow_return_value(tmp_data_file):
    assert data_access.delete_cow("missing") is False
    data_access.add_cow(_cow())
    assert data_access.delete_cow("IE001") is True
    assert data_access.get_cow("IE001") is None


def test_cascade_delete_removes_sessions_and_events(tmp_data_file):
    data_access.add_cow(_cow("IE001"))
    data_access.add_cow(_cow("IE002", name="Bess"))
    data_access.add_session({"cow_id": "IE001", "date": "2026-05-01",
                             "time": "06:00", "yield_litres": 10.0})
    data_access.add_session({"cow_id": "IE001", "date": "2026-05-02",
                             "time": "06:00", "yield_litres": 11.0})
    data_access.add_event({"cow_id": "IE001", "date": "2026-04-01",
                           "event_type": "Vet Visit", "notes": ""})
    data_access.add_session({"cow_id": "IE002", "date": "2026-05-01",
                             "time": "06:00", "yield_litres": 9.0})

    data_access.delete_cow("IE001")
    assert data_access.get_sessions_for_cow("IE001") == []
    assert data_access.get_events_for_cow("IE001") == []
    assert len(data_access.get_sessions_for_cow("IE002")) == 1


def test_next_id_auto_increment_and_max_plus_one_after_delete(tmp_data_file):
    data_access.add_cow(_cow())
    id1 = data_access.add_session({"cow_id": "IE001", "date": "2026-05-01",
                                   "time": "06:00", "yield_litres": 1.0})
    id2 = data_access.add_session({"cow_id": "IE001", "date": "2026-05-02",
                                   "time": "06:00", "yield_litres": 2.0})
    id3 = data_access.add_session({"cow_id": "IE001", "date": "2026-05-03",
                                   "time": "06:00", "yield_litres": 3.0})
    assert (id1, id2, id3) == (1, 2, 3)
    data_access.delete_session(id2)
    id4 = data_access.add_session({"cow_id": "IE001", "date": "2026-05-04",
                                   "time": "06:00", "yield_litres": 4.0})
    assert id4 == 4


def test_atomic_write_produces_valid_json(tmp_data_file):
    data_access.add_cow(_cow())
    data_access.add_session({"cow_id": "IE001", "date": "2026-05-01",
                             "time": "06:00", "yield_litres": 22.5})
    raw = json.loads(tmp_data_file.read_text(encoding="utf-8"))
    assert set(raw.keys()) == {"cows", "milking_sessions", "health_events"}
    assert raw["cows"][0]["tag_id"] == "IE001"
    assert raw["milking_sessions"][0]["cow_id"] == "IE001"
