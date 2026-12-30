# -*- coding: utf-8 -*-
"""Going live: `manage.py setup-server` writes instance/ob.env, `check` refuses placeholders,
`daily` runs every daily job in one task, and product requests are emailed to the owner."""
import os
import sqlite3
import subprocess
import sys

from conftest import BASE, get_csrf


def _manage(*args, **env):
    return subprocess.run([sys.executable, os.path.join(BASE, "manage.py"), *args], cwd=BASE,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", **env},
                          capture_output=True, text=True, encoding="utf-8")


def _read(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            out[k] = v.strip('"')
    return out


def test_setup_server_writes_settings_and_keeps_them(app_module, tmp_path):
    env_file = tmp_path / "ob.env"
    env = dict(OB_ENV_FILE=str(env_file), OB_DB_PATH=os.environ["OB_DB_PATH"])
    r = _manage("setup-server", "--yes", "--domain", "https://www.ourbayis.com/", "--email", "",
                "--notify", "owner@example.com", **env)
    assert r.returncode == 0, r.stdout + r.stderr
    v = _read(env_file)
    assert v["OB_BASE_URL"] == "https://www.ourbayis.com"
    assert len(v["OB_SECRET_KEY"]) >= 32 and v["OB_SECRET_KEY"] not in r.stdout
    assert v["OB_SECURE_COOKIES"] == "1" and v["OB_TRUST_PROXY"] == "1"
    assert v["OB_NOTIFY_EMAIL"] == "owner@example.com"
    assert v["OB_CONCIERGE"] == "0"  # off unless asked for: payment links need a registered business
    assert "OB_SMTP_USER" not in v  # no email given: email stays off rather than half set up

    # a second run keeps the secret and anything added by hand, and changes only what's given
    env_file.write_text(env_file.read_text(encoding="utf-8") + "OB_WHATSAPP=972500000000\n", encoding="utf-8")
    r = _manage("setup-server", "--yes", "--concierge", "1", **env)
    assert r.returncode == 0, r.stdout + r.stderr
    v2 = _read(env_file)
    assert v2["OB_SECRET_KEY"] == v["OB_SECRET_KEY"]
    assert v2["OB_BASE_URL"] == "https://www.ourbayis.com" and v2["OB_CONCIERGE"] == "1"
    assert v2["OB_WHATSAPP"] == "972500000000"


def test_setup_server_replaces_a_placeholder_secret(app_module, tmp_path):
    env_file = tmp_path / "ob.env"
    env_file.write_text("OB_SECRET_KEY=REPLACE-WITH-A-LONG-RANDOM-SECRET\n", encoding="utf-8")
    r = _manage("setup-server", "--yes", "--domain", "ourbayis.com", OB_ENV_FILE=str(env_file),
                OB_DB_PATH=os.environ["OB_DB_PATH"])
    assert r.returncode == 0, r.stdout + r.stderr
    v = _read(env_file)
    assert "REPLACE" not in v["OB_SECRET_KEY"] and len(v["OB_SECRET_KEY"]) >= 32
    assert v["OB_BASE_URL"] == "https://ourbayis.com"


def test_check_and_app_refuse_placeholder_settings(app_module, tmp_path):
    env = dict(OB_DB_PATH=os.environ["OB_DB_PATH"], OB_ENV_FILE=str(tmp_path / "none.env"),
               OB_SECURE_COOKIES="1", OB_SECRET_KEY="REPLACE-WITH-A-LONG-RANDOM-SECRET",
               OB_BASE_URL="https://REPLACE-WITH-YOUR-DOMAIN")
    r = _manage("check", **env)
    assert r.returncode == 1
    assert "PROBLEM: OB_SECRET_KEY is a placeholder" in r.stdout
    assert "PROBLEM: OB_BASE_URL is still a placeholder" in r.stdout
    imp = subprocess.run([sys.executable, "-c", "import app"], cwd=BASE, capture_output=True, text=True,
                         env={**os.environ, **env, "PYTHONIOENCODING": "utf-8"}, encoding="utf-8")
    assert imp.returncode != 0 and "setup-server" in imp.stderr


def test_daily_runs_every_job_and_keeps_going_after_a_failure(app_module, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OB_BACKUP_DIR", str(tmp_path / "bk"))
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    monkeypatch.setattr(app_module, "il_rest_now", lambda when=None: False)
    sys.modules.pop("manage", None)
    import manage
    ran = []
    monkeypatch.setattr(manage, "cmd_fetch_rates", lambda a: ran.append("rates") or 1)  # no network; "fails"
    rc = manage.cmd_daily(None)
    out = capsys.readouterr().out
    assert rc == 1 and ran == ["rates"]
    for job in ("expire-claims", "remind-claims", "weekly-summary", "send-mail", "fetch-rates", "backup"):
        assert f"== {job}" in out
    assert "these failed: fetch-rates" in out
    assert list((tmp_path / "bk").glob("ourbayis-*.db"))  # the backup still ran after the failure


def test_product_request_is_emailed_to_the_owner(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    tok = get_csrf(client.get("/catalog").get_data(as_text=True))
    r = client.post("/request-product", data=dict(csrf_token=tok, text="A double stroller", link="https://shop.example/x",
                                                  email="me@example.com", next="/catalog", website=""))
    assert r.status_code == 302
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    mail = db.execute("SELECT * FROM mail_outbox WHERE to_addr='owner@example.com'").fetchall()
    db.close()
    assert len(mail) == 1
    assert mail[0]["subject"] == "OurBayis product request" and "A double stroller" in mail[0]["body"]


def test_search_engine_verification_tags(app_module, monkeypatch):
    monkeypatch.setenv("OB_GOOGLE_SITE_VERIFICATION", "abcDEF123_-xyz")
    monkeypatch.setenv("OB_BING_SITE_VERIFICATION", '"><script>x</script>')  # a pasted tag / junk is ignored
    for mod in list(sys.modules):
        if mod == "app" or mod.startswith("ob_"):
            del sys.modules[mod]
    import app as fresh
    html = fresh.app.test_client().get("/").get_data(as_text=True)
    assert '<meta name="google-site-verification" content="abcDEF123_-xyz">' in html
    assert "msvalidate.01" not in html and "<script>x" not in html


def test_every_command_the_deploy_notes_give_exists(monkeypatch, capsys):
    import re
    import manage
    names = set(re.findall(r"/manage\.py ([a-z][a-z-]*)", open(os.path.join(BASE, "DEPLOY_AI.md"), encoding="utf-8").read()))
    assert {"daily", "remind-dates", "forget-old"} <= names
    for name in sorted(names):
        monkeypatch.setattr(sys, "argv", ["manage.py", name, "--help"])
        try:
            manage.main()
        except SystemExit as e:
            assert e.code == 0, "manage.py %s: %s" % (name, capsys.readouterr().err)
