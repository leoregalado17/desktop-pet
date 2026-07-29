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

APP="dist/Hayek Pet.app"

# tools/extract_head.py is deliberately not run here. It reads the reference
# photograph and re-derives assets/head.png, and the eye coordinates in
# make_sprites.py are measured against that exact output -- so re-running it
# silently invalidates them. Run it by hand when the reference changes, then
# check the blink still lands on his eyes.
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
codesign --force --deep --sign - "$APP"
codesign --verify --deep "$APP"

echo
echo "built: $APP  ($(du -sh "$APP" | cut -f1))"
echo "run it with:  open '$APP'"
