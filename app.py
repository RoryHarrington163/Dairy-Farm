"""Dairy farm web app — Flask routes."""
from datetime import date, time

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import data_access
import vet_reminder


# --- Constants ---
ALLOWED_BREEDS = [
    "Holstein-Friesian",
    "Jersey",
    "Ayrshire",
    "Shorthorn",
    "Brown Swiss",
    "Montbeliarde",
    "Norwegian Red",
]

EVENT_TYPES = ["Vet Visit", "Treatment", "Illness"]


app = Flask(__name__)
app.secret_key = "dev-secret-not-for-production"


# --- Validation helpers ---

def _validate_cow(form, *, edit_tag_id=None):
    """Validate cow form fields. Returns (cleaned_dict, errors_list)."""
    errors = []
    cleaned = {}

    if edit_tag_id is None:
        tag_id = (form.get("tag_id") or "").strip()
        if not tag_id:
            errors.append("Tag ID is required.")
        elif data_access.get_cow(tag_id) is not None:
            errors.append(f"Tag ID {tag_id!r} already exists.")
        cleaned["tag_id"] = tag_id
    else:
        cleaned["tag_id"] = edit_tag_id

    name = (form.get("name") or "").strip()
    if not name:
        errors.append("Name is required.")
    cleaned["name"] = name

    breed = (form.get("breed") or "").strip()
    if not breed:
        errors.append("Breed is required.")
    elif breed not in ALLOWED_BREEDS:
        errors.append(f"Breed {breed!r} is not in the allowed list.")
    cleaned["breed"] = breed

    age_raw = (form.get("age") or "").strip()
    if not age_raw:
        errors.append("Age is required.")
        cleaned["age"] = age_raw
    else:
        try:
            age = int(age_raw)
            if age <= 0:
                errors.append("Age must be a positive integer.")
                cleaned["age"] = age_raw
            else:
                cleaned["age"] = age
        except ValueError:
            errors.append("Age must be a whole number.")
            cleaned["age"] = age_raw

    date_joined = (form.get("date_joined") or "").strip()
    if not date_joined:
        errors.append("Date joined is required.")
    else:
        try:
            date.fromisoformat(date_joined)
        except ValueError:
            errors.append("Date joined must be a valid date in YYYY-MM-DD format.")
    cleaned["date_joined"] = date_joined

    return cleaned, errors


def _validate_session(form):
    """Validate milking session form fields. Returns (cleaned_dict, errors_list)."""
    errors = []
    cleaned = {}

    date_raw = (form.get("date") or "").strip()
    if not date_raw:
        errors.append("Date is required.")
    else:
        try:
            date.fromisoformat(date_raw)
        except ValueError:
            errors.append("Date must be a valid date in YYYY-MM-DD format.")
    cleaned["date"] = date_raw

    time_raw = (form.get("time") or "").strip()
    if not time_raw:
        errors.append("Time is required.")
    else:
        try:
            time.fromisoformat(time_raw)
        except ValueError:
            errors.append("Time must be in HH:MM format.")
    cleaned["time"] = time_raw

    yield_raw = (form.get("yield_litres") or "").strip()
    if not yield_raw:
        errors.append("Yield (litres) is required.")
        cleaned["yield_litres"] = yield_raw
    else:
        try:
            yield_litres = float(yield_raw)
            if yield_litres <= 0:
                errors.append("Yield (litres) must be greater than 0.")
                cleaned["yield_litres"] = yield_raw
            else:
                cleaned["yield_litres"] = yield_litres
        except ValueError:
            errors.append("Yield (litres) must be a number.")
            cleaned["yield_litres"] = yield_raw

    return cleaned, errors


def _validate_event(form):
    """Validate health event form fields. Returns (cleaned_dict, errors_list)."""
    errors = []
    cleaned = {}

    date_raw = (form.get("date") or "").strip()
    if not date_raw:
        errors.append("Date is required.")
    else:
        try:
            date.fromisoformat(date_raw)
        except ValueError:
            errors.append("Date must be a valid date in YYYY-MM-DD format.")
    cleaned["date"] = date_raw

    event_type = (form.get("event_type") or "").strip()
    if not event_type:
        errors.append("Event type is required.")
    elif event_type not in EVENT_TYPES:
        errors.append(f"Event type {event_type!r} is not allowed.")
    cleaned["event_type"] = event_type

    cleaned["notes"] = (form.get("notes") or "").strip()

    return cleaned, errors


def _format_dmy(iso_date_str):
    """Format YYYY-MM-DD as DD-MM-YYYY for user-facing display."""
    return date.fromisoformat(iso_date_str).strftime("%d-%m-%Y")


def _render_profile(tag_id, *, session_form=None, session_errors=None,
                    event_form=None, event_errors=None):
    """Shared render path for the cow profile page."""
    cow = data_access.get_cow(tag_id)
    sessions = sorted(
        data_access.get_sessions_for_cow(tag_id),
        key=lambda s: (s["date"], s["time"]),
        reverse=True,
    )
    events = sorted(
        data_access.get_events_for_cow(tag_id),
        key=lambda e: e["date"],
        reverse=True,
    )
    return render_template(
        "cow_profile.html",
        cow=cow,
        sessions=sessions,
        events=events,
        event_types=EVENT_TYPES,
        session_form=session_form or {},
        event_form=event_form or {},
        session_errors=session_errors or [],
        event_errors=event_errors or [],
    )


