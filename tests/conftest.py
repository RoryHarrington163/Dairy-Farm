"""Shared pytest fixtures.

Every test that touches data_access uses tmp_data_file so the real
data.json is never modified.
"""
import json

import pytest

import data_access


@pytest.fixture
def tmp_data_file(tmp_path, monkeypatch):
    """Point data_access.DATA_FILE at a fresh empty seed in tmp_path."""
    f = tmp_path / "data.json"
    f.write_text(
        json.dumps({"cows": [], "milking_sessions": [], "health_events": []}),
        encoding="utf-8",
    )
    monkeypatch.setattr(data_access, "DATA_FILE", str(f))
    return f


@pytest.fixture
def client(tmp_data_file):
    """Flask test client with isolated data.json."""
    import app
    app.app.config.update(TESTING=True)
    return app.app.test_client()
