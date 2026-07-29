#!/usr/bin/env python3
"""Strip unused Qt from a py2app bundle.

py2app copies the entire PySide6 package, which drags in QtWebEngine, QtQuick,
Designer, Assistant and friends -- roughly 1.2 GB for an app that only uses
QtCore/QtGui/QtWidgets. `excludes` in setup.py does not help, because those are
frameworks and dylibs rather than Python modules.

Rather than hard-coding a keep-list, this walks `otool -L` from the handful of
binaries we actually load and keeps the transitive closure.

Run:  python3 tools/prune_bundle.py "dist/Salah Pet.app"
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

# Python extension modules the app imports directly.
ROOT_MODULES = ["QtCore.abi3.so", "QtGui.abi3.so", "QtWidgets.abi3.so"]

# Qt plugin directories worth keeping; the cocoa platform plugin is mandatory,
# the styles plugin is what makes menus look native.
KEEP_PLUGIN_DIRS = ["platforms", "styles"]

# Whole directories inside PySide6 that are developer tooling, not runtime.
DROP_DIRS = [
    "Qt/qml", "Qt/translations", "Qt/resources", "Qt/libexec",
    "scripts", "glue", "typesystems", "include", "support",
    "Assistant.app", "Designer.app", "Linguist.app", "Designer.app",
]

FRAMEWORK_RE = re.compile(r"@rpath/(?P<name>Qt\w+)\.framework/")


def otool_deps(path: str) -> set[str]:
    try:
        out = subprocess.run(
            ["otool", "-L", path], capture_output=True, text=True, check=True
        ).stdout
    except subprocess.CalledProcessError:
        return set()
    return {m["name"] for m in FRAMEWORK_RE.finditer(out)}


def framework_binary(lib_dir: str, name: str) -> str:
    return os.path.join(lib_dir, f"{name}.framework", "Versions", "A", name)


def human(nbytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024 or unit == "GB":
            return f"{nbytes:.0f} {unit}" if unit == "B" else f"{nbytes:.1f} {unit}"
        nbytes /= 1024.0
    return ""


def tree_size(path: str) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            fp = os.path.join(root, f)
            if not os.path.islink(fp):
                total += os.path.getsize(fp)
    return total


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    app = sys.argv[1]
    if not os.path.isdir(app):
        print(f"error: no bundle at {app}", file=sys.stderr)
        return 1

    lib_root = os.path.join(app, "Contents", "Resources", "lib")
    # Note the isdir check: the bundle also holds a python3xx.zip alongside.
    pyver = next(
        (
            d
            for d in sorted(os.listdir(lib_root))
            if d.startswith("python") and os.path.isdir(os.path.join(lib_root, d))
        ),
        None,
    )
    if pyver is None:
        print("error: could not find the python lib dir in the bundle", file=sys.stderr)
        return 1
    pyside = os.path.join(lib_root, pyver, "PySide6")
    qt_lib = os.path.join(pyside, "Qt", "lib")
    qt_plugins = os.path.join(pyside, "Qt", "plugins")
    if not os.path.isdir(qt_lib):
        print(f"error: no Qt libs at {qt_lib}", file=sys.stderr)
        return 1

    before = tree_size(app)

    # -- work out which frameworks are reachable -------------------------
    roots = [os.path.join(pyside, m) for m in ROOT_MODULES]
    for sub in KEEP_PLUGIN_DIRS:
        d = os.path.join(qt_plugins, sub)
        if os.path.isdir(d):
            roots += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".dylib")]

    needed: set[str] = set()
    queue = [r for r in roots if os.path.exists(r)]
    seen_binaries = set(queue)
    while queue:
        for name in otool_deps(queue.pop()):
            if name in needed:
                continue
            needed.add(name)
            binary = framework_binary(qt_lib, name)
            if os.path.exists(binary) and binary not in seen_binaries:
                seen_binaries.add(binary)
                queue.append(binary)

    if not needed:
        print("error: dependency scan found nothing -- refusing to prune", file=sys.stderr)
        return 1
    print(f"keeping {len(needed)} frameworks: {', '.join(sorted(needed))}")

    # -- prune frameworks ------------------------------------------------
    removed = 0
    for entry in sorted(os.listdir(qt_lib)):
        if not entry.endswith(".framework"):
            continue
        if entry[: -len(".framework")] in needed:
            continue
        shutil.rmtree(os.path.join(qt_lib, entry), ignore_errors=True)
        removed += 1

    # -- prune the matching Python extension modules ---------------------
    keep_modules = {m.split(".")[0] for m in ROOT_MODULES} | needed
    for entry in sorted(os.listdir(pyside)):
        if entry.endswith(".abi3.so") and entry.split(".")[0] not in keep_modules:
            os.remove(os.path.join(pyside, entry))
            removed += 1

    # -- prune plugins ---------------------------------------------------
    if os.path.isdir(qt_plugins):
        for entry in sorted(os.listdir(qt_plugins)):
            if entry not in KEEP_PLUGIN_DIRS:
                path = os.path.join(qt_plugins, entry)
                shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)
                removed += 1

    # -- prune developer tooling ----------------------------------------
    for rel in DROP_DIRS:
        path = os.path.join(pyside, rel)
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    for entry in sorted(os.listdir(pyside)):
        path = os.path.join(pyside, entry)
        # Standalone command line tools shipped alongside the libraries.
        if os.path.isfile(path) and os.access(path, os.X_OK) and "." not in entry:
            os.remove(path)
            removed += 1

    after = tree_size(app)
    print(
        f"removed {removed} items: {human(before)} -> {human(after)} "
        f"({human(before - after)} saved)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
