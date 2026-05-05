# Cork Dairy Farm Management System

A local Flask web app for a single Irish dairy farmer to manage their herd. It
covers a cow registry, milking logs, health events, vet reminders, and a daily
production dashboard. Academic prototype: single user, single machine, no
authentication.

## Setup

```bash
git clone <repo-url>
cd "Dairy Farm"

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Run

```bash
python app.py
```

Then open http://127.0.0.1:5000/ in a browser. The root path redirects to the
dashboard.

## Tests

```bash
python -m pytest tests/ -v
```

34 tests across four files. Tests use a `tmp_data_file` fixture that
monkeypatches the data file path, so the real `data.json` is never touched and
tests run cleanly in any order.

## Project structure

```
Dairy Farm/
├── app.py                  Flask routes, validation helpers, app constants
├── data_access.py          JSON persistence, atomic writes, cascade delete
├── vet_reminder.py         Pure-logic vet reminder engine (180-day rule)
├── data.json               State file (auto-seeded if missing)
├── requirements.txt        Flask, pytest
├── templates/
│   ├── base.html           Skeleton, nav, flash messages
│   ├── registry.html       Cow registry list
│   ├── cow_form.html       Combined add/edit cow form
│   ├── cow_profile.html    Cow detail + milking + health
│   └── dashboard.html      Daily production stats + overdue list
├── static/
│   └── style.css           Cream-and-sage palette
└── tests/
    ├── conftest.py         Shared fixtures
    ├── test_data_access.py
    ├── test_validation.py
    ├── test_vet_reminder.py
    └── test_integration.py
```

## Features

1. **Cow registry**: list, add, edit, and delete cows. Validation enforces
   unique tag IDs, allowed breeds, positive age, and ISO date.
2. **Milking logs**: per-cow milking sessions with date, time, and litres.
   History is shown reverse-chronologically on the cow profile.
3. **Health events**: per-cow vet visits, treatments, and illness records
   with optional notes.
4. **Vet reminder engine**: flags any cow whose latest Vet Visit was more
   than 180 days ago, or who has no Vet Visit on record.
5. **Daily dashboard**: total litres and distinct cows milked for any
   selected date, plus the current overdue-vet list (always evaluated
   against today).

## Stack

- Flask + Jinja2 (server-side rendered HTML, no JS framework)
- JSON file storage with atomic writes (`os.replace` after `fsync`)
- pytest for the test suite
- No external APIs, no database, no schedulers — runs entirely on the
  local machine.
