# Dairy Farm — chat record

A local Flask + JSON web app for a single Irish dairy farmer to manage their herd.
Academic prototype. Single user, single machine. No auth, no database, no external
APIs, no schedulers, no JavaScript frameworks. Plain HTML forms only. The one
exception is a single `onsubmit="return confirm(...)"` line on each delete form,
explicitly approved during planning as native HTML behaviour for destructive
actions.

This file is the running summary of the planning conversation and the features
implemented so far. Each feature was planned in plan mode, approved by the user,
then implemented one at a time.

## Locked stack
- Flask, Jinja2, one `data.json` file with atomic writes, pytest.
- No database. No external APIs. No JS frameworks. No schedulers.

## Locked data model
- **cow**: `tag_id` (PK str), `name`, `breed`, `age`, `date_joined` (`YYYY-MM-DD` ISO 8601).
- **milking_session**: `id` (auto int), `cow_id` (FK), `date` (`YYYY-MM-DD`), `time` (`HH:MM`), `yield_litres` (> 0).
- **health_event**: `id` (auto int), `cow_id` (FK), `date`, `event_type` (one of `Vet Visit`, `Treatment`, `Illness`), `notes`.
- Deleting a cow cascades to her sessions and events.
- Internal date format is ISO `YYYY-MM-DD`. The `DD-MM-YYYY` form mentioned in
  the original brief was corrected by the user during feature 1 planning.

## Locked vet reminder rule
`VET_REMINDER_DAYS = 180`. A cow is overdue if she has no `Vet Visit` on record,
OR her latest `Vet Visit` was *more than* 180 days before the reference date
(strict `>`, not `>=`).

## Project layout
```
app.py                       Flask app (constants, validation helpers, routes)
data_access.py               JSON persistence (atomic writes, cascade delete)
vet_reminder.py              Pure-logic vet reminder engine
data.json                    Seed/state file
templates/
  base.html                  HTML5 skeleton, nav, flash messages, content block
  registry.html              Cow registry list (table)
  cow_form.html              Combined add/edit form for cows
  cow_profile.html           Per-cow detail + milking + health (5 sections)
  dashboard.html             (empty — feature 5)
static/style.css             (intentionally empty until a styling pass is requested)
tests/
  __init__.py                (empty — feature 6)
  test_vet_reminder.py       (empty — feature 6)
  test_integration.py        (empty — feature 6)
readme.md                    (empty)
```

## Conventions established during planning (apply to future features)
- Validation helpers return `(cleaned_dict, errors_list)` from `request.form`.
- Routes flash messages with categories `success` and `error`.
- On validation failure, re-render the same page (no redirect) and pin errors
  above the offending form so typed values persist; on success, PRG redirect.
- Flask view functions on cow CRUD use the `_route` suffix to avoid clashing
  with `data_access` function names of the same noun.
- Delete forms POST and use a single `onsubmit="return confirm(...)"`.
- Foreign keys (`cow_id`) on child entities come from the URL, never the form.
- `data_access` is *pure persistence*. No business validation lives there.
- `vet_reminder` has no Flask import. It only uses `data_access` + stdlib.

---

## Feature 1 — Persistence layer (`data_access.py`)

**Plan summary**
JSON-backed persistence for cows, milking sessions, and health events.
Atomic writes via tmp-file + `flush` + `fsync` + `os.replace`. Auto-increment
IDs computed as `max(existing, default=0) + 1` per collection (no separate
counter). Cascade delete on cows: removing a cow also drops every session and
event with `cow_id == tag_id` in a single save. Pure persistence — no
validation, no date parsing, no business rules.

**Implemented**
- Internal: `_load`, `_save`, `_next_id`.
- Cows: `get_all_cows`, `get_cow`, `add_cow` (raises `ValueError` on duplicate
  `tag_id`), `update_cow` (ignores attempts to change `tag_id`), `delete_cow`
  (cascades).
- Milking sessions: `get_all_sessions`, `get_sessions_for_cow`,
  `add_session` (returns new id), `delete_session`.
- Health events: `get_all_events`, `get_events_for_cow`, `add_event`,
  `delete_event`.
- `data.json` seeded with `{"cows": [], "milking_sessions": [], "health_events": []}`.

---

## Feature 2 — Cow registry CRUD

