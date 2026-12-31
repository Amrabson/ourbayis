# -*- coding: utf-8 -*-
"""pytest fixtures. Sets OB_DB_PATH to a fresh temp file (and OB_SECRET_KEY,
no SMTP) BEFORE importing app, so app.py's import-time init_db() never
touches the real ourbayis.db in the repo root."""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import pytest

os.environ["TZ"] = "Asia/Jerusalem"   # date.today() in a test is the site's day (Israel's), also when the run goes on after midnight there
if hasattr(time, "tzset"):
    time.tzset()

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))


@pytest.fixture(scope="session")
def _ready_db(tmp_path_factory):
    """One database, migrated and seeded by the real init_db(), that every test starts from a copy of. Building it
    from nothing (56 migrations, each its own commit) took most of each test's time; init_db() still runs per test,
    on the copy, where it has nothing left to do. Tests of the migrations themselves build their own databases."""
    path = tmp_path_factory.mktemp("ready") / "ready.db"
    env = dict(os.environ, OB_DB_PATH=str(path), OB_SECRET_KEY="test-secret-key", OB_RATES='{"USD": 3.7}',
               OB_ENV_FILE=str(path.parent / "no-such.env"))
    env.pop("OB_SMTP_HOST", None)
    subprocess.run([sys.executable, "-c", "import app"], cwd=str(BASE), env=env, check=True, capture_output=True)
    con = sqlite3.connect(str(path))
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.close()
    return path


@pytest.fixture(autouse=True)
def _today_is_today(request, monkeypatch):
    """Some test files keep the date as TODAY, set when the run starts. The whole run takes a quarter of an hour, so one that
    passes midnight failed the ones after it: each test gets the day it runs on."""
    if isinstance(getattr(request.module, "TODAY", None), str):
        monkeypatch.setattr(request.module, "TODAY", date.today().isoformat())


@pytest.fixture
def app_module(tmp_path, monkeypatch, _ready_db):
    """Import app fresh against a temp DB for this test. app.py runs init_db()
    at import time, so we remove any cached import and re-import per test."""
    db_path = tmp_path / "test.db"
    shutil.copyfile(_ready_db, db_path)
    monkeypatch.setenv("OB_DB_PATH", str(db_path))
    monkeypatch.setenv("OB_SECRET_KEY", "test-secret-key")
    monkeypatch.delenv("OB_SMTP_HOST", raising=False)
    monkeypatch.setenv("OB_ENV_FILE", str(tmp_path / "no-such.env"))  # never read a real instance/ob.env
    monkeypatch.setenv("OB_RATES", '{"USD": 3.7}')  # pin: never read instance/rates.json in tests
    monkeypatch.delenv("OB_RATES_DATE", raising=False)
    monkeypatch.delenv("OB_SECURE_COOKIES", raising=False)
    monkeypatch.delenv("OB_TRUST_PROXY", raising=False)
    for mod in list(sys.modules):
        if mod == "app" or mod.startswith("ob_"):
            del sys.modules[mod]
    import app as app_mod
    app_mod.app.config["TESTING"] = True
    return app_mod


@pytest.fixture
def app(app_module):
    return app_module.app


@pytest.fixture
def client(app):
    return app.test_client()


def get_csrf(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else None


def get_form_key(html):
    m = re.search(r'name="form_key" value="([^"]+)"', html)
    return m.group(1) if m else None


def signup(client, email="a@b.com", name="Test User", password="password1"):
    r = client.get("/signup")
    tok = get_csrf(r.get_data(as_text=True))
    return client.post("/signup", data=dict(
        csrf_token=tok, name=name, email=email, password=password, password2=password),
        follow_redirects=True)


def create_registry(client, title="Our Home", couple="Sarah & Dovid", is_public="1"):
    r = client.get("/registry/new")
    tok = get_csrf(r.get_data(as_text=True))
    return client.post("/registry/new", data=dict(
        csrf_token=tok, title=title, couple_names=couple, event_type="wedding",
        is_public=is_public), follow_redirects=True)


def add_item(client, name="Platta", price_nis="300", url="https://example.com/x"):
    r = client.get("/registry/items")
    tok = get_csrf(r.get_data(as_text=True))
    return client.post("/registry/items/add", data=dict(
        csrf_token=tok, name=name, price_nis=price_nis, url=url), follow_redirects=True)
