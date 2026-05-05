"""Unit tests for the validation helpers in app.py."""
import data_access
from app import _validate_cow, _validate_session, _validate_event


def _valid_cow_form():
    return {
        "tag_id": "IE001",
        "name": "Daisy",
        "breed": "Jersey",
        "age": "4",
        "date_joined": "2022-03-12",
    }


def test_valid_cow_passes(tmp_data_file):
    cleaned, errors = _validate_cow(_valid_cow_form())
    assert errors == []
    assert cleaned["tag_id"] == "IE001"
    assert cleaned["name"] == "Daisy"
    assert cleaned["breed"] == "Jersey"
    assert cleaned["age"] == 4
    assert cleaned["date_joined"] == "2022-03-12"


def test_empty_cow_fields_rejected(tmp_data_file):
    _, errors = _validate_cow({})
    blob = " ".join(errors)
    assert "Tag ID" in blob
    assert "Name" in blob
    assert "Breed" in blob
    assert "Age" in blob
    assert "Date joined" in blob


def test_negative_or_zero_age_rejected(tmp_data_file):
    for bad_age in ("0", "-3"):
        form = _valid_cow_form()
        form["age"] = bad_age
        _, errors = _validate_cow(form)
        assert any("positive integer" in e for e in errors), f"age {bad_age!r}: {errors}"

    form = _valid_cow_form()
    form["age"] = "abc"
    _, errors = _validate_cow(form)
    assert any("whole number" in e for e in errors)


def test_invalid_breed_rejected(tmp_data_file):
    form = _valid_cow_form()
    form["breed"] = "Wagyu"
    _, errors = _validate_cow(form)
    assert any("not in the allowed list" in e for e in errors)


def test_malformed_cow_date_rejected(tmp_data_file):
    form = _valid_cow_form()
    form["date_joined"] = "2022-13-99"
    _, errors = _validate_cow(form)
    assert any("YYYY-MM-DD" in e for e in errors)


def test_duplicate_tag_id_rejected_in_add_mode(tmp_data_file):
    data_access.add_cow({"tag_id": "IE001", "name": "X", "breed": "Jersey",
                         "age": 4, "date_joined": "2022-03-12"})
    _, errors = _validate_cow(_valid_cow_form())
    assert any("already exists" in e for e in errors)


def test_edit_mode_ignores_form_tag_id(tmp_data_file):
    """URL tag_id always wins, form tag_id is ignored, no uniqueness check."""
    data_access.add_cow({"tag_id": "IE001", "name": "X", "breed": "Jersey",
                         "age": 4, "date_joined": "2022-03-12"})
    form = _valid_cow_form()
    form["tag_id"] = "HIJACK"
    cleaned, errors = _validate_cow(form, edit_tag_id="IE001")
    assert errors == []
    assert cleaned["tag_id"] == "IE001"


def test_session_yield_rejected_for_zero_negative_nonnumeric(tmp_data_file):
    base = {"date": "2026-05-01", "time": "06:30"}
    for bad in ("0", "-1"):
        form = {**base, "yield_litres": bad}
        _, errors = _validate_session(form)
        assert any("greater than 0" in e for e in errors), f"yield {bad!r}: {errors}"

    form = {**base, "yield_litres": "abc"}
    _, errors = _validate_session(form)
    assert any("must be a number" in e for e in errors)

    form = {**base, "yield_litres": "22.5"}
    cleaned, errors = _validate_session(form)
    assert errors == []
    assert cleaned["yield_litres"] == 22.5


def test_session_time_and_date_validated(tmp_data_file):
    _, errors = _validate_session({"date": "", "time": "06:30", "yield_litres": "10"})
    assert any("Date" in e for e in errors)

    _, errors = _validate_session({"date": "2026-05-01", "time": "", "yield_litres": "10"})
    assert any("Time" in e for e in errors)

    _, errors = _validate_session({"date": "2026-05-01", "time": "25:99", "yield_litres": "10"})
    assert any("HH:MM" in e for e in errors)

    _, errors = _validate_session({"date": "2026-05-01", "time": "06:30", "yield_litres": "10"})
    assert errors == []


def test_event_invalid_type_rejected(tmp_data_file):
    form = {"date": "2026-05-01", "event_type": "Random", "notes": ""}
    _, errors = _validate_event(form)
    assert any("not allowed" in e for e in errors)

    form = {"date": "2026-05-01", "event_type": "", "notes": ""}
    _, errors = _validate_event(form)
    assert any("Event type is required" in e for e in errors)

    form = {"date": "2026-05-01", "event_type": "Vet Visit", "notes": ""}
    cleaned, errors = _validate_event(form)
    assert errors == []
    assert cleaned["event_type"] == "Vet Visit"
