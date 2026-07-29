#!/usr/bin/env python3
"""Render a mock desktop shot: the pet, and the pet with a bubble open.

Both windows are frameless, translucent and always-on-top, which makes them
awkward to check any way other than by looking at them. This composites them
offscreen onto a stand-in desktop so the layout -- bubble width, tail placement,
how the whole thing sits on the Dock line -- can be judged without running the
app and taking a screenshot.

    QT_QPA_PLATFORM=offscreen python3 tools/preview.py
"""

from __future__ import annotations

import os
import random
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from misespet.pet import DesktopPet  # noqa: E402
from misespet.states import State  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview.png")

PANEL_W, PANEL_H = 460, 420
DESKTOP_TOP = QColor(0x3E, 0x4A, 0x56)
DESKTOP_BOTTOM = QColor(0x21, 0x28, 0x30)
DOCK = QColor(0x18, 0x1D, 0x23)


def widget_image(widget) -> QImage:
    image = QImage(widget.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    widget.render(image)
    return image


def panel(pet: DesktopPet, state: State, caption: str) -> QImage:
    pet._force(state)
    pet._tick()

    panel = QImage(PANEL_W, PANEL_H, QImage.Format.Format_ARGB32)
    painter = QPainter(panel)
    for y in range(PANEL_H):
        t = y / (PANEL_H - 1)
        painter.fillRect(
            0, y, PANEL_W, 1,
            QColor(
                int(DESKTOP_TOP.red() + (DESKTOP_BOTTOM.red() - DESKTOP_TOP.red()) * t),
                int(DESKTOP_TOP.green() + (DESKTOP_BOTTOM.green() - DESKTOP_TOP.green()) * t),
                int(DESKTOP_TOP.blue() + (DESKTOP_BOTTOM.blue() - DESKTOP_TOP.blue()) * t),
            ),
        )
    painter.fillRect(0, PANEL_H - 26, PANEL_W, 26, DOCK)

    sprite = widget_image(pet)
    sprite_x = (PANEL_W - sprite.width()) // 2
    sprite_y = PANEL_H - 26 - sprite.height() + 4
    painter.drawImage(sprite_x, sprite_y, sprite)

    if pet.bubble.isVisible():
        # Re-anchor to where the sprite actually landed in this panel, since the
        # pet thinks it is somewhere on a real screen.
        pet.bubble.follow(
            QRect(sprite_x + pet._side_margin, sprite_y,
                  sprite.width() - 2 * pet._side_margin, sprite.height() // 2)
        )
        bubble = widget_image(pet.bubble)
        painter.drawImage(
            (PANEL_W - bubble.width()) // 2,
            max(4, sprite_y - bubble.height() - 8),
            bubble,
        )

    painter.setPen(QColor(0xE8, 0xE4, 0xDA))
    painter.drawText(QRect(0, 6, PANEL_W, 20), int(Qt.AlignmentFlag.AlignHCenter), caption)
    painter.end()
    return panel


def main() -> int:
    app = QApplication(sys.argv[:1])
    pet = DesktopPet(scale=3, rng=random.Random(11))

    panels = [
        panel(pet, State.IDLE, "idle"),
        panel(pet, State.TALK, "talk"),
        panel(pet, State.RANT, "rant"),
    ]

    sheet = QImage(PANEL_W * len(panels), PANEL_H, QImage.Format.Format_ARGB32)
    painter = QPainter(sheet)
    for i, image in enumerate(panels):
        painter.drawImage(i * PANEL_W, 0, image)
    painter.end()

    sheet.save(OUT)
    print(f"wrote {OUT}")
    del app
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