**Plan summary**
End-to-end cow CRUD: list, add, edit, delete. One Flask app file with constants
at the top (`ALLOWED_BREEDS`), one validation helper (`_validate_cow`), routes
grouped by feature. Two templates: `registry.html` (list table with Edit link
and inline POST delete form per row) and `cow_form.html` (combined add/edit
form, with `tag_id` `readonly` in edit mode and never trusted from the form
body — the URL is authoritative). `base.html` provides the nav skeleton and
flash messages. Server-side validation is the source of truth; HTML5 `required`
/ `type=number` / `type=date` only assist users.

**Allowed breeds** (locked):
`Holstein-Friesian`, `Jersey`, `Ayrshire`, `Shorthorn`, `Brown Swiss`,
`Montbeliarde`, `Norwegian Red`.

**Implemented**
- Routes: `GET /` → redirect to `/cows`; `GET /cows`; `GET|POST /cows/add`;
  `GET|POST /cows/<tag_id>/edit`; `POST /cows/<tag_id>/delete`.
- Validation rules: `tag_id` required + unique (add only); `name` required;
  `breed` in `ALLOWED_BREEDS`; `age` positive int; `date_joined` valid
  ISO `YYYY-MM-DD`.
- Templates: `base.html`, `registry.html`, `cow_form.html`.

---

## Feature 3 — Cow profile (milking sessions + health events)

**Plan summary**
The cow profile is the only entry point for milking sessions and health events.
No top-level milking log or health log page; both belong inside the cow's
profile. Two add forms and two history tables on one page. Two new validation
helpers (`_validate_session`, `_validate_event`). A small shared
`_render_profile` keeps the GET path and the two POST-failure re-render paths
in sync. Sessions sort by `(date, time)` desc; events sort by `date` desc.
Edit-in-place for sessions/events is intentionally out of scope — delete and
re-add is the supported flow.

**Implemented**
- `EVENT_TYPES = ["Vet Visit", "Treatment", "Illness"]` constant.
- Routes: `GET /cows/<tag_id>`, `POST /cows/<tag_id>/milk/add`,
  `POST /cows/<tag_id>/health/add`,
  `POST /cows/<tag_id>/milk/<int:session_id>/delete`,
  `POST /cows/<tag_id>/health/<int:event_id>/delete`.
- Validation: session needs `date` (ISO), `time` (`HH:MM`),
  `yield_litres` (> 0). Event needs `date`, `event_type` ∈ `EVENT_TYPES`;
  `notes` optional.
- Templates: `cow_profile.html` (5 sections per spec); `registry.html`
  updated so cow names link to their profile.

---

## Feature 4 — Vet reminder engine (`vet_reminder.py`)

**Plan summary**
Pure-logic module: no Flask, no JSON I/O of its own. Reads cows and events
through `data_access`. Standard library only (`datetime`). The dashboard
route (feature 5) will import and call `get_overdue_cows`; tests
(feature 6) will inject a fixed reference date for determinism.

**Date-logic decisions recorded during planning**
1. Comparison is whole-day diff between `datetime.date` objects: ISO date
   strings are parsed with `date.fromisoformat`, then `(reference - visit).days`.
2. No events at all → status `no_vet_history` (no day count).
3. Events but no `Vet Visit` → also `no_vet_history`. Treatment / Illness
   events do not satisfy the rule.
4. Multiple `Vet Visit` events → take the maximum parsed date.
5. Boundaries: 179 days → not overdue. 180 days → not overdue (rule is
   strict `>`, "more than 180"). 181 days → overdue, days = 181.
6. Time of day is irrelevant. Health events have no `time` field. All
   comparisons use `date`, never `datetime`.
7. Future-dated visit → negative day diff → not overdue, never crashes.
8. Bonus robustness: if a stored date string fails to parse, that single
   event is skipped rather than crashing the dashboard.

**Output shape (after user-requested adjustment)**
Both functions report categorical status + integer days as separate values.
No string interpolation of day counts into status strings.

- `is_cow_overdue(tag_id, reference_date=None) -> (bool, str | None, int | None)`
  - `(True, "no_vet_history", None)`
  - `(True, "overdue", N)`
  - `(False, None, None)`
- `get_overdue_cows(reference_date=None) -> list[dict]` where each dict is
  `{tag_id, name, status, days}` with `status` ∈ `{"overdue", "no_vet_history"}`
  and `days` an `int` for `overdue` or `None` for `no_vet_history`.
- Order: overdue cows first, sorted by `days` desc then `tag_id` asc, then
  no-history cows sorted by `tag_id` asc. Total ordering is deterministic.

**Implemented**
- Constant `VET_REMINDER_DAYS = 180`.
- Internal `_latest_vet_visit_date(events)` — tolerant of malformed dates.
- `is_cow_overdue` and `get_overdue_cows` per the shapes above.

