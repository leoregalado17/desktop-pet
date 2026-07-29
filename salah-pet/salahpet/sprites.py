"""Loading and scaling of the pixel-art frames.

Frames live in ``assets/frames`` as ``<animation>_<index>.png``. They are tiny
(32x41), so everything is pre-scaled once at startup and cached, both facing
right (as authored) and facing left (mirrored).
"""

from __future__ import annotations

import os
import re
from collections import defaultdict

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTransform

FRAMES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "frames")

# Animation names may carry a costume prefix ("pharaoh_trophy_02.png"), so the
# name is everything up to the *last* underscore.
_FRAME_RE = re.compile(r"^(?P<name>[a-z][a-z_]*)_(?P<index>\d+)\.png$")

# Facing directions, used as the second key into the cache.
RIGHT, LEFT = 1, -1


class SpriteLoadError(RuntimeError):
    pass


class SpriteSet:
    """All animations, pre-scaled with nearest-neighbour sampling."""

    def __init__(self, scale: int = 6, frames_dir: str = FRAMES_DIR):
        self.scale = scale
        self._frames: dict[str, dict[int, list[QPixmap]]] = {}
        self.width = 0
        self.height = 0
        self._load(frames_dir)

    def _load(self, frames_dir: str) -> None:
        if not os.path.isdir(frames_dir):
            raise SpriteLoadError(
                f"No frames directory at {frames_dir}. "
                "Run: python3 tools/make_sprites.py"
            )

        grouped: dict[str, list[tuple[int, str]]] = defaultdict(list)
        for entry in os.listdir(frames_dir):
            match = _FRAME_RE.match(entry)
            if match:
                grouped[match["name"]].append(
                    (int(match["index"]), os.path.join(frames_dir, entry))
                )
        if not grouped:
            raise SpriteLoadError(
                f"No sprite frames found in {frames_dir}. "
                "Run: python3 tools/make_sprites.py"
            )

        mirror = QTransform().scale(-1, 1)
        for name, entries in grouped.items():
            right: list[QPixmap] = []
            left: list[QPixmap] = []
            for _, path in sorted(entries):
                source = QPixmap(path)
                if source.isNull():
                    raise SpriteLoadError(f"Could not read sprite frame {path}")
                # Nearest-neighbour keeps the pixel grid crisp instead of
                # blurring it the way SmoothTransformation would.
                scaled = source.scaled(
                    source.width() * self.scale,
                    source.height() * self.scale,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                right.append(scaled)
                left.append(
                    scaled.transformed(mirror, Qt.TransformationMode.FastTransformation)
                )
                self.width = max(self.width, scaled.width())
                self.height = max(self.height, scaled.height())
            self._frames[name] = {RIGHT: right, LEFT: left}

    def has(self, name: str) -> bool:
        return name in self._frames

    def count(self, name: str) -> int:
        return len(self._frames[name][RIGHT])

    def frame(self, name: str, index: int, facing: int = RIGHT) -> QPixmap:
        frames = self._frames[name][RIGHT if facing >= 0 else LEFT]
        return frames[index % len(frames)]
