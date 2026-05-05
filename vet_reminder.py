"""Vet reminder engine.

Pure-logic module: no Flask, no direct file I/O. Reads cows and health
events through data_access only, so the dashboard route in app.py can
import it and pytest can unit-test it without a running server.

A cow is overdue if she has no Vet Visit on record, or her latest
Vet Visit was more than VET_REMINDER_DAYS days before the reference
date. The "days" value reported is days since her last Vet Visit
(not days past the threshold).
"""
from datetime import date

import data_access


VET_REMINDER_DAYS = 180


def _latest_vet_visit_date(events):
    """Return the latest Vet Visit date as a datetime.date, or None.

    Skips events whose stored date string fails to parse rather than
    raising — the data file is human-editable, so a malformed entry
    should not break the dashboard.
    """
    visits = []
    for e in events:
        if e.get("event_type") != "Vet Visit":
            continue
        try:
            visits.append(date.fromisoformat(e["date"]))
        except (ValueError, TypeError, KeyError):
            continue
    return max(visits) if visits else None


def is_cow_overdue(tag_id, reference_date=None):
    """Return (is_overdue, status, days) for a single cow.

    - (True, "no_vet_history", None) if no parseable Vet Visit on record.
    - (True, "overdue", N) where N = (reference_date - latest_visit).days, N > 180.
    - (False, None, None) otherwise (within window or future-dated).
    """
    if reference_date is None:
        reference_date = date.today()
    events = data_access.get_events_for_cow(tag_id)
    latest = _latest_vet_visit_date(events)
    if latest is None:
        return True, "no_vet_history", None
    days_since = (reference_date - latest).days
    if days_since > VET_REMINDER_DAYS:
        return True, "overdue", days_since
    return False, None, None


def get_overdue_cows(reference_date=None):
    """Return overdue cows as a list of dicts.

    Each dict has tag_id, name, status, days. status is one of
    "overdue" (with integer days) or "no_vet_history" (with days=None).

    Ordering: overdue cows first, sorted by days descending then
    tag_id ascending; then no-history cows, sorted by tag_id ascending.
    """
    if reference_date is None:
        reference_date = date.today()
    overdue = []
    no_history = []
    for cow in data_access.get_all_cows():
        latest = _latest_vet_visit_date(data_access.get_events_for_cow(cow["tag_id"]))
        if latest is None:
            no_history.append({
                "tag_id": cow["tag_id"],
                "name": cow["name"],
                "status": "no_vet_history",
                "days": None,
            })
            continue
        days_since = (reference_date - latest).days
        if days_since > VET_REMINDER_DAYS:
            overdue.append({
                "tag_id": cow["tag_id"],
                "name": cow["name"],
                "status": "overdue",
                "days": days_since,
            })
    overdue.sort(key=lambda c: (-c["days"], c["tag_id"]))
    no_history.sort(key=lambda c: c["tag_id"])
    return overdue + no_history