---

---

## Feature 5 — Dashboard

**Plan summary**
The dashboard becomes the home view (root now redirects to `/dashboard`, not
`/cows`). It shows two things on one page:
1. Production stats (total litres, distinct cows milked) for a selected date,
   chosen via a `?date=YYYY-MM-DD` query string. Today is the default.
   Missing or malformed `date` falls back silently to today (no flash, no
   error page).
2. Overdue vet visit list, evaluated against today regardless of the date
   picker — overdue is a present-moment status.

The date picker is a `method="get"` form so changes update only the URL
query string (idempotent, bookmarkable). `max="{{ today_iso }}"` is a soft
browser hint matching the spec's "any past date" language; the server does
not enforce past-only because a future date naturally yields zero sessions.

**Implemented**
- New helper [data_access.get_milking_sessions_for_date](data_access.py):
  `[s for s in sessions if s["date"] == date_str]`. Exact ISO match.
- `app.py`: `/` redirects to the dashboard; `dashboard_route` aggregates
  sessions, computes `total_litres` and `cows_milked` (distinct), calls
  `vet_reminder.get_overdue_cows()` with no argument so today is used.
- Local `_format_dmy(iso_date_str)` converts to `DD-MM-YYYY` for the page
  title; the rest of the app continues to work in ISO.
- `templates/dashboard.html` filled in: date picker, production section
  (with empty-state when `session_count == 0`), overdue table (with cow
  link to her profile), or "All cows are up to date on vet visits." when
  empty.
- `base.html` Dashboard nav link switched from literal `/dashboard` to
  `url_for('dashboard_route')` now that the route exists.

---

---

## Feature 6 — Tests (pytest)

**Plan summary**
Four pytest files under `tests/`. A shared `tmp_data_file` fixture in
`conftest.py` monkeypatches [data_access.DATA_FILE](data_access.py#L9) to
a fresh tmp seed per test, so the real `data.json` is never touched and
tests are order-independent. A `client` fixture builds on it for
Flask-test-client integration tests.

After the planning step the user requested a senior-reviewer audit of
the planned suite; that audit identified ~8 gaps. Five were prioritised
into the shipped suite (the security/data-loss ones); the rest were
explicitly deferred.

**Implemented (34 tests, all passing)**
- `tests/conftest.py`: `tmp_data_file` (seeds an empty data.json into
  `tmp_path` and monkeypatches `data_access.DATA_FILE`); `client`
  (function-scoped Flask test client, depends on `tmp_data_file`).
- `tests/test_vet_reminder.py` (12): no-events, only-treatment-illness,
  180/181/179 boundaries, multiple visits use latest, future-dated
  doesn't crash, malformed date doesn't crash, parseable wins over
  malformed (added in audit), `get_overdue_cows` ordering and tiebreak,
  sentinel `VET_REMINDER_DAYS == 180` (added in audit).
- `tests/test_data_access.py` (9): empty seed, add/get cow, duplicate
  raises, `update_cow` ignores tag_id changes, `update_cow` preserves
  unlisted fields and returns False for missing tag (added in audit),
  `delete_cow` return values, cascade delete leaves other cows intact,
  next_id increments and uses max+1 after deletes, JSON round-trip.
- `tests/test_validation.py` (10): valid cow passes; empty fields reject
  every required field; non-positive and non-numeric age; invalid breed;
  malformed date; duplicate tag_id rejected in add mode; edit mode
  ignores form tag_id and skips uniqueness (added in audit); session
  yield 0/negative/non-numeric; session time/date format validation;
  event_type membership.
- `tests/test_integration.py` (3): create cow + session + event persists
  with FK intact; cascade delete via routes empties everything; session
  cow_id comes from URL not form (added in audit — security-relevant).

**Conventions for future tests**
- Always request `tmp_data_file` (or `client`) when the test touches
  `data_access`. Never write to the real `data.json`.
- Pin `reference_date` for any `vet_reminder` call — never rely on
  `date.today()` in a test.
- For validation helpers, pass a plain `dict` as the `form` argument;
  the helpers only call `.get()` on it.

**Deferred from the senior-reviewer audit (not in suite)**
- Default `reference_date=None` branch test (today-dependence).
- `_load` recovery from missing file.
- Validation failure path through routes (200 + form re-render).
- 404 on missing cow routes.
- Dashboard route integration (date arithmetic in response body).
- Tightening assertions to pin exact error wording.

---

## Pending features
- **Feature 7+ (TBD)**: README content; deferred test gaps above.
