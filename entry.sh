#!/bin/sh
set -e

# Postgres advisory lock around migrate: with autoscaling, more than one
# container can boot at once (rolling deploy, or a scale-out event). Without
# this lock, two containers racing to apply the same new migration can
# corrupt the schema. pg_advisory_lock blocks the second caller until the
# first releases it, so migrations always apply exactly once per deploy.
python <<'PY'
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "docspace_core.settings")

import django

django.setup()

from django.core.management import call_command
from django.db import connection

LOCK_KEY = 875321  # arbitrary, fixed -- same key every deploy so concurrent
                    # containers serialize on it

with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(%s)", [LOCK_KEY])
    try:
        call_command("migrate", interactive=False)
    finally:
        cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_KEY])
PY

python manage.py collectstatic --noinput

exec gunicorn docspace_core.wsgi:application --bind 0.0.0.0:8000 --workers 3
