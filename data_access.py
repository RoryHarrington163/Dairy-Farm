"""JSON persistence for the dairy farm app.

Pure data layer: no validation, no business rules. Routes are responsible
for shape/format checks; vet-reminder logic lives in vet_reminder.py.
"""
import json
import os

DATA_FILE = "data.json"


def _load():
    if not os.path.exists(DATA_FILE) or os.path.getsize(DATA_FILE) == 0:
        return {"cows": [], "milking_sessions": [], "health_events": []}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, DATA_FILE)


def _next_id(items):
    return max((i["id"] for i in items), default=0) + 1


# --- Cows ---

def get_all_cows():
    return _load()["cows"]


def get_cow(tag_id):
    for cow in _load()["cows"]:
        if cow["tag_id"] == tag_id:
            return cow
    return None


def add_cow(cow):
    data = _load()
    if any(c["tag_id"] == cow["tag_id"] for c in data["cows"]):
        raise ValueError(f"Cow with tag_id {cow['tag_id']!r} already exists")
    data["cows"].append(cow)
    _save(data)


def update_cow(tag_id, updates):
    data = _load()
    for cow in data["cows"]:
        if cow["tag_id"] == tag_id:
            for key, value in updates.items():
                if key == "tag_id":
                    continue
                cow[key] = value
            _save(data)
            return True
    return False


def delete_cow(tag_id):
    data = _load()
    before = len(data["cows"])
    data["cows"] = [c for c in data["cows"] if c["tag_id"] != tag_id]
    if len(data["cows"]) == before:
        return False
    data["milking_sessions"] = [s for s in data["milking_sessions"] if s["cow_id"] != tag_id]
    data["health_events"] = [e for e in data["health_events"] if e["cow_id"] != tag_id]
    _save(data)
    return True


# --- Milking sessions ---

def get_all_sessions():
    return _load()["milking_sessions"]


def get_sessions_for_cow(cow_id):
    return [s for s in _load()["milking_sessions"] if s["cow_id"] == cow_id]


def get_milking_sessions_for_date(date_str):
    return [s for s in _load()["milking_sessions"] if s["date"] == date_str]


def add_session(session):
    data = _load()
    new_id = _next_id(data["milking_sessions"])
    record = dict(session)
    record["id"] = new_id
    data["milking_sessions"].append(record)
    _save(data)
    return new_id


def delete_session(session_id):
    data = _load()
    before = len(data["milking_sessions"])
    data["milking_sessions"] = [s for s in data["milking_sessions"] if s["id"] != session_id]
    if len(data["milking_sessions"]) == before:
        return False
    _save(data)
    return True


# --- Health events ---

def get_all_events():
    return _load()["health_events"]


def get_events_for_cow(cow_id):
    return [e for e in _load()["health_events"] if e["cow_id"] == cow_id]


def add_event(event):
    data = _load()
    new_id = _next_id(data["health_events"])
    record = dict(event)
    record["id"] = new_id
    data["health_events"].append(record)
    _save(data)
    return new_id


def delete_event(event_id):
    data = _load()
    before = len(data["health_events"])
    data["health_events"] = [e for e in data["health_events"] if e["id"] != event_id]
    if len(data["health_events"]) == before:
        return False
    _save(data)
    return True
