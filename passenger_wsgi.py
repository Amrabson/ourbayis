# -*- coding: utf-8 -*-
"""PythonAnywhere WSGI entry point.

On PythonAnywhere: Web tab -> your app -> WSGI configuration file -> replace
its contents with this file's contents. Nothing here needs editing: every
private setting (secret key, site address, email password) lives in
instance/ob.env, which `python manage.py setup-server` writes for you.
Don't put secrets in this file — a value set here wins over instance/ob.env.
"""
import os
import sys

# Path to the project on PythonAnywhere — its own subfolder, never the home folder
# (the same account serves BashertBench from /home/bashertbench itself)
project_home = "/home/bashertbench/ourbayis"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Live-server switches (also written to instance/ob.env by setup-server):
# login cookies only over https, and trust PythonAnywhere's proxy headers
# (rate limits use request.remote_addr and the signed session, never another client-supplied header).
os.environ.setdefault("OB_SECURE_COOKIES", "1")
os.environ.setdefault("OB_TRUST_PROXY", "1")

# Optional, once the domain is fixed: anything else in the Host header gets a 400.
# os.environ.setdefault("OB_ALLOWED_HOSTS", "ourbayis.com,www.ourbayis.com")

from app import app as application  # noqa: E402
