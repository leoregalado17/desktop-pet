"""Application entry point."""

from __future__ import annotations

import argparse
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .pet import DesktopPet
from .sprites import SpriteLoadError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="salahpet", description="A desktop pet.")
    parser.add_argument(
        "--scale",
        type=int,
        default=6,
        help="integer pixel scale for the sprite (default: 6)",
    )
    parser.add_argument(
        "--seed", type=int, default=None, help="seed the behaviour RNG (for testing)"
    )
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    if args.scale < 1:
        parser.error("--scale must be at least 1")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Salah Pet")
    app.setQuitOnLastWindowClosed(True)

    # Let Ctrl-C work when running from a terminal: Qt's event loop otherwise
    # never yields to Python often enough to deliver the signal.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    heartbeat = QTimer()
    heartbeat.start(200)
    heartbeat.timeout.connect(lambda: None)

    import random

    rng = random.Random(args.seed) if args.seed is not None else None

    try:
        pet = DesktopPet(scale=args.scale, rng=rng)
    except SpriteLoadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    pet.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
