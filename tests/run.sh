#!/bin/sh --
set -eu

case "$0" in
    /*) script=$0 ;;
    *)  script=./$0 ;;
esac
interpreter=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x /usr/bin/python3 ]; then
    interpreter=/usr/bin/python3
fi
PYTHONDONTWRITEBYTECODE=1 exec "$interpreter" -- "${script%/*}/check.py"