# --- Root ---

@app.route("/")
def index():
    return redirect(url_for("dashboard_route"))


# --- Dashboard ---

@app.route("/dashboard")
def dashboard_route():
    raw = request.args.get("date", "").strip()
    try:
        selected_date = date.fromisoformat(raw) if raw else date.today()
    except ValueError:
        selected_date = date.today()
    selected_iso = selected_date.isoformat()

    sessions = data_access.get_milking_sessions_for_date(selected_iso)
    total_litres = sum(s["yield_litres"] for s in sessions)
    cows_milked = len({s["cow_id"] for s in sessions})

    overdue = vet_reminder.get_overdue_cows()

    return render_template(
        "dashboard.html",
        selected_iso=selected_iso,
        selected_dmy=_format_dmy(selected_iso),
        today_iso=date.today().isoformat(),
        total_litres=total_litres,
        cows_milked=cows_milked,
        session_count=len(sessions),
        overdue=overdue,
    )


# --- Cow registry ---

@app.route("/cows")
def list_cows():
    return render_template("registry.html", cows=data_access.get_all_cows())


@app.route("/cows/add", methods=["GET", "POST"])
def add_cow_route():
    cow = {}
    errors = []
    if request.method == "POST":
        cow, errors = _validate_cow(request.form)
        if not errors:
            data_access.add_cow(cow)
            flash(f"Cow {cow['tag_id']} added.", "success")
            return redirect(url_for("list_cows"))
        for e in errors:
            flash(e, "error")
    return render_template(
        "cow_form.html",
        mode="add",
        cow=cow,
        breeds=ALLOWED_BREEDS,
        errors=errors,
    )


@app.route("/cows/<tag_id>/edit", methods=["GET", "POST"])
def edit_cow_route(tag_id):
    cow = data_access.get_cow(tag_id)
    if cow is None:
        abort(404)
    errors = []
    if request.method == "POST":
        updates, errors = _validate_cow(request.form, edit_tag_id=tag_id)
        if not errors:
            data_access.update_cow(tag_id, updates)
            flash(f"Cow {tag_id} updated.", "success")
            return redirect(url_for("list_cows"))
        for e in errors:
            flash(e, "error")
        cow = {**cow, **updates, "tag_id": tag_id}
    return render_template(
        "cow_form.html",
        mode="edit",
        cow=cow,
        breeds=ALLOWED_BREEDS,
        errors=errors,
    )


@app.route("/cows/<tag_id>/delete", methods=["POST"])
def delete_cow_route(tag_id):
    if data_access.delete_cow(tag_id):
        flash(f"Cow {tag_id} deleted.", "success")
    else:
        flash(f"Cow {tag_id} not found.", "error")
    return redirect(url_for("list_cows"))


# --- Cow profile / sessions / events ---

@app.route("/cows/<tag_id>")
def cow_profile_route(tag_id):
    if data_access.get_cow(tag_id) is None:
        abort(404)
    return _render_profile(tag_id)


@app.route("/cows/<tag_id>/milk/add", methods=["POST"])
def add_session_route(tag_id):
    if data_access.get_cow(tag_id) is None:
        abort(404)
    session, errors = _validate_session(request.form)
    session["cow_id"] = tag_id
    if errors:
        for e in errors:
            flash(e, "error")
        return _render_profile(tag_id, session_form=session, session_errors=errors)
    data_access.add_session(session)
    flash("Milking session added.", "success")
    return redirect(url_for("cow_profile_route", tag_id=tag_id))


@app.route("/cows/<tag_id>/health/add", methods=["POST"])
def add_event_route(tag_id):
    if data_access.get_cow(tag_id) is None:
        abort(404)
    event, errors = _validate_event(request.form)
    event["cow_id"] = tag_id
    if errors:
        for e in errors:
            flash(e, "error")
        return _render_profile(tag_id, event_form=event, event_errors=errors)
    data_access.add_event(event)
    flash("Health event added.", "success")
    return redirect(url_for("cow_profile_route", tag_id=tag_id))


@app.route("/cows/<tag_id>/milk/<int:session_id>/delete", methods=["POST"])
def delete_session_route(tag_id, session_id):
    if data_access.delete_session(session_id):
        flash("Milking session deleted.", "success")
    else:
        flash("Milking session not found.", "error")
    return redirect(url_for("cow_profile_route", tag_id=tag_id))


@app.route("/cows/<tag_id>/health/<int:event_id>/delete", methods=["POST"])
def delete_event_route(tag_id, event_id):
    if data_access.delete_event(event_id):
        flash("Health event deleted.", "success")
    else:
        flash("Health event not found.", "error")
    return redirect(url_for("cow_profile_route", tag_id=tag_id))


if __name__ == "__main__":
    app.run(debug=True)
