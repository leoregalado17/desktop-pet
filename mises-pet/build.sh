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

APP="dist/Mises Pet.app"

# The head is traced from the reference portrait by tools/trace_reference.py,
# whose output (tools/head_art.py) is checked in. That step is deliberately not
# run here: it needs the original photograph, which the repository does not
# carry, and re-running it would invalidate the feature coordinates in
# make_sprites.py without warning.
echo "==> generating sprite frames"
"$PY" tools/make_sprites.py

echo "==> generating app icon"
"$PY" tools/make_icon.py

echo "==> building the bundle"
rm -rf build dist
"$PY" setup.py py2app >/dev/null

echo "==> pruning unused Qt"
"$PY" tools/prune_bundle.py "$APP"

echo "==> stripping Finder detritus"
# codesign refuses to sign a bundle containing resource forks or Finder
# metadata: it fails with "resource fork, Finder information, or similar
# detritus not allowed" and leaves a signature that looks fine until you verify
# it. Finder drops .DS_Store files into any directory it has been asked to
# display, so this has to run immediately before signing, not earlier.
find "$APP" -name ".DS_Store" -delete
xattr -cr "$APP"

echo "==> ad-hoc signing"
# Apple silicon refuses to run unsigned binaries, and pruning invalidates the
# signature py2app leaves behind, so re-sign after the prune rather than before.
# Errors are deliberately not suppressed here -- see above for what hiding them
# costs.
codesign --force --deep --sign - "$APP"
codesign --verify --deep "$APP"

echo
echo "built: $APP  ($(du -sh "$APP" | cut -f1))"
echo "run it with:  open '$APP'"
