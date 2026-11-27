#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    printf '%s\n' 'Install Python 3.10 or newer from python.org or your package manager, then try again.' >&2
    exit 1
fi
if [ ! -x .venv/bin/python ]; then
    printf '%s\n' 'Preparing the app for first use…'
    python3 -m venv .venv
fi
if [ ! -f .venv/ready ]; then
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
    touch .venv/ready
fi
exec .venv/bin/python app.py
