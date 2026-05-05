"""Unit tests for the vet reminder engine."""
from datetime import date, timedelta

import data_access
import vet_reminder


REF = date(2026, 5, 5)


def _add_cow(tag_id, name="Cow"):
    data_access.add_cow({
        "tag_id": tag_id,
        "name": name,
        "breed": "Jersey",
        "age": 3,
        "date_joined": "2022-01-01",
    })


def _add_visit(tag_id, days_ago):
    when = (REF - timedelta(days=days_ago)).isoformat()
    data_access.add_event({
        "cow_id": tag_id,
        "date": when,
        "event_type": "Vet Visit",
        "notes": "",
    })


def _add_event_raw(tag_id, event_type, date_str, notes=""):
    data_access.add_event({
        "cow_id": tag_id,
        "date": date_str,
        "event_type": event_type,
        "notes": notes,
    })


def test_no_events_returns_no_vet_history(tmp_data_file):
    _add_cow("IE001")
    assert vet_reminder.is_cow_overdue("IE001", REF) == (True, "no_vet_history", None)


def test_only_treatment_and_illness_returns_no_vet_history(tmp_data_file):
    _add_cow("IE001")
    _add_event_raw("IE001", "Treatment", "2026-04-01")
    _add_event_raw("IE001", "Illness", "2026-03-01")
    assert vet_reminder.is_cow_overdue("IE001", REF) == (True, "no_vet_history", None)


def test_vet_visit_180_days_ago_not_overdue(tmp_data_file):
    _add_cow("IE001")
    _add_visit("IE001", 180)
    assert vet_reminder.is_cow_overdue("IE001", REF) == (False, None, None)


def test_vet_visit_181_days_ago_is_overdue(tmp_data_file):
    _add_cow("IE001")
    _add_visit("IE001", 181)
    assert vet_reminder.is_cow_overdue("IE001", REF) == (True, "overdue", 181)


def test_vet_visit_179_days_ago_not_overdue(tmp_data_file):
    _add_cow("IE001")
    _add_visit("IE001", 179)
    assert vet_reminder.is_cow_overdue("IE001", REF) == (False, None, None)


def test_multiple_vet_visits_only_latest_matters(tmp_data_file):
    _add_cow("IE001")
    _add_visit("IE001", 400)
    _add_visit("IE001", 50)
    assert vet_reminder.is_cow_overdue("IE001", REF) == (False, None, None)


def test_future_dated_vet_visit_not_overdue(tmp_data_file):
    _add_cow("IE001")
    _add_visit("IE001", -10)
    is_overdue, status, days = vet_reminder.is_cow_overdue("IE001", REF)
    assert is_overdue is False
    assert status is None
    assert days is None


def test_malformed_date_does_not_crash(tmp_data_file):
    _add_cow("IE001")
    _add_event_raw("IE001", "Vet Visit", "not-a-date")
    assert vet_reminder.is_cow_overdue("IE001", REF) == (True, "no_vet_history", None)


def test_parseable_vet_visit_wins_over_malformed(tmp_data_file):
    """Mixed parseable + malformed Vet Visit: parseable should win."""
    _add_cow("IE001")
    _add_event_raw("IE001", "Vet Visit", "not-a-date")
    _add_visit("IE001", 50)
    assert vet_reminder.is_cow_overdue("IE001", REF) == (False, None, None)


def test_get_overdue_cows_ordering(tmp_data_file):
    _add_cow("IE_A", name="Alpha")
    _add_visit("IE_A", 200)
    _add_cow("IE_B", name="Beta")
    _add_visit("IE_B", 300)
    _add_cow("IE_C", name="Charlie")
    _add_cow("IE_D", name="Delta")
    _add_visit("IE_D", 50)

    result = vet_reminder.get_overdue_cows(REF)
    assert len(result) == 3
    assert result[0]["tag_id"] == "IE_B"
    assert result[0]["status"] == "overdue"
    assert result[0]["days"] == 300
    assert result[1]["tag_id"] == "IE_A"
    assert result[1]["status"] == "overdue"
    assert result[1]["days"] == 200
    assert result[2]["tag_id"] == "IE_C"
    assert result[2]["status"] == "no_vet_history"
    assert result[2]["days"] is None
    assert all(set(d.keys()) == {"tag_id", "name", "status", "days"} for d in result)


def test_get_overdue_cows_tiebreak_by_tag_id(tmp_data_file):
    _add_cow("IE_B")
    _add_visit("IE_B", 250)
    _add_cow("IE_A")
    _add_visit("IE_A", 250)
    _add_cow("IE_D")
    _add_cow("IE_C")

    result = vet_reminder.get_overdue_cows(REF)
    overdue = [c for c in result if c["status"] == "overdue"]
    no_history = [c for c in result if c["status"] == "no_vet_history"]
    assert [c["tag_id"] for c in overdue] == ["IE_A", "IE_B"]
    assert [c["tag_id"] for c in no_history] == ["IE_C", "IE_D"]


def test_vet_reminder_days_constant_is_180():
    """Sentinel: locked spec value."""
    assert vet_reminder.VET_REMINDER_DAYS == 180
