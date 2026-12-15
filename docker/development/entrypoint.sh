#!/bin/sh
set -eu
if [ "${1:-}" != "celery" ]; then
  python manage.py migrate --noinput
fi
exec "$@"
