#!/usr/bin/env bash
# Full build: sprites -> icon -> py2app bundle -> prune -> ad-hoc sign.
set -euo pipefail

cd "$(dirname "$0")"

PY="${PY:-.venv/bin/python}"
if [ ! -x "$PY" ]; then
    echo "error: no interpreter at $PY" >&2
    echo "create one with:  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

APP="dist/Salah Pet.app"

echo "==> generating sprite frames"
"$PY" tools/make_sprites.py

echo "==> generating app icon"
"$PY" tools/make_icon.py

echo "==> building the bundle"
rm -rf build dist
"$PY" setup.py py2app >/dev/null

echo "==> pruning unused Qt"
"$PY" tools/prune_bundle.py "$APP"

echo "==> ad-hoc signing"
# Apple silicon refuses to run unsigned binaries, and pruning invalidates the
# signature py2app leaves behind, so re-sign after the prune rather than before.
codesign --force --deep --sign - "$APP" 2>/dev/null
codesign --verify --deep "$APP"

echo
echo "built: $APP  ($(du -sh "$APP" | cut -f1))"
echo "run it with:  open '$APP'"
