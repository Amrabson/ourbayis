#!/bin/bash
# OurBayis first run on PythonAnywhere. In a PythonAnywhere Bash console:
#
#   cd /home/bashertbench && git clone https://github.com/amrabson/ourbayis.git ourbayis
#   bash /home/bashertbench/ourbayis/deploy/pa_first_run.sh
#
# Safe to run again (keeps the virtualenv, the database and your saved settings).
# It does: virtualenv + packages, settings file (instance/ob.env), exchange rates,
# first admin, a test email, `manage.py check`, then prints the three things to
# paste into the Web and Tasks tabs.
set -e
APP="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$APP" = "$HOME" ] || [ ! -f "$APP/app.py" ] || [ ! -f "$APP/seed_catalog.json" ]; then
  echo "Run this from the OurBayis folder's deploy/ folder (expected /home/bashertbench/ourbayis)."
  echo "Never in the home folder itself: BashertBench lives there."
  exit 1
fi
cd "$APP"
PY="$(command -v python3.11 || command -v python3)"

echo "== 1/6 Virtualenv and packages"
[ -d venv ] || "$PY" -m venv venv
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r requirements.txt

echo "== 2/6 Settings (instance/ob.env)"
venv/bin/python manage.py setup-server

echo "== 3/6 Database and exchange rates"
venv/bin/python -c "import app" > /dev/null   # creates the database and catalog on first run
venv/bin/python manage.py fetch-rates || echo "(rates could not be fetched now; the daily task will retry)"

echo "== 4/6 Admin account"
read -r -p "New admin username (Enter to skip if you already made one): " ADMIN
if [ -n "$ADMIN" ]; then
  venv/bin/python manage.py create-admin "$ADMIN"
fi

echo "== 5/6 Test email"
read -r -p "Send a test email to (Enter to skip): " TO
if [ -n "$TO" ]; then
  venv/bin/python manage.py test-mail "$TO" || echo "(email failed: see the message above, fix with setup-server)"
fi

echo "== 6/6 Check"
venv/bin/python manage.py check || true

cat <<EOF

================ Now in the PythonAnywhere website ================
WEB TAB  (Add a new web app -> your domain -> Manual configuration -> same Python as the venv)
  Virtualenv:            $APP/venv
  Static files:          URL /static/   Directory $APP/static/
  WSGI configuration:    open it, delete everything, paste the contents of
                         $APP/passenger_wsgi.py   (nothing in it needs editing)
  Then press Reload, open the site, and turn on Force HTTPS.

TASKS TAB  (one daily task, any hour, e.g. 02:00; it runs every daily job)
  $APP/venv/bin/python $APP/manage.py daily
(and, if you have room for a second task, weekly prices: $APP/venv/bin/python $APP/manage.py check-prices --apply)

UPDATING LATER:  cd $APP && git pull && venv/bin/pip install -q -r requirements.txt, then Reload.
EOF
